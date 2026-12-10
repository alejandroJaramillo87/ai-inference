##@ Python Environment (uv)

.PHONY: install shell update

install: ## Sync the uv environment (core and all groups)
	@echo "$(CYAN)Syncing uv environment...$(RESET)"
	uv sync --all-groups
	@echo "$(GREEN)Environment synced.$(RESET)"

update: ## Update Python dependencies (lock upgrade + sync + verification)
	./scripts/update/update_python.sh

shell: ## Show how to activate the project environment
	@echo "Run: source .venv/bin/activate (or prefix commands with 'uv run')"

