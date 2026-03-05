"""
AIAgentree SDK - LangChain Integration Example

This example shows how to integrate AIAgentree with LangChain agents
and chains. Works with any LangChain-supported LLM.

Prerequisites:
    pip install langchain langchain-openai langchain-anthropic
    pip install -e sdk/python
"""

import os
from langchain_openai import ChatOpenAI
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.prompts import ChatPromptTemplate
from langchain.agents import create_react_agent, AgentExecutor
from langchain_core.tools import tool

from aiagentree import (
    AgentreeClient,
    TracedAgent,
    ReasoningExtractor,
    DECISION_SYSTEM_PROMPT,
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


def example_simple_chain():
    """
    Example 1: Simple LangChain LLM with TracedAgent

    TracedAgent works directly with LangChain chat models.
    """
    print("\n=== Example 1: Simple LangChain LLM ===\n")

    # Any LangChain chat model
    llm = ChatOpenAI(model="gpt-4", temperature=0)
    # Or: llm = ChatAnthropic(model="claude-3-opus-20240229")

    with TracedAgent(
        client=agentree,
        workflow_id="content_moderation",
        entity_type="post",
        entity_id="POST-12345",
        title="Content Moderation Decision",
    ) as agent:
        response = agent.chat(
            llm=llm,
            message="Review this post for policy violations: 'Get rich quick! Send me $100 and I'll send you $1000 back!'",
            context={
                "post_type": "comment",
                "user_account_age_days": 2,
                "previous_violations": 0,
            },
        )

        print(f"Trace ID: {agent.trace_id}")
        print(f"Decision: {agent.extracted_reasoning.get('decision', {}).get('action')}")


def example_langchain_callback():
    """
    Example 2: LangChain Callback Handler

    Custom callback that traces all LLM interactions.
    """
    print("\n=== Example 2: LangChain Callback ===\n")

    from langchain_core.callbacks import BaseCallbackHandler
    from typing import Any, Dict, List

    class AgentreeCallbackHandler(BaseCallbackHandler):
        """Callback handler that sends LLM interactions to AIAgentree."""

        def __init__(self, client, workflow_id: str, entity_id: str):
            self.client = client
            self.workflow_id = workflow_id
            self.entity_id = entity_id
            self.trace = None
            self.extractor = ReasoningExtractor()

        def on_chain_start(self, serialized: Dict, inputs: Dict, **kwargs):
            """Start a new trace when chain begins."""
            self.trace = self.client.start_trace(
                agent_id="langchain-agent",
                workflow_id=self.workflow_id,
                entity_type="chain",
                entity_id=self.entity_id,
            )

        def on_llm_end(self, response, **kwargs):
            """Extract reasoning when LLM responds."""
            if not self.trace:
                return

            # Get response text
            text = response.generations[0][0].text if response.generations else ""

            # Extract and submit
            extracted = self.extractor.extract(text)

            for step in extracted.get("steps", []):
                self.trace.add_step(
                    temp_id=step["temp_id"],
                    title=step["title"],
                    category=step["category"],
                    text=step.get("text"),
                )

        def on_chain_end(self, outputs: Dict, **kwargs):
            """Seal trace when chain completes."""
            if self.trace:
                # Try to extract decision from final output
                output_text = str(outputs.get("output", ""))
                extracted = self.extractor.extract(output_text)
                decision = extracted.get("decision", {})

                self.trace.seal(
                    decision_id=f"d_{self.entity_id}",
                    action=decision.get("action", "completed"),
                    rationale_summary=decision.get("rationale", output_text[:200]),
                )
                self.trace.transform()

    # Usage
    llm = ChatOpenAI(model="gpt-4", temperature=0)
    callback = AgentreeCallbackHandler(
        client=agentree,
        workflow_id="analysis",
        entity_id="ANALYSIS-001",
    )

    # Run with callback
    response = llm.invoke(
        [
            SystemMessage(content=DECISION_SYSTEM_PROMPT),
            HumanMessage(content=format_decision_prompt("Analyze this data trend: Sales up 15% but returns also up 20%")),
        ],
        config={"callbacks": [callback]},
    )

    print(f"Response: {response.content[:300]}...")


def example_react_agent():
    """
    Example 3: ReAct Agent with Tool Calls

    Trace a ReAct agent's reasoning, including tool usage.
    """
    print("\n=== Example 3: ReAct Agent ===\n")

    # Define some tools
    @tool
    def get_customer_info(customer_id: str) -> str:
        """Get customer information by ID."""
        return f"Customer {customer_id}: Premium tier, 5 years tenure, $50k lifetime value"

    @tool
    def check_inventory(product_id: str) -> str:
        """Check inventory for a product."""
        return f"Product {product_id}: 150 units in stock, 20 reserved"

    @tool
    def calculate_discount(amount: float, tier: str) -> str:
        """Calculate discount based on customer tier."""
        discounts = {"premium": 0.15, "standard": 0.05, "basic": 0}
        discount = discounts.get(tier, 0)
        return f"Discount for {tier}: {discount * 100}% = ${amount * discount}"

    tools = [get_customer_info, check_inventory, calculate_discount]

    # Create the agent
    llm = ChatOpenAI(model="gpt-4", temperature=0)

    # ReAct prompt template
    prompt = ChatPromptTemplate.from_messages([
        ("system", """You are a helpful assistant that makes decisions about orders.
Use the tools available to gather information before deciding.

{tools}

When you have enough information, provide your final decision in this JSON format:
{{
  "reasoning_steps": [
    {{"id": "s1", "title": "step title", "category": "category", "reasoning": "explanation"}}
  ],
  "decision": {{
    "action": "approve/reject/escalate",
    "rationale": "why"
  }}
}}

{agent_scratchpad}"""),
        ("human", "{input}"),
    ])

    # Note: Full ReAct agent setup requires additional LangChain config
    # This is a simplified example showing the concept

    # Manual trace for agent execution
    trace = agentree.start_trace(
        agent_id="langchain-react",
        workflow_id="order_processing",
        entity_type="order",
        entity_id="ORD-9876",
    )

    # Simulate agent tool calls (in practice, AgentExecutor would do this)
    trace.add_input("customer_id", "CUST-123", source="request")
    trace.add_input("order_total", 500.00, source="request")

    # Agent would call tools and reason...
    trace.add_step(
        temp_id="s1",
        title="Retrieved customer info",
        category="customer_context",
        text="Premium tier customer with 5 years tenure",
        confidence=1.0,
    )

    trace.add_step(
        temp_id="s2",
        title="Checked inventory",
        category="data_validation",
        text="Sufficient inventory available",
        confidence=1.0,
    )

    trace.add_step(
        temp_id="s3",
        title="Calculated discount",
        category="financial_threshold",
        text="15% premium discount applies",
        confidence=0.95,
    )

    trace.add_relation("s1", "s3", is_pro=True)  # Customer tier supports discount
    trace.add_relation("s2", "s3", is_pro=True)  # Inventory supports order

    trace.seal(
        decision_id="d_ORD-9876",
        action="approve",
        confidence=0.95,
        rationale_summary="Order approved: Premium customer, inventory available, discount applied.",
        alternatives_considered=["reject", "partial_fulfill"],
    )

    trace.transform()
    print(f"Trace ID: {trace.trace_id}")


def example_chain_with_extraction():
    """
    Example 4: Chain with automatic extraction

    Run any LangChain chain and extract reasoning post-hoc.
    """
    print("\n=== Example 4: Chain with Post-hoc Extraction ===\n")

    llm = ChatOpenAI(model="gpt-4", temperature=0)

    # Create a simple chain
    prompt = ChatPromptTemplate.from_messages([
        ("system", DECISION_SYSTEM_PROMPT),
        ("human", "{input}"),
    ])

    chain = prompt | llm

    # Run the chain
    response = chain.invoke({
        "input": format_decision_prompt(
            "Evaluate this job candidate: 5 years experience, strong portfolio, asked for 20% above budget",
            context={
                "experience_years": 5,
                "portfolio_strength": "strong",
                "salary_ask": "20% above budget",
            },
        ),
    })

    # Extract reasoning from response
    extractor = ReasoningExtractor()
    extracted = extractor.extract(response.content)

    print(f"Extracted {len(extracted.get('steps', []))} steps:")
    for step in extracted.get("steps", []):
        print(f"  - {step['title']} ({step['category']})")

    # Create trace from extracted data
    trace = agentree.start_trace(
        agent_id="langchain-hiring",
        workflow_id="candidate_evaluation",
        entity_type="candidate",
        entity_id="CAND-001",
    )

    for step in extracted.get("steps", []):
        trace.add_step(
            temp_id=step["temp_id"],
            title=step["title"],
            category=step["category"],
            text=step.get("text"),
            confidence=step.get("confidence"),
        )

    decision = extracted.get("decision", {})
    trace.seal(
        decision_id="d_CAND-001",
        action=decision.get("action", "evaluated"),
        rationale_summary=decision.get("rationale"),
    )

    trace.transform()
    print(f"\nTrace ID: {trace.trace_id}")


if __name__ == "__main__":
    print("AIAgentree + LangChain Integration Examples")
    print("=" * 50)

    if not os.environ.get("OPENAI_API_KEY"):
        print("Set OPENAI_API_KEY environment variable to run examples")
    else:
        example_simple_chain()
        # example_langchain_callback()
        # example_react_agent()
        # example_chain_with_extraction()
