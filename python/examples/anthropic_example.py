"""
AIAgentree SDK - Anthropic Claude Integration Example

This example shows how to integrate AIAgentree with Anthropic's Claude models:
1. TracedAgent context manager (recommended)
2. Claude Tool Use with AIAgentree schema
3. MCP-style integration (for Claude with native MCP support)

Prerequisites:
    pip install anthropic
    pip install -e sdk/python
"""

import os
from anthropic import Anthropic
from aiagentree import (
    AgentreeClient,
    TracedAgent,
    DECISION_SYSTEM_PROMPT,
    format_decision_prompt,
    get_anthropic_tool_schema,
    get_mcp_tools,
)

# Configuration
AGENTREE_API_KEY = os.environ.get("AGENTREE_API_KEY", "ask_your_key")
AGENTREE_BASE_URL = os.environ.get("AGENTREE_BASE_URL", "http://localhost:5000")
AGENTREE_TENANT_ID = os.environ.get("AGENTREE_TENANT_ID", "your-tenant-id")
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")

# Initialize clients
agentree = AgentreeClient(
    api_key=AGENTREE_API_KEY,
    base_url=AGENTREE_BASE_URL,
    tenant_id=AGENTREE_TENANT_ID,
)

anthropic_client = Anthropic(api_key=ANTHROPIC_API_KEY)


def example_1_traced_agent():
    """
    Method 1: TracedAgent context manager

    The TracedAgent automatically:
    - Injects structured output prompts
    - Parses Claude's response
    - Submits events to AIAgentree
    - Seals and transforms the trace
    """
    print("\n=== Example 1: TracedAgent with Claude ===\n")

    with TracedAgent(
        client=agentree,
        workflow_id="loan_review",
        entity_type="loan_application",
        entity_id="LOAN-2024-001",
        title="Loan Application Review",
    ) as agent:
        response = agent.chat(
            llm=anthropic_client,
            message="Review this loan application: $50,000 personal loan, applicant income $85,000/year, credit score 720, existing debt $15,000.",
            context={
                "loan_amount": 50000,
                "loan_type": "personal",
                "annual_income": 85000,
                "credit_score": 720,
                "existing_debt": 15000,
            },
            model="claude-3-opus-20240229",  # Passed to Anthropic
            max_tokens=2000,
        )

        print(f"Trace ID: {agent.trace_id}")
        print(f"Response preview: {response[:500]}...")

        if agent.extracted_reasoning:
            steps = agent.extracted_reasoning.get("steps", [])
            print(f"Extracted {len(steps)} reasoning steps:")
            for step in steps[:3]:
                print(f"  - {step['title']} ({step['category']})")


def example_2_tool_use():
    """
    Method 2: Claude Tool Use with AIAgentree schema

    Claude calls the submit_decision tool, which provides
    guaranteed structured output.
    """
    print("\n=== Example 2: Claude Tool Use ===\n")

    # Get the AIAgentree tool schema
    decision_tool = get_anthropic_tool_schema()

    # Start trace
    trace = agentree.start_trace(
        agent_id="claude-loan-processor",
        workflow_id="loan_review",
        entity_type="loan_application",
        entity_id="LOAN-2024-002",
    )

    # Call Claude with tool
    response = anthropic_client.messages.create(
        model="claude-3-opus-20240229",
        max_tokens=2000,
        tools=[decision_tool],
        messages=[
            {
                "role": "user",
                "content": "Review loan application LOAN-2024-002: $100,000 mortgage, applicant income $150,000, credit score 680, down payment 15%.",
            }
        ],
    )

    # Process tool use response
    for block in response.content:
        if block.type == "tool_use" and block.name == "submit_decision":
            tool_input = block.input
            print(f"Claude called submit_decision with:")
            print(f"  Inputs: {len(tool_input.get('inputs_considered', []))} items")
            print(f"  Steps: {len(tool_input.get('reasoning_steps', []))} steps")
            print(f"  Decision: {tool_input.get('decision', {}).get('action')}")

            # Submit to trace
            for inp in tool_input.get("inputs_considered", []):
                trace.add_input(inp["key"], inp["value"], inp.get("source"))

            for step in tool_input.get("reasoning_steps", []):
                trace.add_step(
                    temp_id=step["id"],
                    title=step["title"],
                    category=step.get("category", "other"),
                    text=step["reasoning"],
                    confidence=step.get("confidence"),
                )

            decision = tool_input.get("decision", {})
            trace.seal(
                decision_id="d_LOAN-2024-002",
                action=decision.get("action", "unknown"),
                confidence=decision.get("confidence"),
                rationale_summary=decision.get("rationale"),
            )

            trace.transform()
            print(f"Trace completed: {trace.trace_id}")


def example_3_mcp_tools():
    """
    Method 3: MCP-style tools (for Claude with native MCP support)

    Instead of one big submit_decision tool, provide granular tools:
    - agentree_start_trace
    - agentree_add_input
    - agentree_add_reasoning_step
    - agentree_seal_decision

    Claude can call these incrementally as it reasons.
    """
    print("\n=== Example 3: MCP-Style Tools ===\n")

    # Get MCP tool definitions
    mcp_tools = get_mcp_tools()

    print("Available MCP tools for Claude:")
    for tool in mcp_tools:
        print(f"  - {tool['name']}: {tool['description'][:60]}...")

    # These tools would be provided to Claude in an MCP-enabled environment
    # Claude would call them sequentially as it reasons:
    #
    # 1. agentree_start_trace(entity_type="order", entity_id="ORD-123")
    # 2. agentree_add_input(key="order_total", value=150.00)
    # 3. agentree_add_reasoning_step(id="s1", title="Check fraud signals", ...)
    # 4. agentree_add_reasoning_step(id="s2", title="Verify inventory", ...)
    # 5. agentree_seal_decision(action="approve", rationale="...")

    print("\nMCP integration requires an MCP-enabled environment.")
    print("See /aiagentree/docs/protocols for full MCP setup.")


def example_4_streaming():
    """
    Method 4: Streaming with post-hoc extraction

    For streaming responses, collect the full response then extract.
    """
    print("\n=== Example 4: Streaming ===\n")

    # Start trace
    trace = agentree.start_trace(
        agent_id="claude-streaming",
        workflow_id="document_review",
        entity_type="contract",
        entity_id="CONTRACT-2024-001",
    )

    # Stream response
    full_response = ""
    with anthropic_client.messages.stream(
        model="claude-3-haiku-20240307",
        max_tokens=1000,
        system=DECISION_SYSTEM_PROMPT,
        messages=[
            {
                "role": "user",
                "content": format_decision_prompt(
                    "Review this contract clause: 'Termination for convenience with 30 days notice.'",
                    context={"clause_type": "termination", "notice_period": 30},
                ),
            }
        ],
    ) as stream:
        for text in stream.text_stream:
            print(text, end="", flush=True)
            full_response += text

    print("\n")

    # Extract after streaming completes
    from aiagentree import ReasoningExtractor

    extractor = ReasoningExtractor()
    extracted = extractor.extract(full_response)

    print(f"Extracted {len(extracted.get('steps', []))} steps from streamed response")

    # Submit to trace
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
            decision_id="d_CONTRACT-2024-001",
            action=decision.get("action", "reviewed"),
            rationale_summary=decision.get("rationale"),
        )

    trace.transform()
    print(f"Trace completed: {trace.trace_id}")


if __name__ == "__main__":
    print("AIAgentree + Anthropic Claude Integration Examples")
    print("=" * 50)

    if not ANTHROPIC_API_KEY:
        print("Set ANTHROPIC_API_KEY environment variable to run examples")
    else:
        example_1_traced_agent()
        # example_2_tool_use()
        # example_3_mcp_tools()
        # example_4_streaming()
