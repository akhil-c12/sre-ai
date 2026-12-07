# SRE Agent Guide

This directory contains the LangGraph application and its experiment runner.
The workflow investigates Kubernetes incidents and returns a diagnosis. Its
MCP tool allowlist is read only; it does not apply mitigations.

## Workflow

```text
Kubernetes, Prometheus, and Jaeger
                 |
          Triage symptoms
                 |
          Investigation plan
                 |
     Parallel RCA task workers
                 |
      Supervisor and final report
```

`graph.py` assembles the parent graph. Triage gathers telemetry, the planner
turns symptoms into prioritized tasks, `rca_agent.py` investigates scheduled
tasks, and the supervisor can request more evidence or return the final report.
RCA results are merged by task priority in `models/reducers.py`.

| Area | Location |
| --- | --- |
| Agent nodes | `agents/` |
| State schemas and report models | `models/` |
| Prompts | `prompts/` |
| MCP tool setup and diagnosis submission | `tools/` |
| Runtime configuration | `config/settings.py` |
| Experiment setup and collection | `experiments_runner/` |
| Experiment evaluation | `evaluation/` |
| Regression and integration checks | `tests/` |

## Workflow modes

Set `architecture` in an agent configuration or pass it to `run_sre_agent`.
Omitting it selects `multi_agent`.

| Mode | Behavior |
| --- | --- |
| `multi_agent` | Heuristic telemetry triage, DataGraph grounded planning, parallel RCA workers, supervisor review. |
| `react_baseline` | One ReAct agent investigates with the available MCP tools. |
| `planner_no_grounding` | Multi-agent workflow; planner gets no DataGraph dependencies. |
| `agentic_triage` | A ReAct agent gathers symptoms instead of the heuristic telemetry checks. |
| `no_planner` | Creates one RCA task per symptom without a planner model call; all tasks start in the first batch. |

Prompt overrides are passed with `prompts_config`. The keys are
`planner_agent`, `planner_no_grounding`, `agentic_triage`, `react_baseline`,
`triage_agent`, `rca_agent`, and `supervisor_agent`. The ablation-specific
planner and triage prompts are selected by their mode, so a normal planner or
triage override cannot silently replace them.

## Run the agent

Install dependencies from the repository root, then start the local graph UI
from this directory:

```bash
poetry install
cd sre-agent
poetry run langgraph dev
```

For a direct run, execute from `sre-agent/` so the project modules resolve:

```python
import asyncio
from launch_experiment import run_sre_agent

result, elapsed_seconds = asyncio.run(run_sre_agent(
    app_name="Hotel Reservation",
    fault_name="Network delay",
    app_summary="A hotel reservation microservice application.",
    target_namespace="test-hotel-reservation",
    trace_service_starting_point="frontend",
    architecture="multi_agent",
))
print(result["final_report"])
```

The graph can also be invoked directly with a complete `SreParentState`. Direct
graph calls do not perform the architecture validation that
`run_sre_agent` performs.

## Run experiment batches

`automated_experiment.py` reads scenarios from
`experiments_runner/fault-scenarios/` and agent configurations from
`experiments_runner/agent-configurations/`. Only entries with `"execute": true`
are selected. The runner asks before starting, provisions Kind and AIOpsLab,
checks readiness, runs the agent, evaluates the report, saves JSON results, and
cleans up the cluster.

```bash
cd sre-agent
poetry run python automated_experiment.py
```

Live experiments can create and delete a Kind cluster, inject faults, contact
external model and observability services, and write result files. Use a
dedicated test environment and configure `.env` at the repository root first.
The dataset collection workflow is separate; see
`experiments_runner/collect_dataset.py --help` for its options.

## Runtime settings

Copy `.env.example` to `.env` in the repository root. Common settings include:

| Variable | Purpose |
| --- | --- |
| `OPENAI_API_KEY` and optional fallback pairs | Model credentials |
| `OPENAI_ADMIN_API_KEY` and fallback admin keys | Verify model usage budgets |
| `MAX_TOOL_CALLS` | Investigation budget per RCA worker |
| `TRIAGE_MAX_TOOL_CALLS` | Agentic triage budget; defaults to the RCA budget |
| `RCA_TASKS_PER_ITERATION` | Maximum RCA tasks scheduled in one supervisor cycle |
| `TARGET_NAMESPACE` | Kubernetes namespace used by runtime integrations |
| `PROMETHEUS_SERVER_URL`, `JAEGER_URL` | Observability endpoints |
| `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD` | DataGraph connection |
| `AIOPSLAB_DIR` | AIOpsLab checkout for live experiment runs |
| `RESULTS_PATH` | Experiment result directory |

Agent configurations can override the tool budgets and task batch size. Each
batch configuration starts from the environment defaults, so values from the
previous configuration do not carry over.

## Development notes

- Preserve the state keys exchanged between the parent graph and child graphs.
- Keep each RCA task focused on its `investigation_goal` and target resource.
- RCA workers may run concurrently; avoid shared mutable state in worker code.
- Tool calls are restricted by the configured MCP allowlist in
  `config/settings.py`.
- Offline checks are standalone scripts under `tests/`; several integration
  checks require Kubernetes, Neo4j, MCP, or model credentials.
