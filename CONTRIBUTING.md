# Contributing ke AutoHedge Risk Intelligence

Terima kasih atas minat kamu untuk berkontribusi!

## Development Setup

```bash
# Clone repo
git clone https://github.com/useautohedge/autohedge-risk-intelligence.git
cd autohedge-risk-intelligence

# Install poetry (jika belum)
curl -sSL https://install.python-poetry.org | python3 -

# Install dependencies
poetry install

# Install pre-commit hooks
poetry run pre-commit install

# Copy environment file
cp .env.example .env
# Edit .env dengan API keys kamu
```

## Running Development

```bash
# Run API server
poetry run uvicorn autohedge_risk_intelligence.api.app:app --reload

# Run tests
poetry run pytest

# Run tests dengan coverage
poetry run pytest --cov=autohedge_risk_intelligence

# Run linting
poetry run ruff check .
poetry run ruff format .

# Type checking
poetry run mypy .
```

## Code Style

Kita menggunakan:
- **Ruff** untuk linting dan formatting
- **mypy** untuk type checking
- **pytest** untuk testing

### Pre-commit Hooks

Pre-commit hooks akan otomatis:
- Check code style dengan ruff
- Run type checker mypy
- Check untuk security issues dengan bandit
- Check untuk hardcoded secrets

## Making Changes

1. Buat branch baru dari `main`
2. Make changes dengan clear commit messages
3. Run tests dan ensure semua pass
4. Create Pull Request dengan description yang jelas

### Commit Message Format

```
<type>: <description>

[optional body]
```

Types:
- `feat`: New feature
- `fix`: Bug fix
- `docs`: Documentation changes
- `refactor`: Code refactoring
- `test`: Test changes
- `chore`: Maintenance tasks

## Testing

Kita mengharapkan:
- Unit tests untuk semua functions/classes
- Integration tests untuk API endpoints
- Minimum 80% code coverage

## Questions?

Join Discord atau buat discussion di GitHub repo.
