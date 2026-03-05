"""
AIAgentree SDK - Convenience wrapper for instrument_llm().

Usage:
    from aiagentree import instrument_llm

    traced = instrument_llm(openai_client, agentree_client, "claim_review")
    response = traced.chat.completions.create(
        model="gpt-4",
        messages=[...],
        _entity_id="CLM-4821",
    )
"""

from .auto import TracedLLM


def instrument_llm(llm_client, client, workflow_id, **opts):
    """
    Wrap any LLM client with automatic decision tracing.

    Args:
        llm_client: The LLM client to wrap (OpenAI, Anthropic, etc.)
        client: AgentreeClient instance
        workflow_id: Workflow identifier
        **opts: Additional options passed to TracedLLM (agent_id, entity_type, auto_transform)

    Returns:
        TracedLLM: A drop-in replacement with tracing enabled
    """
    return TracedLLM(llm_client, client, workflow_id, **opts)
