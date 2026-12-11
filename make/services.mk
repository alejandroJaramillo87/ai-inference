##@ Service Management

.PHONY: down restart up

# The services `make up` starts, by compose service name.
INFER_SERVICES := llama-cpu llama-gpu vllm-gpu

# The two that load a model onto the one GPU. vllm-gpu reserves 85% of the card by
# default (GPU_MEMORY_UTILIZATION in its entrypoint) and refuses to start when that
# much is not free, so it cannot come up beside a loaded llama-gpu. `make up` therefore
# starts at most one of them, and not while the other is already running.
GPU_SERVICES := llama-gpu vllm-gpu

# `make up llama-cpu` names the service as a second goal. When up is the first goal,
# every later goal is a service: they are checked here, at parse time, and given a
# no-op rule each so make does not go looking for a target called llama-cpu. Anywhere
# else a service name is not a goal at all.
ifeq (up,$(firstword $(MAKECMDGOALS)))
UP_SERVICES := $(sort $(wordlist 2,$(words $(MAKECMDGOALS)),$(MAKECMDGOALS)))
UP_UNKNOWN := $(filter-out $(INFER_SERVICES),$(UP_SERVICES))
ifneq ($(UP_UNKNOWN),)
$(error make up: unknown service: $(UP_UNKNOWN). Services: $(INFER_SERVICES))
endif
ifeq ($(words $(filter $(GPU_SERVICES),$(UP_SERVICES))),2)
$(error make up: llama-gpu and vllm-gpu cannot share the GPU; start one of them)
endif
ifneq ($(UP_SERVICES),)
$(eval $(UP_SERVICES):;@:)
endif
# The GPU service not being started, when one is: the one that must not be running.
UP_OTHER_GPU := $(if $(filter $(GPU_SERVICES),$(UP_SERVICES)),$(filter-out $(UP_SERVICES),$(GPU_SERVICES)))
endif

up: ## Start services by name: make up <llama-cpu|llama-gpu|vllm-gpu> [...]
	@if [ -z "$(UP_SERVICES)" ]; then \
		echo "$(RED)[ERROR] make up needs a service: make up <service>$(RESET)"; \
		echo "  Services: $(INFER_SERVICES)"; \
		echo "  llama-gpu and vllm-gpu both load onto the GPU; start one at a time"; \
		exit 2; \
	fi
	@if [ -n "$(UP_OTHER_GPU)" ] && \
		docker compose -f $(INFER_COMPOSE) ps --services 2>/dev/null | grep -qx "$(UP_OTHER_GPU)"; then \
		echo "$(RED)[ERROR] $(UP_OTHER_GPU) is running and holds the GPU$(RESET)"; \
		echo "  Stop it first: docker compose -f $(INFER_COMPOSE) stop $(UP_OTHER_GPU)"; \
		echo "  Or stop every service: make down"; \
		exit 1; \
	fi
	@echo "$(CYAN)Starting $(UP_SERVICES)...$(RESET)"
	docker compose -f $(INFER_COMPOSE) up -d $(UP_SERVICES)
	@echo "$(GREEN)Started $(UP_SERVICES). Use 'make status' to check health.$(RESET)"

down: ## Stop all AI services
	@echo "$(CYAN)Stopping all AI services...$(RESET)"
	docker compose -f $(INFER_COMPOSE) down
	@echo "$(GREEN)All services stopped.$(RESET)"

restart: ## Restart the services that are up
	@echo "$(CYAN)Restarting AI services...$(RESET)"
	docker compose -f $(INFER_COMPOSE) restart
	@echo "$(GREEN)Services restarted.$(RESET)"
