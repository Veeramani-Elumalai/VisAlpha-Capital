from typing import Any

from yahooquery import Ticker


YAHOOQUERY_MODULES = [
    "assetProfile",
    "price",
    "quoteType",
    "summaryDetail",
    "defaultKeyStatistics",
    "financialData",
]


def get_ticker_modules(ticker: Ticker, symbol: str) -> dict[str, Any]:
    response = ticker.get_modules(YAHOOQUERY_MODULES)
    if not isinstance(response, dict):
        raise ValueError(f"Yahooquery returned an invalid response for {symbol}.")

    ticker_data = next(
        (
            value
            for key, value in response.items()
            if key.casefold() == symbol.casefold()
        ),
        None,
    )
    if not isinstance(ticker_data, dict):
        detail = ticker_data if isinstance(ticker_data, str) else "No data returned."
        raise ValueError(f"Yahooquery could not retrieve {symbol}: {detail}")
    if not any(
        isinstance(module_data, dict) and module_data
        for module_data in ticker_data.values()
    ):
        raise ValueError(f"Yahooquery returned no quote modules for {symbol}.")

    return ticker_data
