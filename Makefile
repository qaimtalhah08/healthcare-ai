# ============================================================
#  Healthcare AI Platform — Makefile
#  Run `make` (or `make help`) to see all commands.
#
#  Note: `make` is not built into Windows. To use it on Windows:
#    - install via Chocolatey:  choco install make
#    - or use WSL / Git Bash
#  Otherwise, run the underlying `docker compose ...` commands directly.
# ============================================================

COMPOSE := docker compose
SVC     ?=                 # optional service, e.g. `make rebuild SVC=backend`

.DEFAULT_GOAL := help
.PHONY: help env up up-fg down restart rebuild reset ps status logs health \
        eval seed-check db-shell backend-shell urls clean

help: ## Show this help
	@echo ""
	@echo "  Healthcare AI — available commands:"
	@echo ""
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "    \033[36m%-16s\033[0m %s\n", $$1, $$2}'
	@echo ""
	@echo "  Tips:"
	@echo "    make rebuild SVC=backend   rebuild a single service"
	@echo "    make logs SVC=backend      tail one service's logs"
	@echo ""

# ---------- setup ----------
env: ## Create .env from template if it doesn't exist
	@if [ -f .env ]; then \
		echo ".env already exists — leaving it untouched."; \
	else \
		cp .env.example .env && echo "Created .env from .env.example — now fill in your Azure keys."; \
	fi

# ---------- lifecycle ----------
up: ## Build & start all services (detached)
	$(COMPOSE) up -d --build

up-fg: ## Build & start all services (foreground / live logs)
	$(COMPOSE) up --build

down: ## Stop all services (keeps the database)
	$(COMPOSE) down

restart: ## Restart all services (no rebuild)
	$(COMPOSE) restart $(SVC)

rebuild: ## Rebuild & restart (all, or one with SVC=backend)
	$(COMPOSE) up -d --build $(SVC)

reset: ## ⚠️  Wipe the DB volume and start fresh (re-runs schema + seed)
	$(COMPOSE) down -v
	$(COMPOSE) up -d --build

# ---------- inspection ----------
ps: ## Show container status
	$(COMPOSE) ps

status: ps ## Alias for ps

logs: ## Tail logs (all, or one with SVC=backend)
	$(COMPOSE) logs -f $(SVC)

health: ## Hit the backend health + metrics endpoints
	@echo "→ /health"  && curl -s http://localhost:8000/health  && echo ""
	@echo "→ /metrics (first lines)" && curl -s http://localhost:8000/metrics | head -5

# ---------- quality ----------
eval: ## Run the agent behaviour eval (5 scenarios, live API)
	$(COMPOSE) exec backend python evals/run_eval.py

seed-check: ## Print row counts to confirm the DB seeded correctly
	$(COMPOSE) exec postgres psql -U $${POSTGRES_USER:-healthcare} -d $${POSTGRES_DB:-healthcare_db} \
		-c "SELECT (SELECT count(*) FROM patients) AS patients, (SELECT count(*) FROM doctors) AS doctors, (SELECT count(*) FROM appointment_slots) AS slots;"

# ---------- shells ----------
db-shell: ## Open a psql shell in the postgres container
	$(COMPOSE) exec postgres psql -U $${POSTGRES_USER:-healthcare} -d $${POSTGRES_DB:-healthcare_db}

backend-shell: ## Open a bash shell in the backend container
	$(COMPOSE) exec backend bash

# ---------- helpers ----------
urls: ## Print all service URLs
	@echo ""
	@echo "  App (login here) ...... http://localhost:3000"
	@echo "  API docs (Swagger) .... http://localhost:8000/docs"
	@echo "  Backend health ........ http://localhost:8000/health"
	@echo "  Keycloak admin ........ http://localhost:8080/admin   (admin/admin)"
	@echo "  Grafana ............... http://localhost:3001"
	@echo "  Prometheus ............ http://localhost:9090"
	@echo "  Tempo ................. http://localhost:3200"
	@echo ""
	@echo "  App logins: emily / james / agent1 / admin1 / doctor1..6   (password: Boss)"
	@echo ""

clean: ## ⚠️  Stop everything and remove the DB volume
	$(COMPOSE) down -v