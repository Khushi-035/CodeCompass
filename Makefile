COMPOSE := docker compose -f infra/compose.yaml --profile prod

.PHONY: help setup up down stop logs ps models rebuild-frontend test test-backend test-frontend lint reset

help: ## Show available commands
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2}'

setup: ## Create local .env files from the examples (first run only)
	@test -f backend/.env || cp backend/.env.example backend/.env
	@test -f frontend/.env || cp frontend/.env.example frontend/.env
	@echo "Edit backend/.env and set JWT_SECRET_KEY (32+ characters) before 'make up'."

up: ## Build and start the full stack
	$(COMPOSE) up --build -d

models: ## Pull the local Ollama chat + embedding models (one-time)
	docker exec codecompass-ollama ollama pull llama3.2:3b
	docker exec codecompass-ollama ollama pull mxbai-embed-large:latest

stop: ## Stop services, keep data
	$(COMPOSE) stop

down: ## Remove containers, keep data volumes
	$(COMPOSE) down

reset: ## Remove containers AND data volumes (destructive)
	$(COMPOSE) down -v

logs: ## Tail logs for all services
	$(COMPOSE) logs -f --tail=100

ps: ## Show service status
	$(COMPOSE) ps

rebuild-frontend: ## Rebuild only the frontend after UI changes
	$(COMPOSE) up --build -d frontend

test: test-backend test-frontend ## Run all tests

test-backend: ## Run backend unit tests
	cd backend && python -m pytest tests/unit -q

test-frontend: ## Run frontend unit tests
	cd frontend && npm test

lint: ## Lint the frontend
	cd frontend && npm run lint
