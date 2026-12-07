import logging
import re

import pandas as pd
import numpy as np
from yahooquery import Ticker

from Services.market_data_mode import get_data_source, is_mock_mode
from Services.mock_market_data import get_mock_financials
from Services.yahooquery_client import get_ticker_modules

logger = logging.getLogger(__name__)


def format_number(num):
    if pd.isna(num):
        return ""
    num = float(num)
    if abs(num) >= 1e12:
        return f"{num / 1e12:.1f}T"
    if abs(num) >= 1e9:
        return f"{num / 1e9:.1f}B"
    if abs(num) >= 1e6:
        return f"{num / 1e6:.1f}M"
    return f"{num:,.0f}"


def df_to_table(df, label):
    if df is None or df.empty:
        return []

    df = df.copy()
    # Replace NaN with None (which becomes null in JSON)
    df = df.replace({np.nan: None})
    
    df.columns = df.columns.strftime("%Y-%m-%d")
    
    # Transposing to show quarters as rows
    df_t = df.T
    df_t.reset_index(inplace=True)
    df_t.columns = ["Period"] + df.index.tolist()
    
    # Ensure transposed df also has no NaNs
    df_t = df_t.replace({np.nan: None})
    
    return df_t.to_dict(orient="records")


def _income_statement_matrix(statement):
    if not isinstance(statement, pd.DataFrame):
        raise ValueError("Yahooquery did not return an income statement.")
    if statement.empty:
        return pd.DataFrame()

    frame = statement.reset_index()
    date_column = next(
        (column for column in ("asOfDate", "date") if column in frame.columns),
        None,
    )
    if date_column is None:
        raise ValueError("Yahooquery income statement is missing report dates.")

    frame = frame.set_index(date_column).drop(
        columns=["symbol", "periodType"], errors="ignore"
    )
    frame.index = pd.to_datetime(frame.index, errors="coerce")
    frame = frame.loc[~frame.index.isna()].sort_index()
    frame.columns = [
        re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", str(column))
        for column in frame.columns
    ]
    frame.index.name = None
    return frame.T


def get_financials(symbol):
    if is_mock_mode():
        return get_mock_financials(symbol)

    try:
        ticker = Ticker(symbol)
        modules = get_ticker_modules(ticker, symbol)
        profile = modules.get("assetProfile") or {}
        price = modules.get("price") or {}
        summary = modules.get("summaryDetail") or {}
        key_stats = modules.get("defaultKeyStatistics") or {}
        financial_data = modules.get("financialData") or {}

        quarterly_df = _income_statement_matrix(
            ticker.income_statement(frequency="q", trailing=False)
        )
        annual_df = _income_statement_matrix(
            ticker.income_statement(frequency="a", trailing=False)
        )

        # Get Revenue and Net Income for charts (Annual)
        revenue_series = []
        profit_series = []

        if annual_df is not None and not annual_df.empty:
            # Sort by date ascending for charts
            sorted_fin = annual_df.T.sort_index()

            for date, row in sorted_fin.iterrows():
                try:
                    revenue = next(
                        (
                            row.get(name)
                            for name in ("Total Revenue", "Operating Revenue")
                            if pd.notna(row.get(name))
                        ),
                        None,
                    )
                    profit = next(
                        (
                            row.get(name)
                            for name in ("Net Income", "Net Income Common Stockholders")
                            if pd.notna(row.get(name))
                        ),
                        None,
                    )
                    
                    if not pd.isna(revenue):
                        revenue_series.append({
                            "period": date.strftime("%Y"), 
                            "value": float(revenue)
                        })
                    
                    if not pd.isna(profit):
                        profit_series.append({
                            "period": date.strftime("%Y"), 
                            "value": float(profit)
                        })
                except:
                    continue


        # Calculate CAGR (5 Years)
        revenue_cagr = 0
        profit_cagr = 0

        if len(revenue_series) >= 2:
            start_rev = revenue_series[0]["value"]
            end_rev = revenue_series[-1]["value"]
            years = len(revenue_series) - 1
            if start_rev > 0 and years > 0:
               revenue_cagr = round(((end_rev / start_rev) ** (1 / years) - 1) * 100, 2)

        if len(profit_series) >= 2:
            start_prof = profit_series[0]["value"]
            end_prof = profit_series[-1]["value"]
            years = len(profit_series) - 1
            if start_prof > 0 and years > 0:
               profit_cagr = round(((end_prof / start_prof) ** (1 / years) - 1) * 100, 2)

        return {
            "symbol": symbol,
            "sector": profile.get("sector"),
            "industry": profile.get("industry"),
            "marketCap": format_number(
                price.get("marketCap") or summary.get("marketCap")
            ),
            "pe": summary.get("trailingPE") or key_stats.get("trailingPE"),
            "roe": financial_data.get("returnOnEquity"),
            "debtToEquity": financial_data.get("debtToEquity"),
            "quarterly": df_to_table(quarterly_df, "Quarter"),
            "annual": df_to_table(annual_df, "Year"),
            "revenueCagr": revenue_cagr,
            "profitCagr": profit_cagr,
            "revenueSeries": revenue_series,
            "profitSeries": profit_series,
            "companyName": price.get("shortName")
            or modules.get("quoteType", {}).get("shortName"),
            "dataSource": get_data_source(),
        }

    except Exception as e:
        logger.exception("Failed to fetch financials for %s", symbol)
        return {"error": str(e)}
