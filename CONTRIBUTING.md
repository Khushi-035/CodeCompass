# Contributing to CodeCompass

Thanks for your interest! This guide gets you from clone to a passing test run.

## Setup

```bash
make setup     # create backend/.env and frontend/.env
make up        # build and start the stack
make models    # pull the local Ollama models (one-time)
```

See the [README](README.md) for the Windows (PowerShell) equivalents if you do not have `make`.

## Project layout

- `backend/app/api/v1/` – HTTP routes (thin; delegate to services)
- `backend/app/services/` – indexing, retrieval, change sets, validation
- `backend/app/graph/` – LangGraph query workflow
- `frontend/src/features/` – feature-based UI modules

More detail lives in [docs/architecture.md](docs/architecture.md).

## Running tests

```bash
make test-backend    # pytest
make test-frontend   # jest
make lint            # eslint
```

## Pull requests

1. Branch from `main` and keep each PR focused on one change.
2. Add or update tests for behavior you change.
3. Make sure `make test` and `make lint` pass.
4. Describe *what* changed and *why* in the PR description.
