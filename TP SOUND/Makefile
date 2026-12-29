SHELL := /bin/sh
COMPOSE := docker compose

up:
	test -f .env || (echo "Create .env from .env.example first" && exit 1)
	$(COMPOSE) up -d --build
logs:
	$(COMPOSE) logs -f --tail=200
down:
	$(COMPOSE) down
migrate:
	$(COMPOSE) run --rm api alembic upgrade head
smoke:
	curl -fsS http://localhost/healthz
dev-api:
	uvicorn backend.main:app --reload --port 8000
dev-web:
	cd frontend && npm install && npm run dev
