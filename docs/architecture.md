# HENCRO Multi-Asset Architecture

## Product direction

HENCRO is a multi-asset trading platform with a Flutter client and a Python/FastAPI backend. It is designed to support crypto, equities, ETFs, commodities and FX through provider-specific adapters. Asset-class support in the domain model does not imply that a broker currently offers every instrument or that live trading is enabled.

## Core principles

1. Paper trading is the default and only enabled execution environment in the current foundation.
2. Assisted and automatic are strategy orchestration modes, not separate execution paths. Both must pass the same server-side risk gate.
3. Strategies emit typed signals or order proposals. They never call broker APIs directly.
4. Broker credentials remain server-side, are never stored in the mobile app, and must not include withdrawal permissions.
5. Every quote carries provider, instrument, currency, timestamp and freshness metadata. Stale or missing data blocks order execution.
6. Every order has an idempotency key and an auditable lifecycle.
7. Live trading requires a separate, explicit enablement flow, broker-specific capability checks, and operational safeguards.

## Target modules

- **Instrument registry**: canonical instrument IDs, asset class, venue, quote currency, trading calendar, precision and supported order types.
- **Market data**: provider adapters, normalized quotes/candles, freshness validation and optional historical data.
- **Strategy engine**: deterministic strategies, signal generation, backtesting and versioned configuration. AI may propose or tune parameters, but cannot bypass validation.
- **Risk engine**: maximum order notional, per-instrument and aggregate exposure, daily loss limits, concentration limits, trading-session checks, stale-data checks and kill switch.
- **Portfolio and ledger**: cash by currency, positions, average cost, realized/unrealized P&L, fees, FX conversion and immutable trade records.
- **Execution engine**: paper broker first; later broker adapters implement a common interface and declare their actual capabilities.
- **API and identity**: authenticated user-scoped settings, approvals, portfolio, orders and audit events.
- **Flutter client**: overview, markets, strategy lab, approvals, activity, portfolio and settings.

## Asset-class adapter boundary

The domain model should be asset-class neutral. Provider adapters translate canonical HENCRO instruments and orders to provider-specific symbols, precision, sessions and order types. A capability matrix must be checked before an instrument is shown as tradable.

Initial target coverage:
- Crypto: spot markets first.
- Equities and ETFs: cash instruments, subject to broker and market access.
- Commodities: only explicitly supported cash/ETC/ETF instruments at first; no assumption of direct commodity or derivative access.
- FX: spot/convertible currency pairs where supported.

Leveraged products, CFDs, options, futures, margin and short selling are out of scope for the initial live-trading release.

## Trading modes

- **Assisted**: a signal creates an order proposal. The user approves the exact instrument, side, quantity, order type and price constraints. The server revalidates risk and quote freshness at approval time.
- **Automatic**: an enabled strategy may submit proposals automatically. The server still enforces the same risk checks, account limits, market-data freshness, idempotency and kill switch.

Switching modes pauses new strategy submissions until the new mode is confirmed. Changing mode never silently converts paper funds to live funds.

## Environments

- **Paper**: simulated fills, configurable fees/slippage, virtual cash and a clearly labelled demo ledger.
- **Live (future)**: disabled until a provider is configured, credentials are secured, account permissions are verified, risk limits are explicitly set and the user completes a deliberate confirmation flow.

Paper and live portfolios, credentials, orders and ledgers must remain isolated.

## Delivery phases

1. Stabilize the existing paper-trading domain and tests; fix risk-check ordering and portfolio accounting edge cases.
2. Introduce canonical instruments, asset classes, quote/candle schemas and provider capability declarations.
3. Add a market-data adapter and a market screen with clearly timestamped data.
4. Add strategy interfaces, historical backtesting and reproducible strategy versions.
5. Expand the paper broker to multi-currency and multi-asset simulation, including fees and slippage.
6. Add persistence, authentication, audit events and user-scoped configuration before external account connections.
7. Integrate providers one at a time, beginning with a narrow, testable spot-crypto scope; add equities/ETFs/FX only where provider capabilities and legal access are verified.
8. Consider live execution only after security review, extensive paper validation and explicit user enablement.

## Current implementation status

The repository currently contains a small FastAPI paper-trading foundation and a Flutter demo UI. The UI's market prices are placeholders, the bot switch is local demo state, portfolio state is in-memory, and there is no production authentication or live broker connection. These must not be presented as production-ready trading functionality.
