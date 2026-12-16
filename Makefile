.DEFAULT_GOAL := help
RUN := docker compose run --rm --entrypoint bash airflow-cli -c
AIRFLOW := docker compose exec airflow-scheduler airflow
TARGET ?= dev  # dbt target: dev (DuckDB) or prod (Databricks), e.g. make dbt-build TARGET=prod

help: ## List targets
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN{FS=":.*?## "}{printf "  %-16s %s\n", $$1, $$2}'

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
	$(RUN) 'cd /opt/airflow && python -m pytest -q tests'

trigger: ## Trigger the DuckDB pipeline (ucl_medallion)
	$(AIRFLOW) dags trigger ucl_medallion

trigger-databricks: ## Trigger the Databricks pipeline (ucl_medallion_databricks)
	$(AIRFLOW) dags trigger ucl_medallion_databricks

dbt-debug: ## Check the dbt connection (TARGET=dev|prod)
	$(RUN) 'cd $$DBT_PROJECT_DIR && $$DBT_EXECUTABLE debug --target $(strip $(TARGET))'

dbt-build: ## Build and test every dbt model (TARGET=dev|prod)
	$(RUN) 'cd $$DBT_PROJECT_DIR && $$DBT_EXECUTABLE build --target $(strip $(TARGET))'

dbt-prod-debug: ## Check the Databricks connection
	$(MAKE) dbt-debug TARGET=prod

sync-bronze: ## Upload new bronze files to the Databricks volume
	$(RUN) 'python -m ucl.common.databricks_sync'

parity: ## Compare gold tables between DuckDB and Databricks
	$(RUN) 'python -m ucl.checks.target_parity'

source-checks: ## Re-run the day-1 source availability checks
	$(RUN) 'python -m ucl.checks.source_checks'
