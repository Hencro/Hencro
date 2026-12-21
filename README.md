# HENCRO Trading

HENCRO is being developed as a safety-first, multi-asset trading platform with a Flutter client and a modular Python/FastAPI backend.

## Product scope

The target architecture covers:
- Cryptocurrency
- Equities
- ETFs
- Commodities through supported cash/ETC/ETF instruments
- FX currency pairs

Instrument availability depends on the selected data or brokerage provider. The initial implementation is paper trading; the current UI uses demo prices and local demo state.

## Architecture

- Flutter mobile/web client: portfolio, markets, strategy lab, trade approvals, activity and settings.
- Python/FastAPI backend: domain models, market data, strategy orchestration, server-side risk checks, portfolio ledger and order lifecycle.
- Provider adapters: normalized market-data and execution interfaces with explicit capability declarations.
- Storage: current demo state is in memory; persistent database and user authentication are required before real account connections.

See [docs/architecture.md](docs/architecture.md) for the target design and delivery phases.

## Safety defaults

- Paper trading is the default and only enabled execution environment in the current foundation.
- Assisted and automatic modes share the same server-side risk gate.
- Strategies generate signals/proposals; they never submit broker orders directly.
- Assisted mode requires approval of the exact proposal, followed by fresh server-side risk checks.
- Automatic mode, when eventually enabled, remains subject to exposure/loss limits, fresh data, idempotency and a kill switch.
- Broker credentials must stay server-side and must never have withdrawal permissions.
- Leveraged products, CFDs, options, futures, margin and short selling are outside the initial live-trading scope.

## Development status

The repository currently contains a small FastAPI paper-trading foundation and a Flutter demo UI. The UI's market prices are placeholders, the bot switch is local demo state, portfolio state is in-memory, and there is no production authentication or live broker connection.

## Quality checks

- Python backend tests: GitHub Actions
- Flutter analysis and widget tests: GitHub Actions
- Flutter web build and GitHub Pages deployment: GitHub Actions
