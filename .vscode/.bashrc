# VS Code terminal aliases for SRE Agent
alias sre-config='cd "$(git rev-parse --show-toplevel)/sre-agent" && poetry run python -m experiments_runner.config_editor_cli'
