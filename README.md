# SRE-AI

SRE Agent is a research system for investigating incidents in Kubernetes based
microservice applications. It combines observability data and language model
reasoning to identify symptoms, plan focused investigations, run RCA workers in
parallel, and produce a final diagnosis. It reports findings; the default tools
are configured for non destructive investigation.

The project is maintained by Akhil Chamala and builds on prior work by Marcello Martini.

## How an investigation works

```text
Cluster and observability data
             |
          Triage ------> symptoms
             |
          Planner ------> prioritized RCA tasks
             |
      Parallel RCA workers
             |
         Supervisor ------> final report
```

The graph is assembled in [`sre-agent/graph.py`](sre-agent/graph.py). Agent
logic lives in `sre-agent/agents/`, shared state and schemas in
`sre-agent/models/`, prompts in `sre-agent/prompts/`, and integrations in
`sre-agent/tools/` and the sibling `MCP-server/` project. The
`sre-agent/experiments_runner/` package provisions and evaluates repeatable
experiments. `Results/`, `notebooks/`, and `archive/` hold research outputs and
historical material; they are not runtime packages.

The standard graph can be selected alongside experimental variants: a single
ReAct baseline, planner without DataGraph grounding, agentic triage, and a
no-planner flow. See the [agent guide](sre-agent/README.md) for the architecture
options and their experiment configuration.

## Requirements

- Python 3.13 or newer
- Poetry
- An OpenAI API key; LangSmith is optional for tracing and experiment metrics
- Kubernetes, Prometheus, Jaeger, Neo4j, and AIOpsLab for live cluster runs
- Docker and Kind when using the included local testbeds

The package manifest is [`pyproject.toml`](pyproject.toml). The `MCP-server/`
directory is a separate project and may have its own setup requirements.

## Install

```bash
git clone https://github.com/akhil-c12/sre-ai.git
cd sre-ai
poetry install
cp .env.example .env
```

Edit `.env` with the credentials and service addresses for your environment.
Keep secrets out of source control. The example file documents the supported
variables, including model keys, tool budgets, tracing, observability services,
Neo4j, AIOpsLab, and result output paths.

## Run

Start LangGraph's local development server from the agent directory:

```bash
cd sre-agent
poetry run langgraph dev
```

For a programmatic run, use `run_sre_agent` from `launch_experiment.py` while
working in `sre-agent/` (or add that directory to `PYTHONPATH`):

```python
import asyncio
from launch_experiment import run_sre_agent

result, elapsed_seconds = asyncio.run(run_sre_agent(
    app_name="Hotel Reservation",
    fault_name="Network delay",
    app_summary="A hotel reservation microservice application.",
    target_namespace="test-hotel-reservation",
    trace_service_starting_point="frontend",
))
print(result["final_report"])
```

`run_sre_agent` also accepts an `architecture` argument. Supported values and
the experiment runner workflow are documented in
[`sre-agent/README.md`](sre-agent/README.md). Live experiments can create and
tear down clusters and inject faults; use the configured runner only against a
test environment.

## Configuration

Copy `.env.example` to `.env` and configure only the integrations used by your
run. Common settings include:

| Variable | Purpose |
| --- | --- |
| `OPENAI_API_KEY` | Primary model API key |
| `LANGSMITH_API_KEY` | Optional run tracing and token metrics |
| `MAX_TOOL_CALLS` | Investigation tool-call budget for each RCA worker |
| `TRIAGE_MAX_TOOL_CALLS` | Agentic triage budget; defaults to `MAX_TOOL_CALLS` |
| `RCA_TASKS_PER_ITERATION` | Number of RCA tasks scheduled per supervisor cycle |
| `TARGET_NAMESPACE` | Kubernetes namespace to investigate |
| `PROMETHEUS_SERVER_URL`, `JAEGER_URL` | Observability endpoints |
| `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD` | Optional DataGraph connection |
| `AIOPSLAB_DIR` | AIOpsLab checkout for automated experiments |
| `RESULTS_PATH` | Output directory for experiment results |

## Development

Offline regression checks are in `sre-agent/tests/`. Their files describe the
supported invocation commands and whether a cluster or credentials are needed.
The project also contains analysis notebooks and historical experiment data;
these are not required to run the agent.

Before changing an agent, preserve its state schema and graph contract. RCA
workers may execute concurrently, and experiment result fields are consumed by
the evaluation and analysis workflows.

## License and citation

See [`CITATION.cff`](CITATION.cff) for citation metadata. Check the repository
license and any dataset or dependency terms before redistributing artifacts.
