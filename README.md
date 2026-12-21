# HENCRO Trading

HENCRO is a safety-first crypto trading platform with two selectable modes: assisted trading (signals require manual approval) and automatic trading (orders may execute only after server-side risk checks).

## Architecture

- Flutter mobile app: dashboard, mode switch, trade approvals, monitoring, emergency stop.
- Python/FastAPI backend: authenticated API, user settings, strategy engine, risk engine, order management, audit log.
- Exchange adapter: Kraken first; paper broker for simulation.
- Database: PostgreSQL for production; SQLite for local development.

## Safety defaults

- Paper trading is the default environment.
- Strategies produce signals; they never submit orders directly.
- Every order passes server-side risk checks in both modes.
- Assisted mode requires explicit approval of the exact order proposal.
- Automatic mode requires explicit live enablement and still obeys loss limits, stale-data checks, idempotency, and the kill switch.
- Exchange API secrets stay server-side and withdrawal permissions must be disabled.

## Roadmap

1. Backend scaffold and tests.
2. Paper trading and market-data interfaces.
3. Strategy and risk-management modules.
4. Kraken integration.
5. Flutter app.
6. Live trading only after testing and explicit configuration.
