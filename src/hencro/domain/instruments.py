from enum import StrEnum

from pydantic import BaseModel, Field


class AssetClass(StrEnum):
    CRYPTO = "crypto"
    EQUITY = "equity"
    ETF = "etf"
    COMMODITY = "commodity"
    FX = "fx"


class InstrumentStatus(StrEnum):
    CATALOG_ONLY = "catalog_only"
    PAPER_READY = "paper_ready"
    LIVE_UNAVAILABLE = "live_unavailable"


class Instrument(BaseModel):
    instrument_id: str = Field(min_length=3, max_length=40)
    symbol: str = Field(min_length=3, max_length=30)
    name: str = Field(min_length=1, max_length=100)
    asset_class: AssetClass
    base_currency: str = Field(min_length=3, max_length=5)
    quote_currency: str = Field(min_length=3, max_length=5)
    venue: str = "unassigned"
    status: InstrumentStatus = InstrumentStatus.CATALOG_ONLY
    live_enabled: bool = False


# Reference catalog only. These entries are not live quotes or broker availability claims.
INSTRUMENT_CATALOG: tuple[Instrument, ...] = (
    Instrument(
        instrument_id="crypto:btc-eur",
        symbol="BTC/EUR",
        name="Bitcoin",
        asset_class=AssetClass.CRYPTO,
        base_currency="BTC",
        quote_currency="EUR",
    ),
    Instrument(
        instrument_id="equity:aapl-usd",
        symbol="AAPL/USD",
        name="Apple",
        asset_class=AssetClass.EQUITY,
        base_currency="AAPL",
        quote_currency="USD",
    ),
    Instrument(
        instrument_id="etf:vwce-eur",
        symbol="VWCE/EUR",
        name="Vanguard FTSE All-World UCITS ETF",
        asset_class=AssetClass.ETF,
        base_currency="VWCE",
        quote_currency="EUR",
    ),
    Instrument(
        instrument_id="commodity:gold-eur",
        symbol="GOLD/EUR",
        name="Gold ETC reference instrument",
        asset_class=AssetClass.COMMODITY,
        base_currency="GOLD",
        quote_currency="EUR",
    ),
    Instrument(
        instrument_id="fx:eur-usd",
        symbol="EUR/USD",
        name="Euro / US Dollar",
        asset_class=AssetClass.FX,
        base_currency="EUR",
        quote_currency="USD",
    ),
)
