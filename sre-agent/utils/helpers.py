"""Utility helper functions for SRE Agent."""
from langchain_core.messages import AIMessage
from collections import Counter
from typing import Optional
import logging


logger = logging.getLogger(__name__)


def get_insights_str(state) -> str:
    """Return a formatted string of insights gathered during exploration.
    
    Args:
        state: Agent state containing 'insights' list
        
    Returns:
        Formatted string of insights
    """
    if len(state["insights"]) > 0:
        return "\n- ".join([""] + state["insights"])
    else:
        return "No insights yet"


def get_prev_steps_str(state) -> str:
    """Return a formatted string of previous steps performed during exploration.
    
    Args:
        state: Agent state containing 'prev_steps' list
        
    Returns:
        Formatted string of previous steps
    """
    if len(state["prev_steps"]) > 0:
        return "\n- ".join([""] + state["prev_steps"])
    else:
        return "No previous steps yet"


def count_tool_calls(messages) -> dict:
    """Count tool call occurrences by tool name from state messages.
    
    Args:
        messages: List of messages from agent state
        
    Returns:
        Dictionary mapping tool names to call counts
    """
    return dict(Counter(_tool_call_names(messages)))


def _tool_call_names(messages) -> list[str]:
    """Read tool names from current LangChain messages and legacy OpenAI payloads."""
    names = []
    for message in messages:
        if not isinstance(message, AIMessage):
            continue

        # AIMessage.tool_calls is the normalized LangChain representation.
        names.extend(
            call["name"] for call in message.tool_calls
            if isinstance(call, dict) and isinstance(call.get("name"), str)
        )

        # Keep support for messages produced by older integrations. Avoid counting
        # the same call twice when both representations are populated.
        if not message.tool_calls:
            for call in message.additional_kwargs.get("tool_calls", []) or []:
                if not isinstance(call, dict):
                    continue
                function = call.get("function", {})
                name = function.get("name") if isinstance(function, dict) else None
                if isinstance(name, str):
                    names.append(name)
    return names


def count_non_submission_tool_calls(messages) -> int:
    """Count tool calls excluding submit_final_diagnosis.
    
    Args:
        messages: List of messages from agent state
        
    Returns:
        Number of tool calls (excluding submission tool)
    """
    return sum(name != "submit_final_diagnosis" for name in _tool_call_names(messages))


def get_system_prompt(state: dict, agent_name: str, default_prompt: str, state_key: Optional[str] = "prompts_config") -> str:
    """Determine which system prompt to use (default or custom from config).
    
    Args:
        state: Agent state containing potential 'prompts_config'
        agent_name: Key name for the agent in the config (e.g., 'triage_agent')
        default_prompt: The default system prompt string to use if no override exists
        state_key (Optional[str], optional): The key in `state` where prompt configurations are stored. Defaults to "prompts_config".
        
    Returns:
        The selected system prompt string
    """
    system_prompt = default_prompt
    prompt_configs = state.get(state_key, {})
    
    if isinstance(prompt_configs, dict):
        custom_prompt = prompt_configs.get(agent_name)
        if custom_prompt:
            system_prompt = custom_prompt
            logger.info(f"Using custom system prompt for {agent_name}.")
        else:
            logger.info(f"No custom system prompt found for {agent_name}; using default.")
    
    return system_prompt
