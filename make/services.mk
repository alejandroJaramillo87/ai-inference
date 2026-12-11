##@ Service Management

.PHONY: down restart up

# The services `make up` and `make down` take, by compose service name.
INFER_SERVICES := llama-cpu llama-gpu vllm-gpu

# The two that load a model onto the one GPU. vllm-gpu reserves 85% of the card by
# default (GPU_MEMORY_UTILIZATION in its entrypoint) and refuses to start when that
# much is not free, so it cannot come up beside a loaded llama-gpu. `make up` therefore
# starts at most one of them, and not while the other is already running.
GPU_SERVICES := llama-gpu vllm-gpu

# `make up llama-cpu` and `make down llama-cpu` name the service as a second goal. When
# up or down is the first goal, every later goal is a service: they are checked here, at
# parse time, and given a no-op rule each so make does not go looking for a target
# called llama-cpu. Anywhere else a service name is not a goal at all.
SERVICE_GOAL := $(filter up down,$(firstword $(MAKECMDGOALS)))
ifneq ($(SERVICE_GOAL),)
GOAL_SERVICES := $(sort $(wordlist 2,$(words $(MAKECMDGOALS)),$(MAKECMDGOALS)))
GOAL_UNKNOWN := $(filter-out $(INFER_SERVICES),$(GOAL_SERVICES))
ifneq ($(GOAL_UNKNOWN),)
$(error make $(SERVICE_GOAL): unknown service: $(GOAL_UNKNOWN). Services: $(INFER_SERVICES))
endif
ifneq ($(GOAL_SERVICES),)
$(eval $(GOAL_SERVICES):;@:)
endif
endif

ifeq ($(SERVICE_GOAL),up)
ifeq ($(words $(filter $(GPU_SERVICES),$(GOAL_SERVICES))),2)
$(error make up: llama-gpu and vllm-gpu cannot share the GPU; start one of them)
endif
# The GPU service not being started, when one is: the one that must not be running.
UP_OTHER_GPU := $(if $(filter $(GPU_SERVICES),$(GOAL_SERVICES)),$(filter-out $(GOAL_SERVICES),$(GPU_SERVICES)))
endif

# `ps --services` lists restarting containers as well as running ones, so a GPU service
# in a crash loop still blocks the other.
up: ## Start services by name: make up <llama-cpu|llama-gpu|vllm-gpu> [...]
	@if [ -z "$(GOAL_SERVICES)" ]; then \
		echo "$(RED)[ERROR] make up needs a service: make up <service>$(RESET)"; \
		echo "  Services: $(INFER_SERVICES)"; \
		echo "  llama-gpu and vllm-gpu both load onto the GPU; start one at a time"; \
		exit 2; \
	fi
	@if [ -n "$(UP_OTHER_GPU)" ] && \
		docker compose -f $(INFER_COMPOSE) ps --services 2>/dev/null | grep -qx "$(UP_OTHER_GPU)"; then \
		echo "$(RED)[ERROR] $(UP_OTHER_GPU) is running and holds the GPU$(RESET)"; \
		echo "  Stop it first: make down $(UP_OTHER_GPU)"; \
		exit 1; \
	fi
	@echo "$(CYAN)Starting $(GOAL_SERVICES)...$(RESET)"
	docker compose -f $(INFER_COMPOSE) up -d $(GOAL_SERVICES)
	@echo "$(GREEN)Started $(GOAL_SERVICES). Use 'make status' to check health.$(RESET)"

# Named services are stopped and removed (`rm`, not `stop`), so no stopped container is
# left behind for a later restart to bring back. Bare, the whole stack comes down,
# including containers of services no longer in the compose file (--remove-orphans).
down: ## Stop every service, or only those named: make down [service ...]
ifneq ($(GOAL_SERVICES),)
	@echo "$(CYAN)Stopping $(GOAL_SERVICES)...$(RESET)"
	docker compose -f $(INFER_COMPOSE) rm --stop --force $(GOAL_SERVICES)
	@echo "$(GREEN)Stopped $(GOAL_SERVICES).$(RESET)"
else
	@echo "$(CYAN)Stopping all AI services...$(RESET)"
	docker compose -f $(INFER_COMPOSE) down --remove-orphans
	@echo "$(GREEN)All services stopped.$(RESET)"
endif

# Only the running services: a bare `docker compose restart` also starts stopped
# containers, which could put both GPU services on the card at once.
restart: ## Restart the running services
	@running=$$(docker compose -f $(INFER_COMPOSE) ps --services --status running 2>/dev/null); \
	if [ -z "$$running" ]; then \
		echo "[INFO] No service is running. Start one with: make up <service>"; \
	else \
		set -- $$running; \
		echo "$(CYAN)Restarting $$*...$(RESET)"; \
		docker compose -f $(INFER_COMPOSE) restart "$$@" && \
		echo "$(GREEN)Restarted $$*.$(RESET)"; \
	fi
