/**
 * AIAgentree TypeScript SDK — Trace builder.
 *
 * Builder for constructing and submitting a decision trace.
 */

import { randomUUID } from "node:crypto";
import type {
  Transport,
  TraceData,
  AddStepOptions,
  SealOptions,
  DiscussionDataOptions,
} from "./types.js";

export class Trace {
  private transport: Transport;
  private _traceId: string;
  private _traceData: TraceData;
  private steps: string[] = [];

  constructor(transport: Transport, traceResult: Record<string, unknown>) {
    this.transport = transport;
    const data = (traceResult.data ?? traceResult) as TraceData;
    this._traceId = data.trace_id;
    this._traceData = data;
  }

  get traceId(): string {
    return this._traceId;
  }

  get data(): TraceData {
    return this._traceData;
  }

  private async sendEvent(
    type: string,
    payload: Record<string, unknown>,
    eventKey?: string,
  ): Promise<Record<string, unknown>> {
    const event = {
      trace_id: this._traceId,
      type,
      payload,
      event_key: eventKey ?? `${type}_${randomUUID().replace(/-/g, "").slice(0, 12)}`,
    };
    return this.transport.post("/traces/events", event);
  }

  async addInput(
    key: string,
    value: unknown,
    options?: { source?: string; classification?: string; capturedBy?: string },
  ): Promise<Record<string, unknown>> {
    return this.sendEvent(
      "input.snapshot",
      {
        key,
        value,
        source: options?.source,
        classification: options?.classification ?? "internal",
        captured_by: options?.capturedBy,
      },
      `input_${key}`,
    );
  }

  async addStep(options: AddStepOptions): Promise<Record<string, unknown>> {
    const payload = {
      temp_id: options.tempId,
      title: options.title,
      category: options.category,
      confidence: options.confidence,
      text: options.text,
      evidence: options.evidence,
      evidence_refs: options.evidenceRefs ?? [],
      sources: options.sources,
      pros: options.pros ?? [],
      cons: options.cons ?? [],
      preferred: options.preferred,
      why_preferred: options.whyPreferred,
      hierarchy_level: options.hierarchyLevel ?? 0,
      generated_by: options.generatedBy ?? "llm",
      model_info: options.modelInfo ?? {},
    };
    this.steps.push(options.tempId);
    return this.sendEvent("deliberation.step", payload, `step_${options.tempId}`);
  }

  async addRelation(
    parentTempId: string,
    childTempId: string,
    options?: { isPro?: boolean; relationType?: string; strength?: number },
  ): Promise<Record<string, unknown>> {
    const isPro = options?.isPro ?? true;
    return this.sendEvent(
      "deliberation.relation",
      {
        parent_temp_id: parentTempId,
        child_temp_id: childTempId,
        is_pro: isPro,
        relation_type: options?.relationType ?? (isPro ? "supports" : "opposes"),
        strength: options?.strength ?? 1.0,
      },
      `rel_${parentTempId}_${childTempId}`,
    );
  }

  async addPolicy(
    policyId: string,
    outcome: string,
    options?: { version?: string; confidence?: number; details?: string },
  ): Promise<Record<string, unknown>> {
    return this.sendEvent(
      "policy.evaluated",
      {
        policy_id: policyId,
        outcome,
        version: options?.version,
        confidence: options?.confidence,
        details: options?.details,
      },
      `policy_${policyId}`,
    );
  }

  async setDiscussionData(options: DiscussionDataOptions): Promise<Record<string, unknown>> {
    return this.sendEvent(
      "discussion.data",
      {
        title: options.title,
        description: options.description,
        topic: options.topic,
        category: options.category,
        tags: options.tags ?? [],
      },
      "discussion_data",
    );
  }

  async seal(options: SealOptions): Promise<Record<string, unknown>> {
    return this.sendEvent(
      "decision.sealed",
      {
        decision_id: options.decisionId,
        action: options.action,
        confidence: options.confidence,
        rationale_summary: options.rationaleSummary,
        alternatives_considered: options.alternativesConsidered ?? [],
        rationale_argument_ids: options.rationaleArgumentIds ?? [],
        decision_procedure: options.decisionProcedure,
        outcome: options.outcome,
      },
      `seal_${options.decisionId}`,
    );
  }

  async abort(reason = "Trace aborted by SDK"): Promise<Record<string, unknown>> {
    return this.transport.post(`/traces/${this._traceId}/abort`, { reason });
  }

  async getStatus(): Promise<Record<string, unknown>> {
    return this.transport.get(`/traces/status/${this._traceId}`);
  }

  async validate(): Promise<Record<string, unknown>> {
    return this.transport.post(`/traces/${this._traceId}/validate`, {});
  }

  async transform(): Promise<Record<string, unknown>> {
    return this.transport.post(`/traces/${this._traceId}/transform`, {});
  }
}
