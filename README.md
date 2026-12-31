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

The current preview runs a BTC/EUR paper-only bot with independent simulated 2x/3x/5x accounts and SQLite checkpoints. Other instruments and the local portfolio remain demo-only. There is no live broker connection.

## Quality checks

- Python backend tests: GitHub Actions
- Flutter analysis and widget tests: GitHub Actions
- Flutter web build and GitHub Pages deployment: GitHub Actions


## Private owner access and Render deployment

Set `HENCRO_ACCESS_KEY` in Render Environment **before deploying** this version.
Generate a unique, random 32–128 character key with a password manager using
letters, digits, hyphens and underscores. Do not commit the key, pass it in
a URL, or share it in chat. The deployed API denies all private requests
when the key is missing or invalid. Only GET /health remains public.
The web app verifies the key over HTTPS and holds it only in memory until
logout or reload. Each authorized request carries the key in the Authorization
header. This is single-owner access, not multi-user authentication or MFA.
Use trusted devices; rotating the Render key invalidates the old key.

Set `HENCRO_PAPER_DB=/var/data/hencro_paper.sqlite3` after attaching the
persistent disk at /var/data. Keep `HENCRO_PAPER_AUTO_RESUME=false` (default)
until authorized and unauthorized API access and checkpoint recovery have
been verified against the deployed service. For optional recovery, set it
to true, deploy, sign in, and explicitly start the paper bot once. The
database stores start/stop intent; a clean process restart should resume
only previously armed paper trading. Stop explicitly to disarm. The
server must be single-instance, and any host outage interrupts quote
processing and simulated protective exits. No real orders are supported.

Public status monitors must use /health without a key. Private monitoring
requires separately secured credentials; never expose the owner key in
a public client configuration or automation prompt.


## Research-only strategy comparisons

The authenticated research endpoint and dashboard compare cash/no trade,
the original trend strategy, filtered trend, filtered trend with trailing stop,
20-bar breakout, and range-dependent mean reversion. Each scenario starts from
EUR 100 and max 2x leverage; the existing paper accounts are never accessed.
Choose 10, 26 or 40 basis points of illustrative fees per side. Trailing stops
activate after one planned risk unit of net unrealized profit and tighten only;
actual simulated fills can still gap. Two assumed intrabar paths are not real
tick data. The research rules are hypotheses, not a trained or optimized model.

Minute candle imports now persist in a separate SQLite file adjacent to
HENCRO_PAPER_DB, unless HENCRO_CANDLE_DB overrides it. The prior default
candle database is not migrated. Imports happen on demand; gaps are not
fabricated. Research requests can use up to 2880 stored minute candles,
but newly configured archives have only the data actually imported.
Long-term collection and independent walk-forward evaluation are future work.
Do not select live strategies solely from the highest historical return.
