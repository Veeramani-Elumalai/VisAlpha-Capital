from fastapi import FastAPI
from datetime import date, timedelta

from yahooquery import Ticker

from Services.cagr import calculate_cagr
from Services.screener import get_financials
from Services.sector_setup import get_sector_data
from Services.advisor import analyze_stock
from Services.market_data_mode import get_data_source, is_mock_mode
from Services.mock_market_data import get_mock_history, get_mock_price
from Services.yahooquery_client import get_ticker_modules
import math
import time

app = FastAPI()

# --- Simple In-Memory Cache ---
price_cache = {}
history_cache = {}
CACHE_TTL = 300  # 5 minutes

@app.api_route("/", methods=["GET", "HEAD"])
def home():
    return {"message": "Market Service Running"}

@app.get("/mode")
def get_market_data_mode():
    return {
        "dataSource": get_data_source(),
        "isMock": is_mock_mode(),
    }

@app.get("/cagr/{symbol}")
def get_cagr(symbol: str):
    return get_financials(symbol)

@app.get("/screener/{symbol}")
def get_screener(symbol: str):
    return get_financials(symbol)

@app.get("/sector/{sector_name}")
def get_sector(sector_name: str):
    return get_sector_data(sector_name)

@app.get("/advisor/{symbol}")
def get_advisor(symbol: str):
    metrics = get_financials(symbol)
    if "error" in metrics:
        return metrics
    analysis = analyze_stock(metrics)
    analysis["dataSource"] = metrics.get("dataSource", get_data_source())
    return analysis

@app.get("/price/{symbol}")
def get_price(symbol: str):
    if is_mock_mode():
        return get_mock_price(symbol)

    now = time.time()
    if symbol in price_cache:
        cached_data, timestamp = price_cache[symbol]
        if now - timestamp < CACHE_TTL:
            return cached_data

    try:
        modules = get_ticker_modules(Ticker(symbol), symbol)
        price_info = modules.get("price") or {}
        summary = modules.get("summaryDetail") or {}
        financial_data = modules.get("financialData") or {}
        profile = modules.get("assetProfile") or {}
        
        def safe_float(val, default=0.0):
            try:
                v = float(val) if val is not None else default
                return v if math.isfinite(v) else default
            except (TypeError, ValueError):
                return default

        current_price = safe_float(
            price_info.get("regularMarketPrice")
            or financial_data.get("currentPrice")
            or price_info.get("ask")
        )
        if current_price <= 0:
            raise ValueError(f"Yahooquery returned no current price for {symbol}.")

        previous_close = safe_float(
            price_info.get("regularMarketPreviousClose")
            or summary.get("previousClose")
            or current_price,
            current_price,
        )
        
        day_change = current_price - previous_close
        day_change_percent = (day_change / previous_close) * 100 if previous_close else 0
        day_change_percent = day_change_percent if math.isfinite(day_change_percent) else 0.0
        
        sector = profile.get("sector", "Unknown")

        data = {
            "symbol": symbol, 
            "price": current_price,
            "previousClose": previous_close,
            "dayChange": round(day_change, 2),
            "dayChangePercent": round(day_change_percent, 2),
            "sector": sector,
            "dataSource": get_data_source(),
        }
        
        # Update cache
        price_cache[symbol] = (data, now)
        return data

    except Exception as e:
        return {"error": str(e)}

@app.get("/history/{symbol}")
def get_history(symbol: str, days: int = 30):
    if is_mock_mode():
        return get_mock_history(symbol, days)

    now = time.time()
    cache_key = f"{symbol}_{days}"
    if cache_key in history_cache:
        cached_data, timestamp = history_cache[cache_key]
        if now - timestamp < CACHE_TTL:
            return cached_data

    try:
        ticker = Ticker(symbol)
        start = date.today() - timedelta(days=days)
        end = date.today() + timedelta(days=1)
        hist = ticker.history(
            start=start.isoformat(), end=end.isoformat(), interval="1d"
        )
        
        data_list = []
        for index, row in hist.iterrows():
            history_date = index[-1] if isinstance(index, tuple) else index
            price = float(row["close"])
            if not math.isfinite(price) or price <= 0:
                continue
            data_list.append(
                {
                    "date": history_date.strftime("%Y-%m-%d"),
                    "price": round(price, 4),
                }
            )
        data = {
            "symbol": symbol,
            "history": data_list,
            "dataSource": get_data_source(),
        }
        
        # Update cache
        history_cache[cache_key] = (data, now)
        return data
    except Exception as e:
        return {"error": str(e)}
