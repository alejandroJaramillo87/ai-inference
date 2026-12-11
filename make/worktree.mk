##@ Worktrees (parallel non-GPU work; see AGENTS.md)

.PHONY: worktree-clean worktree-ls

# Provisioning tier for `make worktree-<name>`. sandbox (the default) is the torch-free
# environment, enough for `make quality` and `make test`; full matches
# `make install`, so the worktree can run the hardware tier and GPU work without a
# follow-up manual sync. The tier is an explicit choice, never inferred.
TIER ?= sandbox

worktree-%: ## Create a git worktree ../ai-experiments-<name> on branch task/<name> (TIER=sandbox|full)
	@name="$*"; dir="../ai-experiments-$$name"; \
	case "$(TIER)" in \
	  sandbox|full) ;; \
	  *) printf '$(RED)[ERROR]$(RESET) Unknown TIER: %s\n' "$(TIER)"; \
	     printf '  Accepted: sandbox (torch-free, default), full (core and all groups)\n'; \
	     printf '  Command: make worktree-%s TIER=full\n' "$$name"; \
	     exit 1;; \
	esac; \
	if git worktree list --porcelain | grep -qx "worktree $$(cd .. 2>/dev/null && pwd)/ai-experiments-$$name"; then \
	  printf '[SKIP] worktree already exists: %s\n' "$$dir"; exit 0; \
	fi; \
	if [ -e "$$dir" ]; then \
	  printf '[ERROR] %s exists but is not a registered worktree\n' "$$dir"; \
	  printf '  Solution: inspect it, then remove it (rmdir if empty) and retry\n'; \
	  exit 1; \
	fi; \
	if git show-ref -q "refs/heads/task/$$name"; then \
	  git worktree add "$$dir" "task/$$name" || exit 1; \
	  printf '[OK] worktree: %s (reusing existing branch task/%s)\n' "$$dir" "$$name"; \
	else \
	  git worktree add "$$dir" -b "task/$$name" || exit 1; \
	  printf '[OK] worktree: %s (branch task/%s)\n' "$$dir" "$$name"; \
	fi; \
	printf '[INFO] GPU/benchmark work stays serialized across all worktrees (see AGENTS.md)\n'; \
	if [ "$(TIER)" = full ]; then \
	  printf '[RUN] Provisioning .venv (TIER=full): core and all groups\n'; \
	  sync_cmd="uv sync --frozen --all-groups"; \
	  ready="the hardware tier and GPU work are ready"; \
	else \
	  printf '[RUN] Provisioning .venv (TIER=sandbox): dev + sandbox groups (torch-free)\n'; \
	  sync_cmd="uv sync --frozen --only-group dev --only-group sandbox"; \
	  ready="make quality and make test are ready; the hardware tier needs TIER=full"; \
	fi; \
	if (cd "$$dir" && eval "$$sync_cmd"); then \
	  printf '[OK] .venv provisioned (TIER=%s): %s\n' "$(TIER)" "$$ready"; \
	else \
	  printf '[WARN] Could not auto-provision .venv (stale lock, offline, or uv missing)\n'; \
	  printf '  Solution: provision it manually in the new worktree\n'; \
	  printf '  Command: (cd %s && make install)\n' "$$dir"; \
	fi

# `make worktree-clean <name>`: make parses <name> as a second goal, not an argument,
# so capture it at parse time and register a no-op target for it. Guarded to fire only
# when worktree-clean is the first goal, so it can never shadow a real target.
ifeq ($(firstword $(MAKECMDGOALS)),worktree-clean)
WT_CLEAN_ARG := $(word 2,$(MAKECMDGOALS))
ifneq ($(WT_CLEAN_ARG),)
$(WT_CLEAN_ARG): ; @:
endif
endif

# Shared removal shell. Expects $$arg set; accepts a bare name, the task/<name>
# branch, or a worktree path (anything containing ai-experiments-). Exits 1 on
# failure so callers and scripts see the error.
#
# Each failure mode reports its own cause. A single "uncommitted changes? use
# FORCE=1" branch used to answer every failure, which misdiagnosed an
# already-removed worktree and recommended a flag that cannot apply to it.
# Branches are left alone: this removes worktrees, not refs.
define WORKTREE_REMOVE_SH
	case "$$arg" in \
	  *ai-experiments-*) name="$${arg##*ai-experiments-}" ;; \
	  task/*)            name="$${arg#task/}" ;; \
	  *)                 name="$$arg" ;; \
	esac; \
	dir="../ai-experiments-$$name"; \
	abs="$$(cd .. 2>/dev/null && pwd)/ai-experiments-$$name"; \
	here="$$(pwd -P)"; \
	case "$$here" in \
	  "$$abs"|"$$abs"/*) \
	    printf '$(RED)[ERROR]$(RESET) refusing to remove the worktree you are standing in: %s\n' "$$dir"; \
	    printf '  Removing it would leave this shell without a working directory\n'; \
	    printf '  Solution: change directory first, then retry\n'; \
	    printf '  Command: cd .. && make worktree-clean %s\n' "$$name"; \
	    exit 1;; \
	esac; \
	if ! git worktree list --porcelain | grep -qx "worktree $$abs"; then \
	  git worktree prune; \
	  printf '[SKIP] no such worktree: %s (already removed)\n' "$$dir"; \
	  exit 0; \
	fi; \
	force=""; [ -n "$(FORCE)" ] && force="--force"; \
	if git worktree remove $$force "$$dir"; then \
	  printf '[OK] removed worktree: %s\n' "$$dir"; \
	else \
	  dirty="$$(git -C "$$dir" status --porcelain 2>/dev/null)"; \
	  if [ -n "$$dirty" ]; then \
	    printf '$(RED)[ERROR]$(RESET) %s has uncommitted changes:\n' "$$dir"; \
	    printf '%s\n' "$$dirty" | sed 's/^/  /'; \
	    printf '  These are NOT recoverable once removed\n'; \
	    printf '  Command: make worktree-clean %s FORCE=1\n' "$$name"; \
	  else \
	    printf '$(RED)[ERROR]$(RESET) could not remove %s (see the git error above)\n' "$$dir"; \
	  fi; \
	  exit 1; \
	fi
endef

# Explicit target so a bare `make worktree-clean` cannot match the worktree-% creation
# pattern (which would create a worktree named "clean").
worktree-clean: ## Remove a worktree: make worktree-clean <name> (name, task/<name>, or path)
	@arg="$(or $(WT_CLEAN_ARG),$(NAME))"; \
	if [ -z "$$arg" ]; then \
	  printf '[ERROR] worktree-clean requires a name: make worktree-clean <name>\n'; \
	  printf '  Also accepted: make worktree-clean NAME=<name>; make worktree-clean-<name>\n'; \
	  printf '  Existing worktrees:\n'; git worktree list | sed 's/^/    /'; exit 1; \
	fi; \
	$(WORKTREE_REMOVE_SH)

worktree-clean-%: ## Remove the worktree ../ai-experiments-<name>
	@arg="$*"; \
	$(WORKTREE_REMOVE_SH)

worktree-ls: ## List git worktrees
	@git worktree list
