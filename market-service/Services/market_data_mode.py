import os


MOCK_DATA_SOURCE = "synthetic_demo"

MARKET_DATA_MODE = os.getenv("MARKET_DATA_MODE", "mock").strip().lower()
if MARKET_DATA_MODE not in {"mock", "yahooquery"}:
    raise RuntimeError(
        "MARKET_DATA_MODE must be either 'mock' or 'yahooquery'."
    )


def is_mock_mode():
    return MARKET_DATA_MODE == "mock"


def get_data_source():
    return MOCK_DATA_SOURCE if is_mock_mode() else "yahooquery"
