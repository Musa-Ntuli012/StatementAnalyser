.PHONY: help up down logs ps build restart test test-backend test-frontend lint clean reset

help:
	@echo "Statement Analyser commands"
	@echo "  make up             Build and start the complete application"
	@echo "  make down           Stop containers without deleting data"
	@echo "  make logs           Follow API, worker, frontend and database logs"
	@echo "  make ps             Show container health"
	@echo "  make test           Run backend and frontend test suites locally"
	@echo "  make lint           Run Ruff, mypy and the frontend production build"
	@echo "  make reset          DELETE all Docker volumes and local application data"

up:
	docker compose up --build -d
	@echo "Open http://localhost:$${FRONTEND_PORT:-3000}"

down:
	docker compose down

logs:
	docker compose logs -f --tail=200

ps:
	docker compose ps

build:
	docker compose build

restart:
	docker compose restart

test: test-backend test-frontend

test-backend:
	cd backend && .venv/bin/pytest

test-frontend:
	cd frontend && npm test

lint:
	cd backend && .venv/bin/ruff check app tests
	cd backend && .venv/bin/mypy app
	cd frontend && npm run build

clean:
	rm -rf frontend/dist backend/.coverage backend/htmlcov

reset:
	@echo "WARNING: this permanently deletes the PostgreSQL and model volumes."
	@printf "Type RESET to continue: "; read answer; test "$$answer" = "RESET"
	docker compose down -v --remove-orphans
