import pandas as pd
import numpy as np
import traceback
import math
import time
from concurrent.futures import ThreadPoolExecutor
from yahooquery import Screener, Ticker

from Services.market_data_mode import get_data_source, is_mock_mode
from Services.mock_market_data import get_mock_sector_data
from Services.yahooquery_client import get_ticker_modules

# In-memory cache for sector data (10-minute TTL to reduce Yahoo Finance rate limits)
sector_cache = {}
SECTOR_CACHE_TTL = 600

# Map user-friendly sector names to Yahooquery's predefined sector screens.
SECTOR_SCREENERS = {
    "Basic Materials": "ms_basic_materials",
    "Communication Services": "ms_communication_services",
    "Consumer Cyclical": "ms_consumer_cyclical",
    "Consumer Defensive": "ms_consumer_defensive",
    "Energy": "ms_energy",
    "Financial Services": "ms_financial_services",
    "Healthcare": "ms_healthcare",
    "Industrials": "ms_industrials",
    "Real Estate": "ms_real_estate",
    "Technology": "ms_technology",
    "Utilities": "ms_utilities",
}

def convert_to_native(val):
    """Convert numpy types and potential strings/inf/nan to native Python numbers for JSON serialization"""
    if pd.isna(val) or val is None or val == "" or val == "N/A" or val == "None":
        return 0
    
    # Handle infinity
    if isinstance(val, (float, np.floating)) and (math.isinf(val) or math.isnan(val)):
        return 0
        
    # Handle numpy types
    if isinstance(val, (np.integer, np.int64, np.int32)):
        return int(val)
    if isinstance(val, (np.floating, np.float64, np.float32)):
        return float(val)
    
    # Handle strings or other types by trying to cast to float
    try:
        f_val = float(val)
        if math.isinf(f_val) or math.isnan(f_val):
            return 0
        return f_val
    except (ValueError, TypeError):
        return 0

def fetch_single_ticker(quote, sector_name):
    symbol = quote.get("symbol")
    if not symbol:
        raise ValueError("Yahooquery sector screen returned a ticker without a symbol.")

    modules = get_ticker_modules(Ticker(symbol), symbol)
    price_info = modules.get("price") or {}
    summary = modules.get("summaryDetail") or {}
    key_stats = modules.get("defaultKeyStatistics") or {}
    financial_data = modules.get("financialData") or {}
    profile = modules.get("assetProfile") or {}

    current_price = (
        price_info.get("regularMarketPrice")
        or financial_data.get("currentPrice")
        or quote.get("regularMarketPrice")
    )
    previous_close = (
        price_info.get("regularMarketPreviousClose")
        or summary.get("previousClose")
        or quote.get("regularMarketPreviousClose")
    )
    change = (
        float(current_price) - float(previous_close)
        if current_price is not None and previous_close not in (None, 0)
        else 0
    )
    change_percent = (
        change / float(previous_close) * 100
        if previous_close not in (None, 0)
        else 0
    )

    dividend_yield = summary.get("dividendYield")
    return {
        "symbol": symbol,
        "name": price_info.get("shortName") or quote.get("shortName") or symbol,
        "price": convert_to_native(current_price),
        "marketCap": convert_to_native(
            price_info.get("marketCap") or quote.get("marketCap")
        ),
        "peRatio": convert_to_native(
            summary.get("trailingPE") or key_stats.get("trailingPE")
        ),
        "beta": convert_to_native(key_stats.get("beta")),
        "fiftyTwoWeekHigh": convert_to_native(
            summary.get("fiftyTwoWeekHigh") or quote.get("fiftyTwoWeekHigh")
        ),
        "fiftyTwoWeekLow": convert_to_native(
            summary.get("fiftyTwoWeekLow") or quote.get("fiftyTwoWeekLow")
        ),
        "dividendYield": convert_to_native(
            float(dividend_yield or 0) * 100
        ),
        "priceToBook": convert_to_native(
            key_stats.get("priceToBook") or summary.get("priceToBook")
        ),
        "change": round(change, 2),
        "changePercent": round(change_percent, 2),
        "volume": convert_to_native(
            price_info.get("regularMarketVolume")
            or quote.get("regularMarketVolume")
        ),
        "sector": sector_name,
        "industry": profile.get("industry", "Unknown"),
    }

def get_sector_data(sector_name):
    if is_mock_mode():
        return get_mock_sector_data(sector_name)

    try:
        now = time.time()
        normalized_key = sector_name.strip().lower()
        if normalized_key in sector_cache:
            cached_data, timestamp = sector_cache[normalized_key]
            if now - timestamp < SECTOR_CACHE_TTL:
                return cached_data

        screen_id = None
        normalized_name = sector_name.capitalize()
        
        for k, v in SECTOR_SCREENERS.items():
            if k.lower() == sector_name.lower():
                screen_id = v
                normalized_name = k
                break
                
        if not screen_id:
            return {"error": f"Sector '{sector_name}' not found."}

        screen_response = Screener().get_screeners(screen_id, count=25)
        screen_data = screen_response.get(screen_id)
        if not isinstance(screen_data, dict):
            raise ValueError(f"No Yahooquery screen data returned for {normalized_name}.")

        quotes = screen_data.get("quotes")
        if not isinstance(quotes, list) or not quotes:
            return {"error": f"No summary data available for {normalized_name}"}

        quotes = [quote for quote in quotes if isinstance(quote, dict)]
        if not quotes:
            return {"error": f"No ticker symbols found for {normalized_name}"}
        
        with ThreadPoolExecutor(max_workers=4) as executor:
            results = list(
                executor.map(
                    lambda quote: fetch_single_ticker(quote, normalized_name),
                    quotes[:25],
                )
            )
        
        data = [r for r in results if r is not None]

        if not data:
            return {"error": "Failed to retrieve stock details."}

        df = pd.DataFrame(data)
        
        # Force numeric types and handle Inf/NaN early
        numeric_cols = ["price", "marketCap", "peRatio", "beta", "dividendYield", "priceToBook", "change", "changePercent", "volume"]
        for col in numeric_cols:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce').replace([np.inf, -np.inf], np.nan).fillna(0)

        # Calculate sector-level stats
        avg_pe = 0
        avg_mcap = 0
        top_stock = "N/A"
        top_change = 0
        worst_stock = "N/A"
        worst_change = 0
        
        if not df.empty:
            # P/E can be outlier, filter reasonably but ensure it's not inf
            valid_pe = df[df["peRatio"] > 0]["peRatio"]
            avg_pe = valid_pe.mean() if not valid_pe.empty else 0
            if math.isinf(avg_pe) or math.isnan(avg_pe):
                avg_pe = 0
                
            avg_mcap = df["marketCap"].mean()
            if math.isinf(avg_mcap) or math.isnan(avg_mcap):
                avg_mcap = 0
            
            non_na_change = df["changePercent"].replace([np.inf, -np.inf], np.nan).dropna()
            if not non_na_change.empty:
                best_idx = non_na_change.idxmax()
                worst_idx = non_na_change.idxmin()
                
                best_performer = df.loc[best_idx]
                worst_performer = df.loc[worst_idx]
                
                top_stock = str(best_performer.get("symbol", "N/A"))
                top_change = best_performer.get("changePercent", 0)
                worst_stock = str(worst_performer.get("symbol", "N/A"))
                worst_change = worst_performer.get("changePercent", 0)

        # Group by industry
        industries = []
        if not df.empty:
            grouped = df.groupby("industry")
            
            for industry_name, industry_df in grouped:
                industry_stocks = industry_df.to_dict('records')
                stock_count = len(industry_df)
                
                # Aggregation for industry
                valid_ind_pe = industry_df[industry_df["peRatio"] > 0]["peRatio"]
                avg_industry_pe = valid_ind_pe.mean() if not valid_ind_pe.empty else 0
                if math.isinf(avg_industry_pe) or math.isnan(avg_industry_pe): avg_industry_pe = 0
                
                total_market_cap = industry_df["marketCap"].sum()
                if math.isinf(total_market_cap) or math.isnan(total_market_cap): total_market_cap = 0
                
                valid_beta = industry_df[industry_df["beta"] > 0]["beta"]
                avg_industry_beta = valid_beta.mean() if not valid_beta.empty else 0
                if math.isinf(avg_industry_beta) or math.isnan(avg_industry_beta): avg_industry_beta = 0
                
                valid_div = industry_df[industry_df["dividendYield"] > 0]["dividendYield"]
                avg_industry_div_yield = valid_div.mean() if not valid_div.empty else 0
                if math.isinf(avg_industry_div_yield) or math.isnan(avg_industry_div_yield): avg_industry_div_yield = 0
                
                # Top performer in industry
                ind_top_stock = "N/A"
                ind_top_change = 0
                non_na_ind_change = industry_df["changePercent"].replace([np.inf, -np.inf], np.nan).dropna()
                if not non_na_ind_change.empty:
                    best_ind_idx = non_na_ind_change.idxmax()
                    industry_best = industry_df.loc[best_ind_idx]
                    ind_top_stock = str(industry_best.get("symbol", "N/A"))
                    ind_top_change = industry_best.get("changePercent", 0)
                
                industries.append({
                    "name": industry_name,
                    "stockCount": int(stock_count),
                    "avgPe": round(float(avg_industry_pe), 2),
                    "totalMarketCap": float(total_market_cap),
                    "avgMarketCap": round(float(total_market_cap / stock_count), 2) if stock_count > 0 else 0,
                    "avgBeta": round(float(avg_industry_beta), 2),
                    "avgDividendYield": round(float(avg_industry_div_yield), 2),
                    "topStock": ind_top_stock,
                    "topStockChange": round(float(ind_top_change), 2),
                    "stocks": industry_stocks
                })
            
            industries.sort(key=lambda x: x["totalMarketCap"], reverse=True)

        result = {
            "sector": normalized_name,
            "dataSource": get_data_source(),
            "stats": {
                "avgPe": round(float(avg_pe), 2),
                "avgMarketCap": float(avg_mcap),
                "topStock": top_stock,
                "topStockChange": float(top_change),
                "worstStock": worst_stock,
                "worstStockChange": float(worst_change)
            },
            "industries": industries,
            "stocks": data
        }

        # Cache result for 10 minutes
        sector_cache[normalized_key] = (result, now)
        return result

    except Exception as e:
        print(f"CRITICAL ERROR: {str(e)}")
        print(traceback.format_exc())
        return {"error": f"Server error: {str(e)}"}
