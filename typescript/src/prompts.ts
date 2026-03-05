/**
 * AIAgentree TypeScript SDK — Prompt Templates for Structured Reasoning Output.
 *
 * Port of Python SDK prompts.py — instructs any LLM to output structured reasoning.
 */

/** JSON Schema for structured decision output. */
export const DECISION_OUTPUT_SCHEMA = {
  type: "object",
  properties: {
    inputs_considered: {
      type: "array",
      description: "Data points the agent considered before reasoning",
      items: {
        type: "object",
        properties: {
          key: { type: "string", description: "Name of the input (e.g., 'claim_amount')" },
          value: { description: "The value (string, number, object, etc.)" },
          source: { type: "string", description: "Where this data came from (e.g., 'database', 'user_input')" },
        },
        required: ["key", "value"],
      },
    },
    reasoning_steps: {
      type: "array",
      description: "Individual reasoning steps, each a discrete thought or analysis",
      items: {
        type: "object",
        properties: {
          id: { type: "string", description: "Unique step ID (e.g., 's1', 's2')" },
          title: { type: "string", description: "Short summary of this reasoning step (10 words max)" },
          category: {
            type: "string",
            description: "Type of reasoning",
            enum: [
              "risk_assessment", "cost_benefit", "compliance_check",
              "customer_context", "historical_pattern", "financial_threshold",
              "data_validation", "regulatory_requirement", "policy_evaluation",
              "priority_assessment", "sentiment_analysis", "business_rule",
              "technical_feasibility", "ethical_consideration", "security_review",
              "other",
            ],
          },
          reasoning: { type: "string", description: "Full explanation of this reasoning step" },
          confidence: { type: "number", minimum: 0, maximum: 1, description: "Confidence in this step (0.0-1.0)" },
          supports: { type: "array", items: { type: "string" }, description: "IDs of steps this supports (pro)" },
          opposes: { type: "array", items: { type: "string" }, description: "IDs of steps this opposes (con)" },
        },
        required: ["id", "title", "category", "reasoning"],
      },
    },
    decision: {
      type: "object",
      description: "The final decision",
      properties: {
        action: { type: "string", description: "The action taken (e.g., 'approve', 'reject', 'escalate')" },
        confidence: { type: "number", minimum: 0, maximum: 1, description: "Overall confidence (0.0-1.0)" },
        rationale: { type: "string", description: "Summary of why this decision was made" },
        alternatives_considered: {
          type: "array",
          items: { type: "string" },
          description: "Other options that were considered",
        },
      },
      required: ["action", "rationale"],
    },
  },
  required: ["reasoning_steps", "decision"],
} as const;

/** System prompt that instructs any LLM to output structured reasoning. */
export const DECISION_SYSTEM_PROMPT = `You are an AI agent that makes decisions with full transparency.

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

Respond ONLY with valid JSON. No markdown, no explanation outside the JSON.`;

/** Simplified prompt for LLMs that struggle with full schema. */
export const DECISION_SYSTEM_PROMPT_SIMPLE = `You are an AI agent that makes decisions with full transparency.

Structure your response as JSON:

{
  "inputs": [{"key": "name", "value": "value"}],
  "steps": [
    {"id": "s1", "title": "Step title", "reasoning": "Explanation", "confidence": 0.9}
  ],
  "decision": {"action": "approve", "confidence": 0.9, "rationale": "Why"}
}

Be thorough. List all inputs. Break reasoning into discrete steps. Respond ONLY with JSON.`;

/** Suffix to append to any user message for structured output. */
export const STRUCTURED_OUTPUT_SUFFIX = `

Please analyze this request and provide your decision in the structured JSON format specified in your system prompt. Include:
1. All inputs/data you are considering
2. Your reasoning broken into discrete steps with categories and confidence scores
3. Your final decision with rationale and alternatives considered`;

/** Argument system prompt for building pro/con argument trees. */
export const ARGUMENT_SYSTEM_PROMPT = `You are an AI that extracts structured arguments from text.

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

Respond ONLY with valid JSON.`;

/** JSON Schema for argument extraction output. */
export const ARGUMENT_OUTPUT_SCHEMA = {
  type: "object",
  properties: {
    arguments: {
      type: "array",
      items: {
        type: "object",
        properties: {
          id: { type: "string" },
          title: { type: "string" },
          text: { type: "string" },
          is_pro: { type: "boolean" },
          category: { type: "string" },
          parent_id: { type: ["string", "null"] },
          confidence: { type: "number", minimum: 0, maximum: 1 },
        },
        required: ["id", "title", "text", "is_pro"],
      },
    },
    relations: {
      type: "array",
      items: {
        type: "object",
        properties: {
          parent_id: { type: "string" },
          child_id: { type: "string" },
          is_pro: { type: "boolean" },
        },
        required: ["parent_id", "child_id", "is_pro"],
      },
    },
  },
  required: ["arguments"],
} as const;

/**
 * Format a task into a prompt that will produce structured output.
 */
export function formatDecisionPrompt(task: string, context?: Record<string, unknown>): string {
  let prompt = task;
  if (context) {
    prompt += "\n\nContext:\n";
    for (const [key, value] of Object.entries(context)) {
      prompt += `- ${key}: ${String(value)}\n`;
    }
  }
  prompt += STRUCTURED_OUTPUT_SUFFIX;
  return prompt;
}

/**
 * Format a task for argument extraction.
 */
export function formatArgumentPrompt(text: string): string {
  return `Extract structured arguments from the following text:\n\n${text}`;
}

/**
 * Returns the decision output schema formatted for OpenAI function calling.
 */
export function getOpenAiFunctionSchema(): Record<string, unknown> {
  return {
    name: "submit_decision",
    description: "Submit a structured decision with reasoning steps",
    parameters: DECISION_OUTPUT_SCHEMA,
  };
}

/**
 * Returns the decision output schema formatted for Anthropic tool use.
 */
export function getAnthropicToolSchema(): Record<string, unknown> {
  return {
    name: "submit_decision",
    description: "Submit a structured decision with full reasoning trace",
    input_schema: DECISION_OUTPUT_SCHEMA,
  };
}

/** MCP Tool definitions for agents that support Model Context Protocol. */
export const MCP_TOOLS = [
  {
    name: "agentree_start_trace",
    description: "Start a new decision trace. Call this before making any decision.",
    inputSchema: {
      type: "object",
      properties: {
        entity_type: { type: "string", description: "Type of entity being decided on" },
        entity_id: { type: "string", description: "ID of the entity" },
        title: { type: "string", description: "Title for this decision trace" },
      },
      required: ["entity_type", "entity_id"],
    },
  },
  {
    name: "agentree_add_input",
    description: "Record an input/data point that you are considering for the decision.",
    inputSchema: {
      type: "object",
      properties: {
        key: { type: "string", description: "Name of the input" },
        value: { description: "The value" },
        source: { type: "string", description: "Where this data came from" },
      },
      required: ["key", "value"],
    },
  },
  {
    name: "agentree_add_reasoning_step",
    description: "Record a reasoning step in your deliberation.",
    inputSchema: {
      type: "object",
      properties: {
        id: { type: "string", description: "Unique step ID (e.g., 's1')" },
        title: { type: "string", description: "Short title (10 words max)" },
        category: {
          type: "string",
          enum: [
            "risk_assessment", "cost_benefit", "compliance_check", "customer_context",
            "financial_threshold", "policy_evaluation", "technical_feasibility",
            "ethical_consideration", "security_review", "other",
          ],
        },
        reasoning: { type: "string", description: "Full explanation" },
        confidence: { type: "number", minimum: 0, maximum: 1 },
        supports: { type: "array", items: { type: "string" } },
        opposes: { type: "array", items: { type: "string" } },
      },
      required: ["id", "title", "reasoning"],
    },
  },
  {
    name: "agentree_seal_decision",
    description: "Finalize and seal the decision. Call this after all reasoning is complete.",
    inputSchema: {
      type: "object",
      properties: {
        action: { type: "string", description: "The action taken" },
        confidence: { type: "number", minimum: 0, maximum: 1 },
        rationale: { type: "string", description: "Summary of why this decision was made" },
        alternatives_considered: { type: "array", items: { type: "string" } },
      },
      required: ["action", "rationale"],
    },
  },
] as const;

/**
 * Returns MCP tool definitions for AIAgentree integration.
 */
export function getMcpTools(): typeof MCP_TOOLS {
  return MCP_TOOLS;
}
