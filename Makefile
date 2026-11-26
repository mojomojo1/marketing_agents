SHELL := /bin/bash
PYTHON ?= python3

ifneq (,$(wildcard ./.env))
    include .env
    export
endif

.PHONY: help install generate deploy-terraform deploy-lakehouse deploy-catalog deploy-ontology-lineage deploy-bq-agent deploy-adk-agent verify test all

help: ## Show available setup and deployment targets
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-26s\033[0m %s\n", $$1, $$2}'

install: ## Create local Python virtualenv and install dependencies
	$(PYTHON) -m venv .venv
	.venv/bin/pip install --upgrade pip
	.venv/bin/pip install -r requirements.txt
	.venv/bin/pip install -e agents/marketing_decisioning_agent

generate: ## Generate deterministic synthetic travel marketing & lakehouse datasets locally
	$(PYTHON) data_generator/generate_synthetic_datasets.py

deploy-terraform: ## (Optional) Provision GCP APIs, GCS bucket, BigLake connection & IAM via Terraform
	cd terraform && terraform init && terraform apply -var="project_id=$(PROJECT_ID)" -var="region=$(REGION)" -var="bq_location=$(BQ_LOCATION)"

deploy-lakehouse: generate ## Upload lakehouse files to GCS & provision BigQuery tables, Property Graphs, BQML, TimesFM 3.0 & TabFM
	bash scripts/01_provision_lakehouse_and_bq.sh

deploy-catalog: ## Provision Knowledge Catalog Glossary, Aspects, Gemini AI Enrichment Scans & Change Requests
	$(PYTHON) scripts/02_provision_knowledge_catalog_and_enrichment.py

deploy-ontology-lineage: ## Provision Enterprise Ontology Property Graph (SUBCLASS_OF) & End-to-End Cloud Data Lineage
	$(PYTHON) scripts/03_provision_ontology_and_lineage.py

deploy-bq-agent: ## Provision Agentic BigQuery Conversational Analytics Data Agent
	$(PYTHON) scripts/04_provision_bq_data_agent.py

deploy-adk-agent: ## Build & deploy ADK + Managed BigQuery MCP Decisioning Agent to Cloud Run (+ optional Gemini Enterprise)
	bash scripts/05_deploy_adk_agent.sh

verify: ## Run end-to-end health checks across BigQuery Graph, Knowledge Catalog, Data Lineage & Agent endpoints
	bash scripts/verify_e2e.sh

test: ## Run unit & syntax validation tests
	$(PYTHON) -m unittest discover -s agents/marketing_decisioning_agent/tests -p "test_*.py"

all: deploy-lakehouse deploy-catalog deploy-ontology-lineage deploy-bq-agent deploy-adk-agent verify ## Full end-to-end deployment
