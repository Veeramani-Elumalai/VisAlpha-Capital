import calendar
import math
from datetime import date, timedelta

from Services.market_data_mode import MOCK_DATA_SOURCE


SECTOR_STOCKS = {
    "Basic Materials": [
        ("LIN", "Linde plc", "Specialty Chemicals"),
        ("SHW", "The Sherwin-Williams Company", "Specialty Chemicals"),
        ("FCX", "Freeport-McMoRan Inc.", "Copper"),
        ("NEM", "Newmont Corporation", "Gold"),
    ],
    "Communication Services": [
        ("META", "Meta Platforms, Inc.", "Internet Content & Information"),
        ("GOOGL", "Alphabet Inc.", "Internet Content & Information"),
        ("DIS", "The Walt Disney Company", "Entertainment"),
        ("NFLX", "Netflix, Inc.", "Entertainment"),
    ],
    "Consumer Cyclical": [
        ("AMZN", "Amazon.com, Inc.", "Internet Retail"),
        ("TSLA", "Tesla, Inc.", "Auto Manufacturers"),
        ("NKE", "NIKE, Inc.", "Footwear & Accessories"),
        ("HD", "The Home Depot, Inc.", "Home Improvement Retail"),
    ],
    "Consumer Defensive": [
        ("WMT", "Walmart Inc.", "Discount Stores"),
        ("KO", "The Coca-Cola Company", "Beverages"),
        ("PG", "The Procter & Gamble Company", "Household & Personal Products"),
        ("COST", "Costco Wholesale Corporation", "Discount Stores"),
    ],
    "Energy": [
        ("XOM", "Exxon Mobil Corporation", "Oil & Gas Integrated"),
        ("CVX", "Chevron Corporation", "Oil & Gas Integrated"),
        ("COP", "ConocoPhillips", "Oil & Gas E&P"),
        ("SLB", "SLB Limited", "Oil & Gas Equipment & Services"),
    ],
    "Financial Services": [
        ("JPM", "JPMorgan Chase & Co.", "Banks - Diversified"),
        ("BAC", "Bank of America Corporation", "Banks - Diversified"),
        ("GS", "The Goldman Sachs Group, Inc.", "Capital Markets"),
        ("V", "Visa Inc.", "Credit Services"),
    ],
    "Healthcare": [
        ("LLY", "Eli Lilly and Company", "Drug Manufacturers - General"),
        ("JNJ", "Johnson & Johnson", "Drug Manufacturers - General"),
        ("PFE", "Pfizer Inc.", "Drug Manufacturers - General"),
        ("UNH", "UnitedHealth Group Incorporated", "Healthcare Plans"),
    ],
    "Industrials": [
        ("CAT", "Caterpillar Inc.", "Farm & Heavy Construction Machinery"),
        ("GE", "GE Aerospace", "Aerospace & Defense"),
        ("HON", "Honeywell International Inc.", "Conglomerates"),
        ("UPS", "United Parcel Service, Inc.", "Integrated Freight & Logistics"),
    ],
    "Real Estate": [
        ("PLD", "Prologis, Inc.", "REIT - Industrial"),
        ("AMT", "American Tower Corporation", "REIT - Specialty"),
        ("O", "Realty Income Corporation", "REIT - Retail"),
        ("SPG", "Simon Property Group, Inc.", "REIT - Retail"),
    ],
    "Technology": [
        ("AAPL", "Apple Inc.", "Consumer Electronics"),
        ("MSFT", "Microsoft Corporation", "Software - Infrastructure"),
        ("NVDA", "NVIDIA Corporation", "Semiconductors"),
        ("ORCL", "Oracle Corporation", "Software - Infrastructure"),
    ],
    "Utilities": [
        ("NEE", "NextEra Energy, Inc.", "Utilities - Renewable"),
        ("DUK", "Duke Energy Corporation", "Utilities - Regulated Electric"),
        ("SO", "The Southern Company", "Utilities - Regulated Electric"),
        ("AEP", "American Electric Power Company, Inc.", "Utilities - Regulated Electric"),
    ],
}

INDEX_NAMES = {
    "^GSPC": "S&P 500 Demo Index",
    "^IXIC": "NASDAQ Demo Index",
    "^DJI": "Dow Jones Demo Index",
    "^RUT": "Russell 2000 Demo Index",
}

INDEX_PRICES = {
    "^GSPC": 5200.0,
    "^IXIC": 16500.0,
    "^DJI": 39000.0,
    "^RUT": 2050.0,
}

STOCK_METADATA = {
    symbol: {
        "name": name,
        "sector": sector,
        "industry": industry,
    }
    for sector, stocks in SECTOR_STOCKS.items()
    for symbol, name, industry in stocks
}

SECTORS = tuple(SECTOR_STOCKS)


def _stable_seed(symbol):
    return sum((position + 1) * ord(character) for position, character in enumerate(symbol))


def _profile(symbol, sector=None, name=None, industry=None):
    normalized_symbol = symbol.strip().upper()
    seed = _stable_seed(normalized_symbol)

    if normalized_symbol in INDEX_NAMES:
        return {
            "symbol": normalized_symbol,
            "name": INDEX_NAMES[normalized_symbol],
            "sector": "Market Index",
            "industry": "Broad Market Index",
            "base_price": INDEX_PRICES[normalized_symbol],
        }

    metadata = STOCK_METADATA.get(normalized_symbol, {})
    if not metadata:
        sector = sector or SECTORS[seed % len(SECTORS)]
        metadata = {
            "name": name or f"{normalized_symbol} Demo Company",
            "sector": sector,
            "industry": industry or f"{sector} Sample Industry",
        }

    return {
        "symbol": normalized_symbol,
        "name": name or metadata["name"],
        "sector": sector or metadata["sector"],
        "industry": industry or metadata["industry"],
        "base_price": float(25 + seed % 375),
    }


def _price_on_day(symbol, day):
    profile = _profile(symbol)
    seed = _stable_seed(profile["symbol"])
    elapsed_days = (day - date(2020, 1, 1)).days
    phase = (seed % 100) / 17
    annualized_trend = 0.000015 + (seed % 14) * 0.000006
    cycle = (
        0.08 * math.sin(elapsed_days / 31 + phase)
        + 0.03 * math.cos(elapsed_days / 9 + phase * 2)
    )
    return profile["base_price"] * math.exp(annualized_trend * elapsed_days + cycle)


def _latest_trading_day(day):
    while day.weekday() >= 5:
        day -= timedelta(days=1)
    return day


def _previous_trading_day(day):
    previous_day = day - timedelta(days=1)
    while previous_day.weekday() >= 5:
        previous_day -= timedelta(days=1)
    return previous_day


def get_mock_price(symbol):
    profile = _profile(symbol)
    current_day = _latest_trading_day(date.today())
    previous_day = _previous_trading_day(current_day)
    current_price = _price_on_day(profile["symbol"], current_day)
    previous_close = _price_on_day(profile["symbol"], previous_day)
    day_change = current_price - previous_close

    return {
        "symbol": profile["symbol"],
        "price": round(current_price, 2),
        "previousClose": round(previous_close, 2),
        "dayChange": round(day_change, 2),
        "dayChangePercent": round(day_change / previous_close * 100, 2),
        "sector": profile["sector"],
        "dataSource": MOCK_DATA_SOURCE,
    }


def get_mock_history(symbol, days=30):
    profile = _profile(symbol)
    calendar_days = max(1, min(int(days), 3650))
    today = date.today()
    start_day = today - timedelta(days=calendar_days)
    history = []

    for offset in range(calendar_days, -1, -1):
        history_day = today - timedelta(days=offset)
        if history_day < start_day or history_day.weekday() >= 5:
            continue
        history.append(
            {
                "date": history_day.isoformat(),
                "price": round(_price_on_day(profile["symbol"], history_day), 4),
            }
        )

    return {
        "symbol": profile["symbol"],
        "history": history,
        "dataSource": MOCK_DATA_SOURCE,
    }


def _format_market_cap(value):
    if value >= 1e12:
        return f"{value / 1e12:.1f}T"
    if value >= 1e9:
        return f"{value / 1e9:.1f}B"
    return f"{value / 1e6:.1f}M"


def get_mock_financials(symbol):
    profile = _profile(symbol)
    seed = _stable_seed(profile["symbol"])
    revenue_growth = 0.04 + (seed % 13) * 0.009
    profit_margin = 0.06 + (seed % 15) * 0.01
    first_report_year = date.today().year - 5
    first_revenue = (2.5 + seed % 20) * 1e9
    annual_rows = []
    revenue_series = []
    profit_series = []
    revenue_by_year = {}

    for year_offset in range(5):
        year = first_report_year + year_offset
        revenue = first_revenue * (1 + revenue_growth) ** year_offset
        profit = revenue * profit_margin
        revenue_by_year[year] = revenue
        annual_rows.append(
            {
                "Period": f"{year}-12-31",
                "Total Revenue": round(revenue),
                "Gross Profit": round(revenue * 0.42),
                "Operating Income": round(revenue * 0.18),
                "Net Income": round(profit),
                "Diluted EPS": round(profit / (500_000_000 + seed * 100_000), 2),
            }
        )
        revenue_series.append({"period": str(year), "value": round(revenue)})
        profit_series.append({"period": str(year), "value": round(profit)})

    current_quarter_index = date.today().year * 4 + (date.today().month - 1) // 3 - 1
    quarterly_rows = []
    seasonal_factors = (0.96, 1.0, 1.02, 1.02)
    for quarter_offset in range(11, -1, -1):
        quarter_index = current_quarter_index - quarter_offset
        year, quarter = divmod(quarter_index, 4)
        quarter_end_month = (quarter + 1) * 3
        quarter_end_day = date(
            year,
            quarter_end_month,
            calendar.monthrange(year, quarter_end_month)[1],
        )

        year_revenue = revenue_by_year.get(year)
        if year_revenue is None:
            latest_year = first_report_year + 4
            year_revenue = revenue_by_year[latest_year] * (
                (1 + revenue_growth) ** (year - latest_year)
            )
        quarter_revenue = year_revenue / 4 * seasonal_factors[quarter]
        quarter_profit = quarter_revenue * profit_margin
        quarterly_rows.append(
            {
                "Period": quarter_end_day.isoformat(),
                "Total Revenue": round(quarter_revenue),
                "Gross Profit": round(quarter_revenue * 0.42),
                "Operating Income": round(quarter_revenue * 0.18),
                "Net Income": round(quarter_profit),
                "Diluted EPS": round(
                    quarter_profit / (500_000_000 + seed * 100_000), 2
                ),
            }
        )

    revenue_cagr = round(
        ((revenue_series[-1]["value"] / revenue_series[0]["value"]) ** 0.25 - 1)
        * 100,
        2,
    )
    profit_cagr = round(
        ((profit_series[-1]["value"] / profit_series[0]["value"]) ** 0.25 - 1)
        * 100,
        2,
    )
    market_cap = (100 + seed % 2900) * 1e9

    return {
        "symbol": profile["symbol"],
        "sector": profile["sector"],
        "industry": profile["industry"],
        "marketCap": _format_market_cap(market_cap),
        "pe": round(9 + (seed % 420) / 10, 2),
        "roe": round(0.05 + (seed % 25) / 100, 3),
        "debtToEquity": round(0.15 + (seed % 180) / 100, 2),
        "quarterly": quarterly_rows,
        "annual": annual_rows,
        "revenueCagr": revenue_cagr,
        "profitCagr": profit_cagr,
        "revenueSeries": revenue_series,
        "profitSeries": profit_series,
        "companyName": profile["name"],
        "dataSource": MOCK_DATA_SOURCE,
    }


def _mock_sector_stock(symbol, sector, name, industry):
    profile = _profile(symbol, sector=sector, name=name, industry=industry)
    seed = _stable_seed(profile["symbol"])
    price_data = get_mock_price(symbol)
    price = price_data["price"]
    market_cap = (10 + seed % 990) * 1e9
    change_percent = round(((seed % 401) - 200) / 100, 2)
    previous_price = price / (1 + change_percent / 100)

    return {
        "symbol": profile["symbol"],
        "name": profile["name"],
        "price": price,
        "marketCap": market_cap,
        "peRatio": round(8 + (seed % 450) / 10, 2),
        "beta": round(0.55 + (seed % 150) / 100, 2),
        "fiftyTwoWeekHigh": round(price * 1.25, 2),
        "fiftyTwoWeekLow": round(price * 0.75, 2),
        "dividendYield": round((seed % 500) / 100, 2),
        "priceToBook": round(0.8 + (seed % 100) / 10, 2),
        "change": round(price - previous_price, 2),
        "changePercent": change_percent,
        "volume": 500_000 + seed * 1_000,
        "sector": sector,
        "industry": profile["industry"],
    }


def get_mock_sector_data(sector_name):
    normalized_sector = next(
        (
            sector
            for sector in SECTOR_STOCKS
            if sector.casefold() == sector_name.strip().casefold()
        ),
        None,
    )
    if normalized_sector is None:
        return {"error": f"Sector '{sector_name}' not found."}

    stocks = [
        _mock_sector_stock(symbol, normalized_sector, name, industry)
        for symbol, name, industry in SECTOR_STOCKS[normalized_sector]
    ]
    industry_groups = {}
    for stock in stocks:
        industry_groups.setdefault(stock["industry"], []).append(stock)

    industries = []
    for industry_name, industry_stocks in industry_groups.items():
        best_stock = max(industry_stocks, key=lambda stock: stock["changePercent"])
        market_caps = [stock["marketCap"] for stock in industry_stocks]
        industries.append(
            {
                "name": industry_name,
                "stockCount": len(industry_stocks),
                "avgPe": round(
                    sum(stock["peRatio"] for stock in industry_stocks) / len(industry_stocks),
                    2,
                ),
                "totalMarketCap": sum(market_caps),
                "avgMarketCap": round(sum(market_caps) / len(market_caps), 2),
                "avgBeta": round(
                    sum(stock["beta"] for stock in industry_stocks) / len(industry_stocks),
                    2,
                ),
                "avgDividendYield": round(
                    sum(stock["dividendYield"] for stock in industry_stocks)
                    / len(industry_stocks),
                    2,
                ),
                "topStock": best_stock["symbol"],
                "topStockChange": best_stock["changePercent"],
                "stocks": industry_stocks,
            }
        )

    best_stock = max(stocks, key=lambda stock: stock["changePercent"])
    worst_stock = min(stocks, key=lambda stock: stock["changePercent"])
    return {
        "sector": normalized_sector,
        "stats": {
            "avgPe": round(sum(stock["peRatio"] for stock in stocks) / len(stocks), 2),
            "avgMarketCap": sum(stock["marketCap"] for stock in stocks) / len(stocks),
            "topStock": best_stock["symbol"],
            "topStockChange": best_stock["changePercent"],
            "worstStock": worst_stock["symbol"],
            "worstStockChange": worst_stock["changePercent"],
        },
        "industries": sorted(
            industries, key=lambda industry: industry["totalMarketCap"], reverse=True
        ),
        "stocks": stocks,
        "dataSource": MOCK_DATA_SOURCE,
    }
