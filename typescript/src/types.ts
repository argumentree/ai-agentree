/**
 * AIAgentree TypeScript SDK — Type definitions.
 */

export interface AgentreeClientOptions {
  apiKey: string;
  baseUrl: string;
  tenantId: string;
  timeout?: number;
  maxRetries?: number;
  transport?: Transport;
}

export interface StartTraceOptions {
  agentId: string;
  workflowId: string;
  entityType: string;
  entityId: string;
  agentVersion?: string;
  agentCategory?: string;
  correlationId?: string;
  discussionData?: {
    title?: string;
    description?: string;
    topic?: string;
    tags?: string[];
  };
}

export interface ListTracesOptions {
  status?: string;
  agentId?: string;
  page?: number;
  limit?: number;
}

export interface AddStepOptions {
  tempId: string;
  title: string;
  category: string;
  confidence?: number;
  text?: string;
  evidence?: string;
  evidenceRefs?: EvidenceRef[];
  sources?: string[];
  pros?: string[];
  cons?: string[];
  preferred?: boolean;
  whyPreferred?: string;
  hierarchyLevel?: number;
  generatedBy?: string;
  modelInfo?: ModelInfo;
}

export interface SealOptions {
  decisionId: string;
  action: string;
  confidence?: number;
  rationaleSummary?: string;
  alternativesConsidered?: string[];
  rationaleArgumentIds?: string[];
  decisionProcedure?: string;
  outcome?: string;
}

export interface DiscussionDataOptions {
  title: string;
  description?: string;
  topic?: string;
  category?: string;
  tags?: string[];
}

export interface EvidenceRef {
  source: string;
  type?: string;
  uri?: string;
  snippet?: string;
}

export interface ModelInfo {
  provider?: string;
  model?: string;
  temperature?: number;
  tokensUsed?: number;
}

export interface TraceEvent {
  type: string;
  payload: Record<string, unknown>;
  eventKey: string;
  timestamp?: string;
}

export interface PromptOverrides {
  decision?: string;
  argument?: string;
}

export interface TraceData {
  trace_id: string;
  status?: string;
  agent_id?: string;
  workflow_id?: string;
  entity_type?: string;
  entity_id?: string;
  events?: TraceEvent[];
  prompt_overrides?: PromptOverrides;
  prompt_version?: string;
  [key: string]: unknown;
}

export interface ListResult {
  data: TraceData[];
  pagination?: {
    page: number;
    limit: number;
    total: number;
  };
  [key: string]: unknown;
}

export interface Transport {
  post(path: string, data: Record<string, unknown>): Promise<Record<string, unknown>>;
  get(path: string, params?: Record<string, string | number>): Promise<Record<string, unknown>>;
}

// ── Auto-tracing types ─────────────────────────────────────────────

export interface TracedAgentOptions {
  workflowId: string;
  entityType?: string;
  entityId?: string;
  agentId?: string;
  title?: string;
  autoSeal?: boolean;
  autoTransform?: boolean;
  useArgumentPrompt?: boolean;
}

export interface ExtractedReasoning {
  inputs: Array<{ key: string; value: unknown; source?: string }>;
  steps: Array<{ temp_id: string; title: string; category: string; text?: string; confidence?: number }>;
  relations: Array<{ parent_temp_id: string; child_temp_id: string; is_pro: boolean }>;
  decision: {
    action: string;
    confidence?: number;
    rationale?: string;
    alternatives_considered?: string[];
  } | null;
}

export interface LocalTracerOptions {
  filePath?: string;
  console?: boolean;
  colored?: boolean;
}
