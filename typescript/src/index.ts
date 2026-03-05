/**
 * AIAgentree TypeScript SDK — AI Agent Decision Tracing.
 */

// Core
export { AgentreeClient } from "./client.js";
export { Trace } from "./trace.js";
export { AgentreeError, ValidationError, RateLimitError } from "./errors.js";
export { HttpTransport, FileTransport, ConsoleTransport, BufferedTransport } from "./transport.js";
export { RECOMMENDED_CATEGORIES, EVENT_TYPES, SIGNIFICANCE_LEVELS } from "./constants.js";

// Auto-tracing
export { TracedAgent, TracedLLM, instrumentLlm } from "./auto.js";
export { ReasoningExtractor, ExtractionError } from "./extractor.js";
export { LocalTracer } from "./local-tracer.js";
export { RedactionConfig } from "./redaction.js";

// Prompts & Schemas
export {
  DECISION_SYSTEM_PROMPT,
  DECISION_SYSTEM_PROMPT_SIMPLE,
  DECISION_OUTPUT_SCHEMA,
  STRUCTURED_OUTPUT_SUFFIX,
  ARGUMENT_SYSTEM_PROMPT,
  ARGUMENT_OUTPUT_SCHEMA,
  formatDecisionPrompt,
  formatArgumentPrompt,
  getOpenAiFunctionSchema,
  getAnthropicToolSchema,
  getMcpTools,
  MCP_TOOLS,
} from "./prompts.js";

// Types
export type {
  AgentreeClientOptions,
  StartTraceOptions,
  ListTracesOptions,
  AddStepOptions,
  SealOptions,
  DiscussionDataOptions,
  TraceData,
  TraceEvent,
  ListResult,
  EvidenceRef,
  ModelInfo,
  Transport,
  TracedAgentOptions,
  ExtractedReasoning,
  LocalTracerOptions,
  PromptOverrides,
} from "./types.js";
export type { RedactionOptions } from "./redaction.js";
