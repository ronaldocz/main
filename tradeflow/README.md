# TradeFlow

Telegram-to-Bybit automated trade copier with AI signal parsing and web dashboard.

## Architecture

```
[Telegram Channel] → [Signal Listener] → [AI Parser (Claude)] → [Trade Engine]
                                                                      │
                                                     ┌────────────────┼────────────────┐
                                                     │                │                │
                                                [Bybit API]      [PostgreSQL]    [Web Dashboard]
```

## Quick Start

```bash
# 1. Copy and fill environment file
cp .env.example .env
# Edit .env with your credentials

# 2. Start all services
docker-compose up -d

# 3. Access dashboard
open http://localhost:3000
```

## Configuration

All settings can be configured via the web dashboard at http://localhost:3000/settings or via `.env`.

### Required credentials

| Variable | Description |
|---|---|
| `TELEGRAM_API_ID` | From https://my.telegram.org |
| `TELEGRAM_API_HASH` | From https://my.telegram.org |
| `TELEGRAM_PHONE` | Your phone number |
| `TELEGRAM_CHANNEL_ID` | Target channel ID to monitor |
| `ANTHROPIC_API_KEY` | Claude API key |
| `BYBIT_API_KEY` | Bybit API key (Trade permission only, **no withdrawal**) |
| `BYBIT_API_SECRET` | Bybit API secret |

### Security notes

- Create Bybit API key with **TRADE** permissions only — never enable withdrawal
- `ENCRYPTION_KEY` must be a stable 32-byte base64 string — changing it will break stored encrypted keys
- `SECRET_KEY` must be a strong random string for JWT signing
- `.env` is in `.gitignore` — never commit it

## Components

### Backend (`/backend`)

| File | Purpose |
|---|---|
| `app/services/telegram_listener.py` | Telethon userbot monitoring channel |
| `app/services/ai_parser.py` | Claude API signal classification |
| `app/services/trade_engine.py` | Trade orchestration logic |
| `app/services/bybit_executor.py` | pybit v5 API wrapper |
| `app/services/position_monitor.py` | Bybit WebSocket position tracker |
| `app/services/notifier.py` | Telegram bot notifications |

### Frontend (`/frontend`)

Next.js 14 dashboard with dark theme:
- `/` — Dashboard with PnL chart and summary
- `/trades` — Active open positions
- `/history` — Closed trade history with CSV export
- `/signals` — Raw Telegram signal log
- `/settings` — Configuration panel

## Signal Format (Portuguese)

The AI parser handles these signal types:

```
NEW_TRADE:
  SHORT SUI 🔽
  Entrada: 0.903 - 0.9055
  SL: 0.9185
  Alavancagem: 30x
  TP1: 0.8895 / TP2: 0.8830 / TP3: 0.8755 / TP4: 0.8615
  #mack

UPDATE_SL:  "Mover SL do SUI para o ponto de entrada"
DCA:        "DCA SUI em 0.9150"
CLOSE:      "Fechar posicao SUI"
PARTIAL:    "Fechar 50% da posicao SUI"
```

## Development

```bash
# Backend tests
cd backend && pip install -r requirements.txt
pytest tests/ -v

# Backend dev server
uvicorn app.main:app --reload

# Frontend dev
cd frontend && npm install --legacy-peer-deps
npm run dev
```

## Paper Trading

Set `paper_trading = true` in settings (default). In paper mode:
- All trade logic runs normally
- No real orders are placed on Bybit
- Uses $10,000 mock balance
- Position fills are simulated

Switch to live mode only after verifying paper trade behavior.
