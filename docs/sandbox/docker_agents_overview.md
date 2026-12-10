# Agent sandbox container implementation

Explanation of the contained agent session as its files build it: the agent image
(`docker/agents/Dockerfile.agents`), the egress proxy (`docker/agents/proxy/Dockerfile.proxy`
and `squid.conf`), and the two services, two networks, and limits in
`docker-compose.agents.yaml`. The threat model and the reasoning behind each control are in
[agent-sandbox.md](agent-sandbox.md); this page walks the implementation, line by line, the
way the other pages here walk an inference service.

> Note: This document explains the actual implementation in `docker/agents/Dockerfile.agents`,
> `docker/agents/proxy/Dockerfile.proxy`, `docker/agents/proxy/squid.conf`,
> `docker/agents/opencode.sandbox.json`, and `docker-compose.agents.yaml`, invoked by
> `make agent-sandbox` in `make/agents.mk`. Those files are the source of truth; this document
> follows them.

## Table of Contents

<!-- toc:start -->

1. [Design](#design)
2. [The agent image](#the-agent-image)
   1. [Toolchain sources](#toolchain-sources)
   2. [CLI pins](#cli-pins)
   3. [Runtime packages](#runtime-packages)
   4. [Python toolchain](#python-toolchain)
   5. [Login-shell PATH](#login-shell-path)
   6. [Environment and user](#environment-and-user)
3. [The proxy image](#the-proxy-image)
4. [Compose integration](#compose-integration)
   1. [The proxy service](#the-proxy-service)
   2. [The agent service](#the-agent-service)
   3. [Networks](#networks)
5. [The wrapper](#the-wrapper)
6. [Interface](#interface)
7. [Reference implementation](#reference-implementation)

<!-- toc:end -->

## Design

An agent is a general-purpose mutator: it edits a repository, runs compilers, and installs
packages. The security model is therefore OS-level isolation, not the permission rules the
CLIs enforce internally. Three facts carry it:

- The `agent` service sits on an `internal: true` network with no route to the internet
  except the proxy, and the proxy forwards only to an allowlist of domains.
- The rootfs is read-only; only a bind-mounted git worktree and tmpfs caches are writable,
  so a compromised session's damage is git-recoverable.
- No GPU, no host credential mounts; exactly one scoped key is injected per session.

| Service | Container | Image | Networks |
|---------|-----------|-------|----------|
| `agent-proxy` | `agent-proxy` | `Dockerfile.proxy` | `agent-internal`, `agent-egress` |
| `agent` | `agent-<name>`, one per `run --rm` | `Dockerfile.agents` | `agent-internal` |

The compose file is separate so `make up` never starts it. `make agent-sandbox` is the
wrapper; a bare `docker compose -f docker-compose.agents.yaml run --rm agent` works but
without the worktree, secret, and seeded-settings handling the wrapper supplies.

## The agent image

### Toolchain sources

Two `FROM` stages, each pinned by tag:

```dockerfile
ARG UV_VERSION=0.11.28
FROM ghcr.io/astral-sh/uv:${UV_VERSION} AS uv-source
FROM node:22.14.0-bookworm-slim
```

The `ARG` precedes the first `FROM` because a build argument used in a `FROM` must be
declared in the global scope, or it expands to empty and the stage name is invalid. uv comes
from its published image rather than a curl installer, so it is pinned by a
digest-resolvable tag like every other image in the repository. The `uv-source` stage
contributes one file, the `uv` binary, copied to `/usr/local/bin/uv`.

### CLI pins

```dockerfile
ARG OPENCODE_VERSION=1.17.18
ARG CLAUDE_CODE_VERSION=2.1.212
ARG PYRIGHT_VERSION=1.1.411
ARG PYTHON_VERSION=3.12.11
```

Both CLIs and the pyright language server install globally with `npm install -g` at exact
versions, then `npm cache clean --force`. `make agent-versions` compares these pins against
the npm registry. Version currency is managed by rebuilding against a new pin, never by
in-place self-update: `DISABLE_AUTOUPDATER=1` covers Claude Code, and the OpenCode
configuration copied to `/etc/opencode/opencode.json` and selected through `OPENCODE_CONFIG`
sets `autoupdate` false and `share` disabled. That file lives on the read-only rootfs so the
agent's home directory can be an ephemeral tmpfs.

### Runtime packages

`git` for the worktree workflow; `curl` and `ca-certificates` for egress and the acceptance
checks; `jq`, `ripgrep`, and `make`; `gcc` and `libc6-dev` to build a source distribution should a
dependency group resolve to one, though every `dev` and `sandbox` pin currently ships a
wheel. `shellcheck` is deliberately absent: the `dev` group pins
`shellcheck-py`, which is the binary the workstation gate runs, and an apt copy on `PATH`
would be a second version reachable by the same command.

### Python toolchain

uv installs the interpreter under `/opt/uv/python` and creates `/opt/pyenv` from the
lockfile with `uv sync --active --frozen --only-group dev --only-group sandbox`, the same form
`make/agents.mk` uses to provision a `TIER=sandbox` worktree, so the image and that tier are
the same environment by construction. `--only-group` rather than `--group`: the latter adds
the groups to the project dependencies and would drag in torch and the CUDA stack, gigabytes
the image has no use for. `sandbox` is the GPU-less test extent and `dev` carries ruff, mypy,
shellcheck, and pytest.

Every path uv writes is pinned because the rootfs is read-only and `$HOME` is a small tmpfs
at run time: `UV_PYTHON_INSTALL_DIR` and `UV_TOOL_DIR` under `/opt`, baked into the image;
`UV_CACHE_DIR=/tmp/uv-cache`, on the writable tmpfs. The manifests are kept under
`/opt/sandbox-env` as the image's record of what `/opt/pyenv` was built from. The image
therefore depends on `uv.lock`, and `make agent-sandbox-build` is required after a dependency
change.

### Login-shell PATH

The make wrapper launches `sh -lc`, and Debian's `/etc/profile` assigns `PATH`
unconditionally, discarding the image's `ENV PATH` addition. `python3` then resolves to the
bare `/usr/local/bin` interpreter, which carries none of the sandbox environment, while ruff,
mypy, and shellcheck survive only by sitting in the default `PATH`, which makes the breakage
look like a missing package rather than a lost `PATH`. `/etc/profile.d/10-agent-path.sh`
prepends `/opt/pyenv/bin` after that assignment. Both mechanisms are kept: `ENV` for non-login invocations, the profile
fragment for login shells.

### Environment and user

| Variable | Value | Purpose |
|----------|-------|---------|
| `AI_SANDBOX` | `1` | Marks a contained session; `make/quality.mk` reads it to invoke the pinned tools bare and to announce the lock check it cannot run |
| `ENABLE_LSP_TOOL` | `1` | Claude Code's native LSP tool; pyright serves both CLIs |
| `DISABLE_AUTOUPDATER` | `1` | See CLI pins |
| `HTTP_PROXY`, `HTTPS_PROXY`, lower-case forms | `http://agent-proxy:3128` | Tells well-behaved clients where the proxy is; defense in depth only, the network is the enforcement |
| `NO_PROXY`, `no_proxy` | `localhost,127.0.0.1,agent-proxy` | |
| `OPENCODE_CONFIG` | `/etc/opencode/opencode.json` | The sandbox-only OpenCode configuration |

`USER node`, uid 1000, is the user the node base already ships and matches the host user that
owns the bind-mounted worktree, so writes to it need no root. `WORKDIR /work`. There is no
`ENTRYPOINT`; `CMD ["bash"]` is overridden by the wrapper, so one image serves both tools.

## The proxy image

`Dockerfile.proxy` builds on `debian:bookworm-20250203-slim` and installs
`squid=5.7-2+deb12u6` exactly, because this container is the sole arbiter of egress for every
session: an unversioned install would let the component enforcing the allowlist change under
a pinned base. The version is what bookworm-security offers, and that archive supersedes
rather than accumulates, so when a later revision lands the build fails with "Version not
found", which is the loud, correct signal to review the advisory and bump. `ca-certificates`
is left unpinned as a data package whose purpose is to carry the current trust store. The
image `EXPOSE`s 3128 and runs `squid -N -d 1`: foreground as PID 1, logging to stderr.

`squid.conf` is a deny-by-default forward proxy. Only the `172.31.0.0/16` subnet may use it;
CONNECT is refused to anything but 443 and any request to a port other than 80 or 443 is
denied. HTTPS is allowlisted by CONNECT host with no TLS interception, so no private CA is
installed and no traffic is decrypted. A leading dot on a `dstdomain` entry covers the apex
and every subdomain, and only the dotted form is listed because squid rejects an entry that
is already a subdomain of another. The proxy caches nothing, deletes the `X-Forwarded-For`
header and the `Via` header, and writes an access log of every reached domain to
`/var/log/squid/access.log`, readable with `docker exec agent-proxy cat` on that path.
[agent-sandbox.md](agent-sandbox.md) records why each domain is on the list.

## Compose integration

### The proxy service

`agent-proxy` runs with `no-new-privileges`, `cap_drop: ALL`, and `read_only: true`, adding
back only `SETUID` and `SETGID`, which squid needs to bind its port and drop to its helper
user. It is bounded because it is the container with real internet, and an unbounded proxy
defeats the point of bounding the thing it proxies for:

| Limit or mount | Value |
|----------------|-------|
| `memory` | 256M |
| `pids` | 256 |
| `/var/spool/squid` | tmpfs, 64M |
| `/var/log/squid` | tmpfs, 32M |
| `/var/run` | tmpfs, 16M |

It joins both networks: real internet through `agent-egress`, reachability from the sandbox
through `agent-internal`. `restart: "no"`; `make agent-sandbox-clean` tears it down.

### The agent service

`agent` runs with the same three hardening settings and no added capabilities. The writable
surfaces are the bind-mounted worktree and three tmpfs mounts, and nothing else. The tmpfs
flags `noexec`, `nosuid`, and `nodev` are Docker's defaults, spelled out because they are
load-bearing: `tests/conftest.py` relocates pytest's temporary directory after probing for
them, and `AGENTS.md` tells agents to build under `/work` because nothing else can execute. A
switch to the long-form mount syntax would drop them silently.

| Mount | Size | Purpose |
|-------|------|---------|
| `/home/node` | 256M, mode 0700, uid and gid 1000 | Ephemeral home; the seeded CLI settings live here |
| `/tmp` | 4G, mode 1777 | The uv cache and scratch files; the size was set for the former Rust harness's crate registry, which sessions unpacked here (b6402ab) |
| `/work/.venv` | 16M, mode 0755 | Masks the worktree's `.venv`, which points at a host interpreter that does not exist here; small on purpose, so an actual install exhausts it and says so rather than building a second environment over the mount |
| `${AGENT_WORKTREE}` | bind, read-write | `/work`, the git worktree; damage stays inside it |

`AGENT_WORKTREE` is required with no default (`${AGENT_WORKTREE:?...}`): a bare
`docker compose run agent` would otherwise mount the current directory, the repository root
with `.env` included. The build and teardown targets pass a placeholder, since neither uses
the mount.

The resource limits all sit under `deploy.resources.limits`, because compose refuses to see
both the short `cpus:` form and the `deploy` form in one service, and memory was already
there:

| Limit | Value | Reason |
|-------|-------|--------|
| `memory` | 32G | Sized for the former Rust harness loading a real checkpoint on its CPU backend (b6402ab); editing, linting, and the test suite need far less. It leaves the 128 GB host three quarters free, and a runaway session can claim all of it |
| `cpus` | 24.0 | A bug ceiling, not an attack ceiling: a runaway parallel build or test run degrades the session, not the workstation, and an unattended session is when that happens. 24 of the 9950X's 32 threads keeps parallel work fast and the host responsive |
| `pids` | 4096 | The fork-bomb ceiling, on the same reasoning |

Environment: exactly one scoped secret is populated by the wrapper and the other is left
empty. A Claude Code session carries `CLAUDE_CODE_OAUTH_TOKEN`, a subscription token minted
by `claude setup-token` on the host, with no API key and no `~/.claude` mount; an OpenCode
session carries `RUNPOD_API_KEY`. `TERM` and `COLORTERM` pass through for rendering only.
`depends_on: agent-proxy`, `working_dir: /work`, `restart: "no"`, and a `command` of `bash`
that the wrapper overrides with the CLI invocation.

### Networks

| Network | `internal` | Members | Purpose |
|---------|------------|---------|---------|
| `agent-internal` | true | `agent`, `agent-proxy` | No internet; containers reach only each other. Fixed subnet `172.31.0.0/16` so the proxy's `localnet` ACL matches |
| `agent-egress` | false | `agent-proxy` | Real egress, used only by the proxy |

`internal: true` on `agent-internal` is the enforcement; the `HTTP_PROXY` variables in the
image are convenience. Because the subnet is fixed, only one compose project may hold the
network at a time, so the wrapper pins the project name to `ai-agents` (`AGENTS_PROJECT`)
rather than letting it default to the per-worktree directory name, which would fail across
worktrees with "Pool overlaps with other one on this address space".

## The wrapper

`make agent-sandbox AGENT=claude|opencode NAME=<task>` creates the worktree
`../ai-experiments-<name>` if absent, loads the one secret the chosen agent needs from the
environment or from `~/.config/ai-experiments/agent-secrets.env`, and runs
`docker compose -f docker-compose.agents.yaml -p ai-agents run --rm --name agent-<name> agent sh -lc "<cmd>"`
with `AGENT_WORKTREE` set to the worktree and the other agent's secret set to empty. For a
Claude Code session the command first seeds `~/.claude.json`, `~/.claude/settings.json`
(model from `CLAUDE_MODEL`, effort from `EFFORT`, theme), and a `~/.claude/CLAUDE.md` banner
naming what the sandbox has, what it lacks, and the exact egress allowlist read from
`squid.conf`, so a session does not spend a turn rediscovering its limits. The home is tmpfs,
so nothing of this survives the session.

## Interface

| Target | Action |
|--------|--------|
| `make agent-sandbox` | A contained session: `AGENT=claude|opencode NAME=<task> [PROMPT="..."] [EFFORT=low] [CLAUDE_MODEL=...] [MODEL=...]` |
| `make agent-sandbox-build` | Rebuild both images; required after editing `Dockerfile.agents`, `proxy/*`, or `uv.lock` |
| `make agent-sandbox-clean` | Tear down the shared proxy container and the two networks; the inference stack is untouched |
| `make agent-versions` | Compare the CLI pins against the npm registry, check-only |
| `make agent-preflight` | Command-directory parity plus the supply-chain scan of both tool families |
| `make agent-export` | Export a session transcript: `AGENT=opencode|claude ID=<session-id>` |
| `make agent-run` | The uncontained batch rung for Claude Code on the host; it refuses OpenCode's `--auto` mode and points at the sandbox instead |

## Reference implementation

- `docker/agents/Dockerfile.agents` — two-stage build: uv source, then the node base with
  both CLIs and the lockfile environment.
- `docker/agents/proxy/Dockerfile.proxy` and `docker/agents/proxy/squid.conf` — the pinned
  squid and its deny-by-default allowlist.
- `docker/agents/opencode.sandbox.json` — autoupdate and sharing off.
- `docker-compose.agents.yaml` — the two services, the two networks, the tmpfs mounts, and
  the limits.
- `make/agents.mk` — the wrapper, the build and teardown targets, and the seeded settings.
- [agent-sandbox.md](agent-sandbox.md) — the threat model these files implement, the egress
  allowlist's reasons, the credential rules, and the quarterly review checklist.
