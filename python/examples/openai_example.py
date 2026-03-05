"""
AIAgentree SDK - OpenAI GPT Integration Example

This example shows three ways to integrate AIAgentree with OpenAI's GPT models:
1. TracedAgent context manager (recommended for most use cases)
2. TracedLLM wrapper (drop-in replacement)
3. Function calling with schema (most structured)

Prerequisites:
    pip install openai
    pip install -e sdk/python
"""

import os
from openai import OpenAI
from aiagentree import (
    AgentreeClient,
    TracedAgent,
    TracedLLM,
    DECISION_SYSTEM_PROMPT,
    format_decision_prompt,
    get_openai_function_schema,
)

# Configuration
AGENTREE_API_KEY = os.environ.get("AGENTREE_API_KEY", "ask_your_key")
AGENTREE_BASE_URL = os.environ.get("AGENTREE_BASE_URL", "http://localhost:5000")
AGENTREE_TENANT_ID = os.environ.get("AGENTREE_TENANT_ID", "your-tenant-id")
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")

# Initialize clients
agentree = AgentreeClient(
    api_key=AGENTREE_API_KEY,
    base_url=AGENTREE_BASE_URL,
    tenant_id=AGENTREE_TENANT_ID,
)

openai_client = OpenAI(api_key=OPENAI_API_KEY)


def example_1_traced_agent():
    """
    Method 1: TracedAgent context manager

    Best for: Simple integration, automatic everything
    """
    print("\n=== Example 1: TracedAgent ===\n")

    with TracedAgent(
        client=agentree,
        workflow_id="claim_review",
        entity_type="insurance_claim",
        entity_id="CLM-2024-001",
        title="Insurance Claim Review",
    ) as agent:
        response = agent.chat(
            llm=openai_client,
            message="Review this insurance claim for $15,000 property damage. Customer has been with us for 5 years, no prior claims.",
            context={
                "claim_amount": 15000,
                "claim_type": "property_damage",
                "customer_tenure_years": 5,
                "prior_claims": 0,
            },
            model="gpt-4",  # Passed to OpenAI
        )

        print(f"Trace ID: {agent.trace_id}")
        print(f"Response: {response[:500]}...")
        print(f"Extracted steps: {len(agent.extracted_reasoning.get('steps', []))}")


def example_2_traced_llm():
    """
    Method 2: TracedLLM wrapper

    Best for: Drop-in replacement, minimal code changes
    """
    print("\n=== Example 2: TracedLLM Wrapper ===\n")

    # Wrap your OpenAI client
    traced_openai = TracedLLM(
        llm=openai_client,
        client=agentree,
        workflow_id="claim_review",
        agent_id="gpt-claims-processor",
    )

    # Use exactly like regular OpenAI client
    response = traced_openai.chat.completions.create(
        model="gpt-4",
        messages=[
            {"role": "system", "content": DECISION_SYSTEM_PROMPT},
            {"role": "user", "content": format_decision_prompt(
                "Review claim CLM-2024-002 for $8,500 auto damage",
                context={"claim_amount": 8500, "claim_type": "auto"}
            )},
        ],
        # Trace metadata (stripped before sending to OpenAI)
        _entity_id="CLM-2024-002",
        _entity_type="auto_claim",
        _title="Auto Claim Review",
    )

    print(f"Response: {response.choices[0].message.content[:500]}...")


def example_3_function_calling():
    """
    Method 3: OpenAI Function Calling with AIAgentree schema

    Best for: Maximum structure, guaranteed JSON output
    """
    print("\n=== Example 3: Function Calling ===\n")

    # Get the AIAgentree function schema
    decision_function = get_openai_function_schema()

    # Start trace manually
    trace = agentree.start_trace(
        agent_id="gpt-claims-processor",
        workflow_id="claim_review",
        entity_type="insurance_claim",
        entity_id="CLM-2024-003",
    )

    # Call OpenAI with function
    response = openai_client.chat.completions.create(
        model="gpt-4",
        messages=[
            {"role": "user", "content": "Review claim CLM-2024-003 for $25,000 flood damage. Customer tier: platinum. Region: high-risk flood zone."},
        ],
        functions=[decision_function],
        function_call={"name": "submit_decision"},
    )

    # Parse the function call result
    import json
    function_args = json.loads(response.choices[0].message.function_call.arguments)

    print(f"Parsed decision: {json.dumps(function_args, indent=2)[:1000]}...")

    # Submit to trace
    for inp in function_args.get("inputs_considered", []):
        trace.add_input(inp["key"], inp["value"], inp.get("source"))

    for step in function_args.get("reasoning_steps", []):
        trace.add_step(
            temp_id=step["id"],
            title=step["title"],
            category=step.get("category", "other"),
            text=step["reasoning"],
            confidence=step.get("confidence"),
        )

        # Add relations
        for supported_id in step.get("supports", []):
            trace.add_relation(supported_id, step["id"], is_pro=True)
        for opposed_id in step.get("opposes", []):
            trace.add_relation(opposed_id, step["id"], is_pro=False)

    decision = function_args.get("decision", {})
    trace.seal(
        decision_id="d_CLM-2024-003",
        action=decision.get("action", "unknown"),
        confidence=decision.get("confidence"),
        rationale_summary=decision.get("rationale"),
        alternatives_considered=decision.get("alternatives_considered", []),
    )

    # Transform to argument tree
    result = trace.transform()
    print(f"Trace ID: {trace.trace_id}")
    print(f"Transform result: {result}")


if __name__ == "__main__":
    print("AIAgentree + OpenAI Integration Examples")
    print("=" * 50)

    if not OPENAI_API_KEY:
        print("Set OPENAI_API_KEY environment variable to run examples")
    else:
        example_1_traced_agent()
        # example_2_traced_llm()
        # example_3_function_calling()
