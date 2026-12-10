# docker/agents

The build context for the contained agent session: the agent image, its egress proxy, and
the OpenCode configuration the image copies in. The services (`agent`, `agent-proxy`),
their networks and the one scoped key the compose file injects are defined in
[../../docker-compose.agents.yaml](../../docker-compose.agents.yaml), which is the source
of truth; this directory is what that definition builds from.

## Layout

<!-- inventory:build:start -->

| File | Purpose |
|------|---------|
| `Dockerfile.agents` | Containment image for coding agents (OpenCode + Claude Code). |

<!-- inventory:build:end -->

[proxy/](proxy/) holds `Dockerfile.proxy`, the Squid egress proxy, and `squid.conf`, the
allowlist that is the agent's only path out. `opencode.sandbox.json` is the OpenCode
configuration the image ships: autoupdate and sharing off.

## Traps

**The image is built from the lockfile.** `Dockerfile.agents` bakes the dev and sandbox
dependency groups in from `uv.lock`, so `make agent-sandbox-build` is required after changing
`uv.lock` or anything under this directory.

**Egress is the allowlist.** HTTPS is allowlisted by CONNECT host in `proxy/squid.conf`, with
no TLS interception, which is why `uv sync` cannot reach the pytorch index from inside a
session.

## Consumers

- `make agent-sandbox-build` builds both images; `make agent-sandbox` starts a session.
- [../../docs/sandbox/agent-sandbox.md](../../docs/sandbox/agent-sandbox.md) explains the
  containment model,
  [../../docs/sandbox/docker_agents_overview.md](../../docs/sandbox/docker_agents_overview.md)
  walks these files, and [../../docs/agents/](../../docs/agents/README.md) how the agents
  are run.
