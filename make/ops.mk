##@ Monitoring & Debugging

.PHONY: health list-models logs logs-cpu logs-gpu logs-vllm shell-cpu shell-gpu
.PHONY: shell-vllm status update-models

# Each service's health endpoint, as service:port:path.
HEALTH_ENDPOINTS := llama-cpu:8001:/v1/health llama-gpu:8002:/v1/health vllm-gpu:8003:/health

# Services start one at a time (make up <service>), and make down <service> removes
# the container, so a service with no container is [SKIP], not a failure. --all
# lists exited and created containers too, so a service that failed to start, or
# is in a crash loop, reads [DOWN]. The probe is curl -f, as in the compose
# healthchecks: llama.cpp answers 503 while the model loads.
status: ## Show status of all services
	@echo "$(CYAN)Service Status:$(RESET)"
	docker compose -f $(INFER_COMPOSE) ps
	@echo ""
	@echo "$(CYAN)Health Check Summary:$(RESET)"
	@up=$$(docker compose -f $(INFER_COMPOSE) ps --all --services 2>/dev/null); \
	for e in $(HEALTH_ENDPOINTS); do \
		svc=$${e%%:*}; port=$${e#*:}; port=$${port%%:*}; path=$${e##*:}; \
		if ! printf '%s\n' "$$up" | grep -qx "$$svc"; then \
			echo "$(BLUE)[SKIP] $$svc ($$port): not running$(RESET)"; \
		elif docker compose -f $(INFER_COMPOSE) exec -T "$$svc" curl -sf -o /dev/null "http://localhost:$$port$$path" 2>/dev/null; then \
			echo "$(GREEN)[OK] $$svc ($$port)$(RESET)"; \
		else \
			echo "$(RED)[DOWN] $$svc ($$port)$(RESET)"; \
		fi; \
	done

logs: ## Show logs from all services
	docker compose -f $(INFER_COMPOSE) logs -f

logs-gpu: ## Show logs from GPU services only
	docker compose -f $(INFER_COMPOSE) logs -f llama-gpu vllm-gpu

logs-cpu: ## Show logs from CPU service
	docker compose -f $(INFER_COMPOSE) logs -f llama-cpu

logs-vllm: ## Show logs from vLLM service specifically
	docker compose -f $(INFER_COMPOSE) logs -f vllm-gpu

# Prints each reply's body and HTTP status. No -f, so a 503 still shows its body
# ("Loading model" from llama.cpp); the status line matters for vLLM, whose /health
# answers 200 with an empty body. Only a failed connection reads as not responding:
# the old `curl | jq` pipeline took jq's exit status, which is 0 on empty input.
health: ## Perform detailed health check on all services
	@echo "$(CYAN)Performing detailed health checks...$(RESET)"
	@echo "$(CYAN)CPU Service:$(RESET)"
	@out=$$(curl -s --max-time 5 -w '\nHTTP %{http_code}' http://localhost:8001/v1/health) && printf '%s\n' "$$out" || echo "$(RED)CPU (8001): Not responding$(RESET)"
	@echo "$(CYAN)GPU Services:$(RESET)"
	@out=$$(curl -s --max-time 5 -w '\nHTTP %{http_code}' http://localhost:8002/v1/health) && printf '%s\n' "$$out" || echo "$(RED)GPU (8002): Not responding$(RESET)"
	@out=$$(curl -s --max-time 5 -w '\nHTTP %{http_code}' http://localhost:8003/health) && printf '%s\n' "$$out" || echo "$(RED)vLLM (8003): Not responding$(RESET)"

##@ Development & Shell Access

shell-gpu: ## Shell access to GPU container
	docker compose -f $(INFER_COMPOSE) exec llama-gpu /bin/bash

shell-cpu: ## Shell access to CPU container
	docker compose -f $(INFER_COMPOSE) exec llama-cpu /bin/bash

shell-vllm: ## Shell access to vLLM container
	docker compose -f $(INFER_COMPOSE) exec vllm-gpu /bin/bash

##@ Model Management

update-models: ## Update model cache and permissions
	@echo "$(CYAN)Updating model cache...$(RESET)"
	@if [ -d "/mnt/ai-data/models" ]; then \
		sudo chown -R $(USER):$(USER) /mnt/ai-data/models/; \
		echo "$(GREEN)Model directory permissions updated.$(RESET)"; \
	else \
		echo "$(YELLOW)Model directory /mnt/ai-data/models not found.$(RESET)"; \
	fi

list-models: ## List available models in /mnt/ai-data/models
	@echo "$(CYAN)Available models:$(RESET)"
	@if [ -d "/mnt/ai-data/models" ]; then \
		ls -la /mnt/ai-data/models/; \
	else \
		echo "$(RED)Model directory /mnt/ai-data/models not found.$(RESET)"; \
	fi

