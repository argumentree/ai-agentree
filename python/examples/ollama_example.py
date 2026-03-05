"""
AIAgentree SDK - Ollama / Local LLM Integration Example

This example shows how to integrate AIAgentree with locally-running LLMs
via Ollama. Works with Llama, Mistral, Nemotron, and any Ollama-supported model.

Prerequisites:
    pip install ollama
    pip install -e sdk/python

    # Also need Ollama running locally with a model:
    ollama pull llama3.1
    ollama pull mistral
    ollama pull nemotron-mini  # NVIDIA Nemotron
"""

import os
import ollama
from aiagentree import (
    AgentreeClient,
    TracedAgent,
    ReasoningExtractor,
    DECISION_SYSTEM_PROMPT,
    DECISION_SYSTEM_PROMPT_SIMPLE,
    format_decision_prompt,
)

# Configuration
AGENTREE_API_KEY = os.environ.get("AGENTREE_API_KEY", "ask_your_key")
AGENTREE_BASE_URL = os.environ.get("AGENTREE_BASE_URL", "http://localhost:5000")
AGENTREE_TENANT_ID = os.environ.get("AGENTREE_TENANT_ID", "your-tenant-id")

# Initialize AIAgentree client
agentree = AgentreeClient(
    api_key=AGENTREE_API_KEY,
    base_url=AGENTREE_BASE_URL,
    tenant_id=AGENTREE_TENANT_ID,
)


def example_llama():
    """
    Example with Meta's Llama 3.1

    Llama handles JSON output well with the full structured prompt.
    """
    print("\n=== Example: Llama 3.1 ===\n")

    with TracedAgent(
        client=agentree,
        workflow_id="support_ticket",
        entity_type="ticket",
        entity_id="TICKET-001",
        title="Support Ticket Triage",
        agent_id="llama-support",
    ) as agent:
        response = agent.chat(
            llm=ollama,
            message="Triage this support ticket: Customer reports app crashes when uploading files > 10MB. Premium tier, first report of this issue.",
            context={
                "customer_tier": "premium",
                "issue_type": "crash",
                "file_size_trigger": "10MB",
                "previous_reports": 0,
            },
            model="llama3.1",
        )

        print(f"Trace ID: {agent.trace_id}")
        print(f"Extracted steps: {len(agent.extracted_reasoning.get('steps', []))}")
        print(f"\nDecision: {agent.extracted_reasoning.get('decision', {}).get('action')}")


def example_mistral():
    """
    Example with Mistral

    Mistral is great at following instructions and produces clean JSON.
    """
    print("\n=== Example: Mistral ===\n")

    with TracedAgent(
        client=agentree,
        workflow_id="code_review",
        entity_type="pull_request",
        entity_id="PR-1234",
        title="Code Review Decision",
        agent_id="mistral-reviewer",
    ) as agent:
        response = agent.chat(
            llm=ollama,
            message="Review this PR: Adds caching layer to API. 500 lines changed, modifies 3 core modules. Author is a new contributor.",
            context={
                "lines_changed": 500,
                "modules_affected": 3,
                "author_status": "new_contributor",
                "has_tests": True,
            },
            model="mistral",
        )

        print(f"Trace ID: {agent.trace_id}")

        # Show extracted reasoning
        for step in agent.extracted_reasoning.get("steps", [])[:3]:
            print(f"  Step: {step['title']}")
            print(f"    Category: {step['category']}")
            print(f"    Confidence: {step.get('confidence', 'N/A')}")


def example_nemotron():
    """
    Example with NVIDIA Nemotron

    Nemotron excels at technical reasoning and structured output.
    """
    print("\n=== Example: Nemotron ===\n")

    with TracedAgent(
        client=agentree,
        workflow_id="infrastructure_change",
        entity_type="change_request",
        entity_id="CR-5678",
        title="Infrastructure Change Approval",
        agent_id="nemotron-ops",
    ) as agent:
        response = agent.chat(
            llm=ollama,
            message="Evaluate this infrastructure change: Increase API rate limits from 100/min to 500/min. Peak traffic is 80/min. Last incident was 6 months ago.",
            context={
                "current_limit": 100,
                "proposed_limit": 500,
                "peak_traffic": 80,
                "months_since_incident": 6,
            },
            model="nemotron-mini",  # or "nemotron" for larger model
        )

        print(f"Trace ID: {agent.trace_id}")
        print(f"Response preview: {response[:300]}...")


def example_manual_smaller_models():
    """
    Manual extraction for smaller models that struggle with JSON

    For models like phi, tinyllama, etc., use simpler prompts
    and freeform extraction.
    """
    print("\n=== Example: Manual Extraction (Smaller Models) ===\n")

    # Use simpler prompt for smaller models
    response = ollama.chat(
        model="phi",  # or any smaller model
        messages=[
            {"role": "system", "content": DECISION_SYSTEM_PROMPT_SIMPLE},
            {"role": "user", "content": format_decision_prompt(
                "Should we approve this expense report? Amount: $450, category: office supplies.",
                context={"amount": 450, "category": "office_supplies"},
            )},
        ],
    )

    response_text = response["message"]["content"]
    print(f"Raw response: {response_text[:500]}...")

    # Extract - handles both JSON and freeform text
    extractor = ReasoningExtractor()
    extracted = extractor.extract(response_text)

    print(f"\nExtracted {len(extracted.get('steps', []))} steps")
    print(f"Decision: {extracted.get('decision', {}).get('action', 'not detected')}")

    # Now create trace manually
    trace = agentree.start_trace(
        agent_id="phi-approver",
        workflow_id="expense_approval",
        entity_type="expense_report",
        entity_id="EXP-001",
    )

    for step in extracted.get("steps", []):
        trace.add_step(
            temp_id=step["temp_id"],
            title=step["title"],
            category=step["category"],
            text=step.get("text"),
        )

    decision = extracted.get("decision")
    if decision:
        trace.seal(
            decision_id="d_EXP-001",
            action=decision.get("action", "unknown"),
            rationale_summary=decision.get("rationale"),
        )
        trace.transform()

    print(f"Trace ID: {trace.trace_id}")


def example_generic_callable():
    """
    Generic callable interface - works with any LLM

    As long as your LLM wrapper accepts messages and returns text,
    TracedAgent will work with it.
    """
    print("\n=== Example: Generic Callable ===\n")

    # Define a simple callable that wraps any LLM
    def my_custom_llm(messages, **kwargs):
        """Your custom LLM wrapper."""
        # This could be any LLM - vLLM, TGI, custom API, etc.
        response = ollama.chat(
            model=kwargs.get("model", "llama3.1"),
            messages=messages,
        )
        return response["message"]["content"]

    # TracedAgent works with callables
    with TracedAgent(
        client=agentree,
        workflow_id="generic_decision",
        entity_type="item",
        entity_id="ITEM-001",
    ) as agent:
        response = agent.chat(
            llm=my_custom_llm,  # Pass your callable
            message="Evaluate this item for purchase: Price $299, rating 4.5/5, 1000 reviews.",
            model="llama3.1",  # Passed to your callable via kwargs
        )

        print(f"Trace ID: {agent.trace_id}")


if __name__ == "__main__":
    print("AIAgentree + Ollama (Local LLMs) Integration Examples")
    print("=" * 50)
    print("\nSupported models: Llama, Mistral, Nemotron, Phi, and more")

    # Check if Ollama is available
    try:
        ollama.list()
        print("Ollama is running. Starting examples...\n")

        example_llama()
        # example_mistral()
        # example_nemotron()
        # example_manual_smaller_models()
        # example_generic_callable()

    except Exception as e:
        print(f"Ollama not available: {e}")
        print("Start Ollama with: ollama serve")
