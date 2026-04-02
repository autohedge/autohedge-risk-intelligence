# autohedge-risk-intelligence

AI/ML engine untuk analisa macro events, on-chain forensics, dan sentiment analysis.

## Overview

Risk Intelligence Engine adalah otak dari AutoHedge yang mendeteksi high-risk events dan menghitung probabilitas terjadinya risiko tersebut. Engine ini mengkonsumsi data dari berbagai sumber:

- **Macro Data**: Federal Reserve (FRED), CPI/Employment data, economic indicators
- **On-Chain Data**: Whale movements, exchange inflows, token unlocks
- **Sentiment Data**: Twitter/X, Discord, news sentiment

## Features

- Real-time risk scoring untuk market events
- WebSocket untuk live risk alerts
- ML-based probability calculation
- Historical event tracking
- Prometheus metrics & OpenTelemetry tracing

## Installation

```bash
# Clone repo
git clone https://github.com/useautohedge/autohedge-risk-intelligence.git
cd autohedge-risk-intelligence

# Install dengan poetry
poetry install

# Atau dengan pip
pip install -e .
```

## Configuration

```bash
# Copy env template
cp .env.example .env

# Edit sesuai environment
vim .env
```

## Running

```bash
# Development
poetry run uvicorn autohedge_risk_intelligence.api.app:app --reload --port 8000

# Production
docker-compose up -d
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/risk/score` | Calculate risk score untuk event |
| GET | `/risk/events` | List active high-risk events |
| GET | `/health` | Health check |
| GET | `/metrics` | Prometheus metrics |
| WS | `/ws/risk-alerts` | Real-time risk alerts |

## Development

```bash
# Run tests
poetry run pytest

# Run dengan coverage
poetry run pytest --cov=autohedge_risk_intelligence

# Format code
poetry run ruff format .

# Lint
poetry run ruff check .

# Type check
poetry run mypy .

# Pre-commit hooks
poetry run pre-commit install
```

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `REDIS_URL` | Redis connection URL | `redis://localhost:6379/0` |
| `DATABASE_URL` | PostgreSQL URL | `postgresql://user:pass@localhost/risk` |
| `LOG_LEVEL` | Logging level | `INFO` |
| `API_KEY` | API key untuk external auth | - |
| `JWT_SECRET` | Secret untuk JWT tokens | - |
| `MLFLOW_TRACKING_URI` | MLflow server URI | `http://localhost:5000` |

## Tech Stack

- **Python 3.11+**
- **FastAPI** — API framework
- **PyTorch** — ML framework
- **Redis** — Caching & message broker
- **Celery** — Background tasks
- **PostgreSQL** — Data storage
- **MLflow** — ML experiment tracking

## Contributing

1. Fork repo
2. Create feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open Pull Request

Lihat [CONTRIBUTING.md](CONTRIBUTING.md) untuk detail lebih lanjut.

## License

MIT License - see [LICENSE](LICENSE) untuk details.

## Links

- [Main Documentation](docs/README.md)
- [API Reference](docs/api.md)
- [ML Models](docs/models.md)
