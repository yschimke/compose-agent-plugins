# Documentation

## Using the plugins

| Page | What it covers |
| --- | --- |
| [Host setup](host-setup.md) | Installing, updating and configuring each host. Start here. |
| [Troubleshooting](troubleshooting.md) | Problems we have hit, by symptom, with fixes |
| [Hooks](hooks.md) | What the hooks do in each harness, and the `pr-watch` settings |
| [Guidelines review](design-guidelines-review.md) | Reviewing a screen against its catalog's design guidelines |
| [Cursor](cursor.md) | Cursor installer, MCP Apps, Cloud Agents, smoke test, marketplace |
| [OpenCode](opencode.md) | OpenCode installer, the same config by hand, authentication |

## Rules for changing them

| Page | Read it before |
| --- | --- |
| [Agent rules](agent-rules.md) (R1–R4) | Changing any plugin, skill or tool. Breaking one is a bug. |
| [Adoption](adoption.md) | Adding a default skill, a plugin or a front-door install step |
| [Distribution](distribution.md) | Touching a marketplace or registry listing, or the token |

The [README](../README.md#development) says how manifests are generated and which checks to run.

## Plans

| Page | Status |
| --- | --- |
| [Product split](product-split.md) | In progress: one plugin, CLI and server per tool |
| [Repository consolidation](repository-consolidation.md) | Proposal, first two steps done; also the line between this repository and yschimke/skills |

## Records

| Page | What it holds |
| --- | --- |
| [Harness matrix](harness-matrix.md) | What has been observed in each host, by version and date |
| [`evidence/`](evidence) | The dated runs behind the matrix. They keep the names used at the time, so don't follow them as instructions. |
| [`evals/`](../evals/README.md) | Prompts that test the skills and wiring |
