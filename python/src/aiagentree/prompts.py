"""
AIAgentree SDK - Prompt Templates for Structured Reasoning Output.

These prompts instruct any LLM to output its reasoning in a format
that can be automatically parsed into AIAgentree trace events.

Usage:
    from aiagentree.prompts import DECISION_SYSTEM_PROMPT, format_decision_prompt

    response = llm.chat(
        system=DECISION_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": "Review claim CLM-4821"}]
    )
"""

# JSON Schema for structured decision output
DECISION_OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "inputs_considered": {
            "type": "array",
            "description": "Data points the agent considered before reasoning",
            "items": {
                "type": "object",
                "properties": {
                    "key": {"type": "string", "description": "Name of the input (e.g., 'claim_amount')"},
                    "value": {"description": "The value (string, number, object, etc.)"},
                    "source": {"type": "string", "description": "Where this data came from (e.g., 'database', 'user_input')"},
                },
                "required": ["key", "value"],
            },
        },
        "reasoning_steps": {
            "type": "array",
            "description": "Individual reasoning steps, each a discrete thought or analysis",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string", "description": "Unique step ID (e.g., 's1', 's2')"},
                    "title": {"type": "string", "description": "Short summary of this reasoning step (10 words max)"},
                    "category": {
                        "type": "string",
                        "description": "Type of reasoning",
                        "enum": [
                            "risk_assessment", "cost_benefit", "compliance_check",
                            "customer_context", "historical_pattern", "financial_threshold",
                            "data_validation", "regulatory_requirement", "policy_evaluation",
                            "priority_assessment", "sentiment_analysis", "business_rule",
                            "technical_feasibility", "ethical_consideration", "security_review",
                            "other",
                        ],
                    },
                    "reasoning": {"type": "string", "description": "Full explanation of this reasoning step"},
                    "confidence": {"type": "number", "minimum": 0, "maximum": 1, "description": "Confidence in this step (0.0-1.0)"},
                    "supports": {"type": "array", "items": {"type": "string"}, "description": "IDs of steps this supports (pro)"},
                    "opposes": {"type": "array", "items": {"type": "string"}, "description": "IDs of steps this opposes (con)"},
                },
                "required": ["id", "title", "category", "reasoning"],
            },
        },
        "decision": {
            "type": "object",
            "description": "The final decision",
            "properties": {
                "action": {"type": "string", "description": "The action taken (e.g., 'approve', 'reject', 'escalate')"},
                "confidence": {"type": "number", "minimum": 0, "maximum": 1, "description": "Overall confidence (0.0-1.0)"},
                "rationale": {"type": "string", "description": "Summary of why this decision was made"},
                "alternatives_considered": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Other options that were considered",
                },
            },
            "required": ["action", "rationale"],
        },
    },
    "required": ["reasoning_steps", "decision"],
}

# System prompt that instructs any LLM to output structured reasoning
DECISION_SYSTEM_PROMPT = """You are an AI agent that makes decisions with full transparency.

When analyzing a request and making a decision, you MUST structure your response as JSON with the following format:

{
  "inputs_considered": [
    {"key": "input_name", "value": "the value", "source": "where it came from"}
  ],
  "reasoning_steps": [
    {
      "id": "s1",
      "title": "Short title of this reasoning step",
      "category": "one of: risk_assessment, cost_benefit, compliance_check, customer_context, historical_pattern, financial_threshold, data_validation, regulatory_requirement, policy_evaluation, priority_assessment, technical_feasibility, ethical_consideration, security_review, other",
      "reasoning": "Full explanation of this step",
      "confidence": 0.85,
      "supports": [],
      "opposes": []
    }
  ],
  "decision": {
    "action": "approve/reject/escalate/etc",
    "confidence": 0.90,
    "rationale": "Summary of why this decision was made",
    "alternatives_considered": ["other", "options"]
  }
}

Guidelines:
1. Break your reasoning into discrete, atomic steps - each step should be one logical consideration
2. Use "supports" to link steps that reinforce each other (e.g., step s2 supports s1)
3. Use "opposes" to link steps that contradict each other (e.g., step s3 opposes s1)
4. Assign confidence scores based on how certain you are about each step
5. Always consider at least 2-3 alternatives before deciding
6. Be thorough - list all inputs you considered, even if they seem obvious

Respond ONLY with valid JSON. No markdown, no explanation outside the JSON."""


# Simplified prompt for LLMs that struggle with full schema
DECISION_SYSTEM_PROMPT_SIMPLE = """You are an AI agent that makes decisions with full transparency.

Structure your response as JSON:

{
  "inputs": [{"key": "name", "value": "value"}],
  "steps": [
    {"id": "s1", "title": "Step title", "reasoning": "Explanation", "confidence": 0.9}
  ],
  "decision": {"action": "approve", "confidence": 0.9, "rationale": "Why"}
}

Be thorough. List all inputs. Break reasoning into discrete steps. Respond ONLY with JSON."""


# Prompt suffix to append to any user message for structured output
STRUCTURED_OUTPUT_SUFFIX = """

Please analyze this request and provide your decision in the structured JSON format specified in your system prompt. Include:
1. All inputs/data you are considering
2. Your reasoning broken into discrete steps with categories and confidence scores
3. Your final decision with rationale and alternatives considered"""


# Argument system prompt for building pro/con argument trees
ARGUMENT_SYSTEM_PROMPT = """You are an AI that extracts structured arguments from text.

Analyze the text and output JSON:

{
  "arguments": [
    {
      "id": "a1",
      "title": "Short argument title",
      "text": "Full argument text",
      "is_pro": true,
      "category": "free text category",
      "parent_id": null,
      "confidence": 0.85
    }
  ],
  "relations": [
    {"parent_id": "a1", "child_id": "a2", "is_pro": true}
  ]
}

Guidelines:
1. Each argument should be a discrete claim or point
2. Set is_pro to true for supporting arguments, false for opposing
3. Use parent_id to create hierarchy (null for root arguments)
4. Provide confidence scores (0.0-1.0) for each argument

Respond ONLY with valid JSON."""


# JSON Schema for argument extraction output
ARGUMENT_OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "arguments": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "title": {"type": "string"},
                    "text": {"type": "string"},
                    "is_pro": {"type": "boolean"},
                    "category": {"type": "string"},
                    "parent_id": {"type": ["string", "null"]},
                    "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                },
                "required": ["id", "title", "text", "is_pro"],
            },
        },
        "relations": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "parent_id": {"type": "string"},
                    "child_id": {"type": "string"},
                    "is_pro": {"type": "boolean"},
                },
                "required": ["parent_id", "child_id", "is_pro"],
            },
        },
    },
    "required": ["arguments"],
}


def format_argument_prompt(text: str) -> str:
    """
    Format text for argument extraction.

    Args:
        text: The text to extract arguments from

    Returns:
        Formatted prompt string
    """
    return f"Extract structured arguments from the following text:\n\n{text}"


def format_decision_prompt(task: str, context: dict = None) -> str:
    """
    Format a task into a prompt that will produce structured output.

    Args:
        task: The decision task (e.g., "Review insurance claim CLM-4821")
        context: Optional dict of context to include (e.g., {"claim_amount": 15000})

    Returns:
        Formatted prompt string
    """
    prompt = task

    if context:
        context_str = "\n\nContext:\n"
        for key, value in context.items():
            context_str += f"- {key}: {value}\n"
        prompt += context_str

    prompt += STRUCTURED_OUTPUT_SUFFIX
    return prompt


def get_openai_function_schema():
    """
    Returns the decision output schema formatted for OpenAI function calling.

    Usage with OpenAI:
        response = openai.chat.completions.create(
            model="gpt-4",
            messages=[...],
            functions=[get_openai_function_schema()],
            function_call={"name": "submit_decision"}
        )
    """
    return {
        "name": "submit_decision",
        "description": "Submit a structured decision with reasoning steps",
        "parameters": DECISION_OUTPUT_SCHEMA,
    }


def get_anthropic_tool_schema():
    """
    Returns the decision output schema formatted for Anthropic tool use.

    Usage with Claude:
        response = anthropic.messages.create(
            model="claude-3-opus-20240229",
            messages=[...],
            tools=[get_anthropic_tool_schema()]
        )
    """
    return {
        "name": "submit_decision",
        "description": "Submit a structured decision with full reasoning trace",
        "input_schema": DECISION_OUTPUT_SCHEMA,
    }


# MCP Tool definitions for agents that support Model Context Protocol
MCP_TOOLS = [
    {
        "name": "agentree_start_trace",
        "description": "Start a new decision trace. Call this before making any decision.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "entity_type": {"type": "string", "description": "Type of entity being decided on (e.g., 'claim', 'order', 'ticket')"},
                "entity_id": {"type": "string", "description": "ID of the entity (e.g., 'CLM-4821')"},
                "title": {"type": "string", "description": "Title for this decision trace"},
            },
            "required": ["entity_type", "entity_id"],
        },
    },
    {
        "name": "agentree_add_input",
        "description": "Record an input/data point that you are considering for the decision.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "key": {"type": "string", "description": "Name of the input"},
                "value": {"description": "The value"},
                "source": {"type": "string", "description": "Where this data came from"},
            },
            "required": ["key", "value"],
        },
    },
    {
        "name": "agentree_add_reasoning_step",
        "description": "Record a reasoning step in your deliberation. Each step should be one logical consideration.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "id": {"type": "string", "description": "Unique step ID (e.g., 's1')"},
                "title": {"type": "string", "description": "Short title (10 words max)"},
                "category": {
                    "type": "string",
                    "enum": ["risk_assessment", "cost_benefit", "compliance_check", "customer_context",
                             "financial_threshold", "policy_evaluation", "technical_feasibility",
                             "ethical_consideration", "security_review", "other"],
                },
                "reasoning": {"type": "string", "description": "Full explanation"},
                "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                "supports": {"type": "array", "items": {"type": "string"}, "description": "IDs of steps this supports"},
                "opposes": {"type": "array", "items": {"type": "string"}, "description": "IDs of steps this opposes"},
            },
            "required": ["id", "title", "reasoning"],
        },
    },
    {
        "name": "agentree_seal_decision",
        "description": "Finalize and seal the decision. Call this after all reasoning is complete.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "description": "The action taken (approve, reject, escalate, etc.)"},
                "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                "rationale": {"type": "string", "description": "Summary of why this decision was made"},
                "alternatives_considered": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["action", "rationale"],
        },
    },
]


def get_mcp_tools():
    """
    Returns MCP tool definitions for AIAgentree integration.

    These tools can be provided to any MCP-compatible agent (Claude, etc.)
    to enable automatic decision tracing.
    """
    return MCP_TOOLS
