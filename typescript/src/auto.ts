/**
 * AIAgentree TypeScript SDK — Automatic Tracing for Any LLM.
 *
 * Port of Python SDK auto.py — zero-configuration decision tracing
 * that works with any LLM provider.
 */

import { writeFile, appendFile } from "node:fs/promises";
import type { Transport, ExtractedReasoning, TracedAgentOptions, PromptOverrides } from "./types.js";
import type { AgentreeClient } from "./client.js";
import type { Trace } from "./trace.js";
import { DECISION_SYSTEM_PROMPT, formatDecisionPrompt, ARGUMENT_SYSTEM_PROMPT, formatArgumentPrompt } from "./prompts.js";
import { ReasoningExtractor } from "./extractor.js";
import { RedactionConfig } from "./redaction.js";

// ── TracedAgent ────────────────────────────────────────────────────

/**
 * Lifecycle-based automatic decision tracing.
 *
 * Usage:
 *   const agent = new TracedAgent(client, { workflowId: "review", entityId: "CLM-123" });
 *   await agent.start();
 *   const response = await agent.chat(llm, "Review this claim");
 *   await agent.end();
 */
export class TracedAgent {
  private client: AgentreeClient;
  private workflowId: string;
  private entityType: string;
  private entityId: string;
  private agentId: string;
  private title?: string;
  private autoSeal: boolean;
  private autoTransform: boolean;
  private useArgumentPrompt: boolean;
  private _redaction: RedactionConfig;

  private trace: Trace | null = null;
  private extractor = new ReasoningExtractor();
  private _lastResponse: string | null = null;
  private _extracted: ExtractedReasoning | null = null;
  private _promptOverrides: PromptOverrides | null = null;
  private _promptVersion: string | null = null;

  constructor(client: AgentreeClient, options: TracedAgentOptions & { redaction?: RedactionConfig }) {
    this.client = client;
    this.workflowId = options.workflowId;
    this.entityType = options.entityType ?? "decision";
    this.entityId = options.entityId ?? `auto_${options.workflowId}`;
    this.agentId = options.agentId ?? options.workflowId;
    this.title = options.title;
    this.autoSeal = options.autoSeal ?? true;
    this.autoTransform = options.autoTransform ?? true;
    this.useArgumentPrompt = options.useArgumentPrompt ?? false;
    this._redaction = options.redaction ?? new RedactionConfig();
  }

  get traceId(): string | null {
    return this.trace?.traceId ?? null;
  }

  get extractedReasoning(): ExtractedReasoning | null {
    return this._extracted;
  }

  /** Start the trace. Call before chat(). */
  async start(): Promise<this> {
    const discussionData = this.title ? { title: this.title } : undefined;
    this.trace = await this.client.startTrace({
      agentId: this.agentId,
      workflowId: this.workflowId,
      entityType: this.entityType,
      entityId: this.entityId,
      discussionData,
    });

    // Use backend-served prompt overrides if available (falls back to SDK defaults)
    const traceData = this.trace.data;
    if (traceData.prompt_overrides) {
      this._promptOverrides = traceData.prompt_overrides;
      this._promptVersion = traceData.prompt_version ?? null;
    }

    return this;
  }

  /** Seal and optionally transform the trace. Call after chat(). */
  async end(): Promise<void> {
    if (!this.trace || !this._extracted || !this.autoSeal) return;

    const decision = this._extracted.decision;
    if (decision) {
      await this.trace.seal({
        decisionId: `d_${this.entityId}`,
        action: decision.action ?? "completed",
        confidence: decision.confidence,
        rationaleSummary: decision.rationale,
        alternativesConsidered: decision.alternatives_considered ?? [],
      });

      if (this.autoTransform) {
        try { await this.trace.transform(); } catch { /* transform failure shouldn't break flow */ }
      }
    }
  }

  /**
   * Send a message to the LLM and automatically trace the reasoning.
   */
  async chat(
    llm: unknown,
    message: string,
    options?: { context?: Record<string, unknown>; useStructuredPrompt?: boolean; [key: string]: unknown },
  ): Promise<string> {
    const useStructured = options?.useStructuredPrompt ?? true;
    let messages: Array<{ role: string; content: string }>;

    if (this.useArgumentPrompt) {
      const systemPrompt = this._promptOverrides?.argument ?? ARGUMENT_SYSTEM_PROMPT;
      messages = [
        { role: "system", content: systemPrompt },
        { role: "user", content: formatArgumentPrompt(message) },
      ];
    } else if (useStructured) {
      const systemPrompt = this._promptOverrides?.decision ?? DECISION_SYSTEM_PROMPT;
      messages = [
        { role: "system", content: systemPrompt },
        { role: "user", content: formatDecisionPrompt(message, options?.context) },
      ];
    } else {
      messages = [{ role: "user", content: message }];
    }

    // Apply PII redaction before sending to LLM
    if (this._redaction.enabled) {
      messages = messages.map(m => ({
        ...m,
        content: this._redaction.redactString(String(m.content ?? "")),
      }));
      if (options?.context) {
        options.context = this._redaction.redactValue(options.context) as Record<string, unknown>;
      }
    }

    // Call the LLM
    const { useStructuredPrompt: _, context: __, ...llmKwargs } = options ?? {};
    const responseText = await callLlm(llm, messages, llmKwargs);
    this._lastResponse = responseText;

    // Extract reasoning and submit to trace
    this._extracted = this.extractor.extract(responseText);
    await this.submitToTrace(this._extracted);

    return responseText;
  }

  private async submitToTrace(extracted: ExtractedReasoning): Promise<void> {
    if (!this.trace) return;

    for (const inp of extracted.inputs) {
      await this.trace.addInput(inp.key, inp.value, { source: inp.source });
    }
    for (const step of extracted.steps) {
      await this.trace.addStep({
        tempId: step.temp_id,
        title: step.title,
        category: step.category,
        text: step.text,
        confidence: step.confidence,
        generatedBy: "llm",
      });
    }
    for (const rel of extracted.relations) {
      await this.trace.addRelation(rel.parent_temp_id, rel.child_temp_id, { isPro: rel.is_pro });
    }
  }

  // ── Export methods ──────────────────────────────────────────────

  /** Pretty-print the last raw LLM response to stdout. */
  printRaw(): void {
    if (this._lastResponse == null) {
      console.log("[TracedAgent] No response captured yet.");
      return;
    }
    console.log("─── Raw LLM Response ───");
    console.log(this._lastResponse);
    console.log("─".repeat(24));
  }

  /** Write extracted reasoning as formatted JSON. */
  async exportJson(path: string): Promise<void> {
    await writeFile(path, JSON.stringify(this.exportData(), null, 2) + "\n", "utf-8");
  }

  /** Write human-readable plain text summary. */
  async exportText(path: string): Promise<void> {
    const data = this.exportData();
    const lines: string[] = [];
    lines.push("DECISION TRACE");
    lines.push(`Workflow: ${this.workflowId}`);
    lines.push(`Entity: ${this.entityType}/${this.entityId}`);
    lines.push("");

    if (data.inputs.length) {
      lines.push("INPUTS:");
      for (const inp of data.inputs) lines.push(`  - ${inp.key}: ${inp.value ?? ""}`);
      lines.push("");
    }

    if (data.steps.length) {
      lines.push("REASONING STEPS:");
      for (let i = 0; i < data.steps.length; i++) {
        const step = data.steps[i];
        const conf = step.confidence != null ? ` (confidence: ${step.confidence})` : "";
        lines.push(`  ${i + 1}. [${step.category}] ${step.title}${conf}`);
        if (step.text) lines.push(`     ${step.text}`);
      }
      lines.push("");
    }

    if (data.relations.length) {
      lines.push("RELATIONS:");
      for (const rel of data.relations) {
        const kind = rel.is_pro ? "supports" : "opposes";
        lines.push(`  ${rel.child_temp_id} ${kind} ${rel.parent_temp_id}`);
      }
      lines.push("");
    }

    if (data.decision) {
      lines.push("DECISION:");
      lines.push(`  Action: ${data.decision.action ?? "N/A"}`);
      if (data.decision.confidence != null) lines.push(`  Confidence: ${data.decision.confidence}`);
      if (data.decision.rationale) lines.push(`  Rationale: ${data.decision.rationale}`);
      if (data.decision.alternatives_considered?.length) {
        lines.push(`  Alternatives: ${data.decision.alternatives_considered.join(", ")}`);
      }
    }

    await writeFile(path, lines.join("\n") + "\n", "utf-8");
  }

  /** Write Markdown-formatted trace with headers. */
  async exportMarkdown(path: string): Promise<void> {
    const data = this.exportData();
    const lines: string[] = [];
    lines.push(`# Decision Trace: ${this.workflowId}`);
    lines.push(`**Entity:** ${this.entityType}/${this.entityId}`);
    lines.push("");

    if (data.inputs.length) {
      lines.push("## Inputs");
      for (const inp of data.inputs) lines.push(`- **${inp.key}**: ${inp.value ?? ""}`);
      lines.push("");
    }

    if (data.steps.length) {
      lines.push("## Reasoning Steps");
      for (let i = 0; i < data.steps.length; i++) {
        const step = data.steps[i];
        const conf = step.confidence != null ? ` _${(step.confidence * 100).toFixed(0)}%_` : "";
        lines.push(`### ${i + 1}. ${step.title}${conf}`);
        lines.push(`*Category: ${step.category}*`);
        if (step.text) lines.push(`\n${step.text}`);
        lines.push("");
      }
    }

    if (data.relations.length) {
      lines.push("## Relations");
      for (const rel of data.relations) {
        const emoji = rel.is_pro ? "+" : "-";
        lines.push(`- ${rel.child_temp_id} (${emoji}) ${rel.parent_temp_id}`);
      }
      lines.push("");
    }

    if (data.decision) {
      lines.push("## Decision");
      lines.push(`**Action:** ${data.decision.action ?? "N/A"}`);
      if (data.decision.confidence != null) {
        lines.push(`**Confidence:** ${(data.decision.confidence * 100).toFixed(0)}%`);
      }
      if (data.decision.rationale) lines.push(`\n${data.decision.rationale}`);
      if (data.decision.alternatives_considered?.length) {
        lines.push(`\n*Alternatives:* ${data.decision.alternatives_considered.join(", ")}`);
      }
    }

    await writeFile(path, lines.join("\n") + "\n", "utf-8");
  }

  /** Write simplified Mermaid graph (nodes = steps, edges = relations). */
  async exportMermaid(path: string): Promise<void> {
    const data = this.exportData();
    const lines: string[] = ["graph TD"];

    for (const step of data.steps) {
      const safeTitle = step.title.replace(/"/g, "'");
      lines.push(`  ${step.temp_id}["${safeTitle}"]`);
    }

    for (const rel of data.relations) {
      const label = rel.is_pro ? "supports" : "opposes";
      lines.push(`  ${rel.child_temp_id} -->|${label}| ${rel.parent_temp_id}`);
    }

    if (data.decision && data.steps.length) {
      const action = (data.decision.action ?? "decide").replace(/"/g, "'");
      lines.push(`  decision["${action}"]`);
      const last = data.steps[data.steps.length - 1].temp_id;
      lines.push(`  ${last} --> decision`);
    }

    await writeFile(path, lines.join("\n") + "\n", "utf-8");
  }

  /** Append extracted data as a single JSONL line. */
  async exportJsonl(path: string): Promise<void> {
    const data = {
      ...this.exportData(),
      workflow_id: this.workflowId,
      entity_type: this.entityType,
      entity_id: this.entityId,
    };
    await appendFile(path, JSON.stringify(data) + "\n", "utf-8");
  }

  /** Return summary statistics for the last traced interaction. */
  stats(): {
    word_count: number;
    step_count: number;
    relation_count: number;
    input_count: number;
    categories: string[];
    has_decision: boolean;
  } {
    const data = this.exportData();
    const raw = this._lastResponse ?? "";
    const categories = [...new Set(data.steps.map(s => s.category).filter(Boolean))].sort();
    return {
      word_count: raw.split(/\s+/).filter(Boolean).length,
      step_count: data.steps.length,
      relation_count: data.relations.length,
      input_count: data.inputs.length,
      categories,
      has_decision: data.decision != null,
    };
  }

  private exportData(): ExtractedReasoning {
    return this._extracted ?? { inputs: [], steps: [], relations: [], decision: null };
  }
}

// ── TracedLLM ──────────────────────────────────────────────────────

/**
 * Wrapper that adds automatic tracing to any LLM client.
 * Uses ES Proxy to intercept method calls.
 *
 * Usage:
 *   const traced = new TracedLLM(openaiClient, agentreeClient, "review");
 *   const response = await traced.chat.completions.create({
 *     model: "gpt-4",
 *     messages: [...],
 *     _entity_id: "CLM-4821",
 *   });
 */
export class TracedLLM {
  private _llm: unknown;
  private _client: AgentreeClient;
  private _workflowId: string;
  private _agentId: string;
  private _entityType: string;
  private _autoTransform: boolean;
  private _extractor = new ReasoningExtractor();

  constructor(
    llm: unknown,
    client: AgentreeClient,
    workflowId: string,
    options?: { agentId?: string; entityType?: string; autoTransform?: boolean },
  ) {
    this._llm = llm;
    this._client = client;
    this._workflowId = workflowId;
    this._agentId = options?.agentId ?? workflowId;
    this._entityType = options?.entityType ?? "decision";
    this._autoTransform = options?.autoTransform ?? true;

    // Return a Proxy so property access on TracedLLM proxies to the underlying LLM
    return new Proxy(this, {
      get(target, prop, receiver) {
        // Own methods/properties first
        if (prop in target || typeof prop === "symbol") {
          return Reflect.get(target, prop, receiver);
        }
        const attr = (target._llm as Record<string, unknown>)[prop as string];
        if (typeof attr === "function") {
          return target.wrapMethod(attr.bind(target._llm));
        }
        if (attr && typeof attr === "object") {
          return createNestedProxy(attr, target);
        }
        return attr;
      },
    }) as TracedLLM;
  }

  private wrapMethod(method: (...args: unknown[]) => unknown) {
    const self = this;
    return async (...args: unknown[]) => {
      // Extract trace metadata from last arg if it's an object
      let entityId: string | undefined;
      let entityType = self._entityType;
      let title: string | undefined;

      const lastArg = args[args.length - 1];
      if (lastArg && typeof lastArg === "object" && !Array.isArray(lastArg)) {
        const opts = lastArg as Record<string, unknown>;
        entityId = opts._entity_id as string | undefined;
        entityType = (opts._entity_type as string) ?? entityType;
        title = opts._title as string | undefined;
        // Clean metadata from kwargs
        delete opts._entity_id;
        delete opts._entity_type;
        delete opts._title;
      }

      const response = await method(...args);

      const responseText = extractResponseText(response);
      if (responseText && entityId) {
        await self.createTrace(responseText, entityId, entityType, title);
      }

      return response;
    };
  }

  private async createTrace(
    responseText: string,
    entityId: string,
    entityType: string,
    title?: string,
  ): Promise<void> {
    const extracted = this._extractor.extract(responseText);
    const discussionData = title ? { title } : undefined;

    const trace = await this._client.startTrace({
      agentId: this._agentId,
      workflowId: this._workflowId,
      entityType: entityType,
      entityId: entityId,
      discussionData,
    });

    for (const inp of extracted.inputs) {
      await trace.addInput(inp.key, inp.value, { source: inp.source });
    }
    for (const step of extracted.steps) {
      await trace.addStep({
        tempId: step.temp_id,
        title: step.title,
        category: step.category,
        text: step.text,
        confidence: step.confidence,
      });
    }
    for (const rel of extracted.relations) {
      await trace.addRelation(rel.parent_temp_id, rel.child_temp_id, { isPro: rel.is_pro });
    }

    if (extracted.decision) {
      await trace.seal({
        decisionId: `d_${entityId}`,
        action: extracted.decision.action ?? "completed",
        confidence: extracted.decision.confidence,
        rationaleSummary: extracted.decision.rationale,
      });
      if (this._autoTransform) {
        try { await trace.transform(); } catch { /* ok */ }
      }
    }
  }
}

// ── instrumentLlm convenience ──────────────────────────────────────

/**
 * Wrap any LLM client with automatic decision tracing.
 */
export function instrumentLlm(
  llmClient: unknown,
  client: AgentreeClient,
  workflowId: string,
  options?: { agentId?: string; entityType?: string; autoTransform?: boolean },
): TracedLLM {
  return new TracedLLM(llmClient, client, workflowId, options);
}

// ── Helpers ────────────────────────────────────────────────────────

function createNestedProxy(obj: unknown, tracedLlm: TracedLLM): unknown {
  return new Proxy(obj as Record<string, unknown>, {
    get(target, prop) {
      const attr = target[prop as string];
      if (typeof attr === "function") {
        return (tracedLlm as unknown as { wrapMethod: (m: (...a: unknown[]) => unknown) => unknown }).wrapMethod(
          attr.bind(target),
        );
      }
      if (attr && typeof attr === "object") {
        return createNestedProxy(attr, tracedLlm);
      }
      return attr;
    },
  });
}

/** Extract text from various LLM response formats. */
function extractResponseText(response: unknown): string | null {
  if (typeof response === "string") return response;
  if (!response || typeof response !== "object") return null;

  const r = response as Record<string, unknown>;

  // OpenAI format
  if (Array.isArray(r.choices) && r.choices.length > 0) {
    const choice = r.choices[0] as Record<string, unknown>;
    const msg = choice.message as Record<string, unknown> | undefined;
    return (msg?.content as string) ?? null;
  }

  // Anthropic format
  if (Array.isArray(r.content) && r.content.length > 0) {
    const block = r.content[0] as Record<string, unknown>;
    return (block.text as string) ?? null;
  }

  // Dict with content/text
  return (r.content as string) ?? (r.text as string) ?? null;
}

/**
 * Call any LLM using the appropriate interface.
 * Supports: OpenAI, Anthropic, LangChain, Ollama, and generic callables.
 */
async function callLlm(
  llm: unknown,
  messages: Array<{ role: string; content: string }>,
  kwargs: Record<string, unknown>,
): Promise<string> {
  const o = llm as Record<string, unknown>;

  // OpenAI-style: llm.chat.completions.create()
  if (o.chat && typeof o.chat === "object") {
    const chat = o.chat as Record<string, unknown>;
    if (chat.completions && typeof chat.completions === "object") {
      const completions = chat.completions as Record<string, unknown>;
      if (typeof completions.create === "function") {
        const response = await completions.create({ messages, ...kwargs });
        const r = response as Record<string, unknown>;
        const choices = r.choices as Array<Record<string, unknown>>;
        const msg = choices[0].message as Record<string, unknown>;
        return msg.content as string;
      }
    }
  }

  // Anthropic-style: llm.messages.create()
  if (o.messages && typeof o.messages === "object") {
    const msgs = o.messages as Record<string, unknown>;
    if (typeof msgs.create === "function") {
      let system: string | undefined;
      const userMessages: Array<{ role: string; content: string }> = [];
      for (const msg of messages) {
        if (msg.role === "system") system = msg.content;
        else userMessages.push(msg);
      }
      const response = await msgs.create({ messages: userMessages, system, ...kwargs });
      const r = response as Record<string, unknown>;
      const content = r.content as Array<Record<string, unknown>>;
      return content[0].text as string;
    }
  }

  // LangChain-style: llm.invoke()
  if (typeof o.invoke === "function") {
    const response = await o.invoke(messages, kwargs);
    const r = response as Record<string, unknown>;
    return (r.content as string) ?? String(response);
  }

  // Ollama-style: llm.chat()
  if (typeof o.chat === "function") {
    const response = await (o.chat as Function)({ messages, ...kwargs });
    if (typeof response === "object" && response !== null) {
      const r = response as Record<string, unknown>;
      const msg = r.message as Record<string, unknown> | undefined;
      return (msg?.content as string) ?? "";
    }
    return String(response);
  }

  // Generic callable
  if (typeof llm === "function") {
    return String(await (llm as Function)(messages, kwargs));
  }

  throw new Error(`Unsupported LLM interface: ${typeof llm}`);
}
