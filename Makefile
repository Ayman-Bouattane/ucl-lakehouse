.DEFAULT_GOAL := help
DBT := docker compose run --rm --entrypoint bash airflow-cli -c

help: ## List targets
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN{FS=":.*?## "}{printf "  %-14s %s\n", $$1, $$2}'

build: ## Build the Airflow and Superset images
	docker compose build

up: ## Start the stack (Airflow :8080, Superset :8088, MLflow :5000)
	docker compose up -d

down: ## Stop the stack (keeps volumes)
	docker compose down

ps: ## Show service status
	docker compose ps

logs: ## Follow logs of all services
	docker compose logs -f --tail=100

test: ## Run the Python tests inside the Airflow image
	$(DBT) 'cd /opt/airflow && python -m pytest -q tests'

trigger: ## Trigger the ucl_medallion DAG in Airflow
	docker compose exec airflow-scheduler airflow dags trigger ucl_medallion

dbt-debug: ## Check the dbt connection for DBT_TARGET (default dev)
	$(DBT) 'cd $$DBT_PROJECT_DIR && $$DBT_EXECUTABLE debug --target $${DBT_TARGET:-dev}'

dbt-build: ## Run and test all dbt models for DBT_TARGET (default dev)
	$(DBT) 'cd $$DBT_PROJECT_DIR && $$DBT_EXECUTABLE build --target $${DBT_TARGET:-dev}'

dbt-prod-debug: ## Check the Databricks connection
	$(DBT) 'cd $$DBT_PROJECT_DIR && $$DBT_EXECUTABLE debug --target prod'
