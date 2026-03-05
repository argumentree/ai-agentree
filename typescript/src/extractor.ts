/**
 * AIAgentree TypeScript SDK — Automatic Reasoning Extractor.
 *
 * Port of Python SDK extractor.py — parses LLM output (JSON or freeform)
 * into structured trace events.
 */

import { randomUUID } from "node:crypto";
import type { ExtractedReasoning } from "./types.js";
import { RECOMMENDED_CATEGORIES } from "./constants.js";

export class ExtractionError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "ExtractionError";
  }
}

/** Keyword map for category inference. */
const CATEGORY_KEYWORDS: Record<string, string[]> = {
  risk_assessment: ["risk", "danger", "hazard", "threat", "vulnerability", "exposure"],
  cost_benefit: ["cost", "benefit", "roi", "investment", "return", "expense", "savings"],
  compliance_check: ["compliance", "compliant", "regulation", "policy", "rule", "requirement"],
  customer_context: ["customer", "client", "user", "account", "history", "relationship"],
  historical_pattern: ["history", "pattern", "previous", "past", "trend", "precedent"],
  financial_threshold: ["threshold", "limit", "amount", "budget", "cap", "ceiling"],
  data_validation: ["valid", "verify", "check", "confirm", "validate", "accurate"],
  regulatory_requirement: ["regulatory", "legal", "law", "statute", "mandate"],
  policy_evaluation: ["policy", "guideline", "procedure", "protocol", "standard"],
  priority_assessment: ["priority", "urgent", "important", "critical", "severity"],
  technical_feasibility: ["technical", "feasible", "possible", "implement", "capability"],
  ethical_consideration: ["ethical", "moral", "fair", "bias", "discrimination"],
  security_review: ["security", "secure", "protect", "authentication", "authorization"],
};

type InputData = { key: string; value: unknown; source?: string };
type StepData = { temp_id: string; title: string; category: string; text?: string; confidence?: number };
type RelationData = { parent_temp_id: string; child_temp_id: string; is_pro: boolean };
type DecisionData = { action: string; confidence?: number; rationale?: string; alternatives_considered?: string[] } | null;

/**
 * Extracts structured reasoning from LLM output.
 *
 * Supports:
 * - JSON output (from structured prompts)
 * - Markdown/numbered lists (from freeform output)
 * - Function call results (from OpenAI/Anthropic tool use)
 * - Conversation arrays (finds last assistant message)
 */
export class ReasoningExtractor {
  private strict: boolean;

  constructor(strict = false) {
    this.strict = strict;
  }

  /**
   * Extract structured reasoning from LLM output.
   */
  extract(content: string | Record<string, unknown> | Array<Record<string, unknown>>): ExtractedReasoning {
    if (Array.isArray(content)) {
      return this.extractFromConversation(content);
    }
    if (typeof content === "object" && content !== null) {
      return this.extractFromDict(content);
    }
    if (typeof content === "string") {
      return this.extractFromString(content);
    }
    throw new ExtractionError(`Unsupported content type: ${typeof content}`);
  }

  private extractFromString(text: string): ExtractedReasoning {
    // Try to find and parse JSON
    const jsonMatch = text.match(/\{[\s\S]*\}/);
    if (jsonMatch) {
      try {
        const data = JSON.parse(jsonMatch[0]) as Record<string, unknown>;
        return this.extractFromDict(data);
      } catch {
        // Fall through to freeform
      }
    }
    return this.extractFromFreeform(text);
  }

  private extractFromDict(data: Record<string, unknown>): ExtractedReasoning {
    const result: ExtractedReasoning = {
      inputs: [],
      steps: [],
      relations: [],
      decision: null,
    };

    // Extract inputs
    const inputs = (data.inputs_considered ?? data.inputs ?? []) as Array<Record<string, unknown>>;
    for (const inp of inputs) {
      result.inputs.push({
        key: (inp.key ?? inp.name ?? "unknown") as string,
        value: inp.value,
        source: inp.source as string | undefined,
      });
    }

    // Extract reasoning steps
    const steps = (data.reasoning_steps ?? data.steps ?? []) as Array<Record<string, unknown>>;
    for (let i = 0; i < steps.length; i++) {
      const step = steps[i];
      const stepId = (step.id ?? `s${i + 1}`) as string;
      let category = (step.category ?? "other") as string;

      // Infer category if not provided or is "other"
      if (category === "other" || !category) {
        const text = `${step.title ?? ""} ${step.reasoning ?? ""}`.toLowerCase();
        category = this.inferCategory(text);
      }

      result.steps.push({
        temp_id: stepId,
        title: (step.title ?? `Step ${i + 1}`) as string,
        category,
        text: (step.reasoning ?? step.text ?? step.explanation) as string | undefined,
        confidence: step.confidence as number | undefined,
      });

      // Extract relations from supports/opposes
      const supports = (step.supports ?? []) as string[];
      for (const supportedId of supports) {
        result.relations.push({
          parent_temp_id: supportedId,
          child_temp_id: stepId,
          is_pro: true,
        });
      }

      const opposes = (step.opposes ?? []) as string[];
      for (const opposedId of opposes) {
        result.relations.push({
          parent_temp_id: opposedId,
          child_temp_id: stepId,
          is_pro: false,
        });
      }
    }

    // Extract decision
    const decision = data.decision as Record<string, unknown> | undefined;
    if (decision) {
      result.decision = {
        action: (decision.action ?? "") as string,
        confidence: decision.confidence as number | undefined,
        rationale: (decision.rationale ?? decision.rationale_summary) as string | undefined,
        alternatives_considered: (decision.alternatives_considered ?? []) as string[],
      };
    }

    return result;
  }

  private extractFromConversation(messages: Array<Record<string, unknown>>): ExtractedReasoning {
    // Find the last assistant message
    for (let i = messages.length - 1; i >= 0; i--) {
      const msg = messages[i];
      if (msg.role !== "assistant") continue;

      const content = msg.content;
      if (typeof content === "string") {
        return this.extractFromString(content);
      }
      if (Array.isArray(content)) {
        for (const block of content as Array<Record<string, unknown>>) {
          if (block.type === "text") {
            return this.extractFromString((block.text ?? "") as string);
          }
          if (block.type === "tool_use") {
            return this.extractFromDict((block.input ?? {}) as Record<string, unknown>);
          }
        }
      }
    }
    throw new ExtractionError("No assistant message found in conversation");
  }

  private extractFromFreeform(text: string): ExtractedReasoning {
    const result: ExtractedReasoning = {
      inputs: [],
      steps: [],
      relations: [],
      decision: null,
    };

    const paragraphs = text.split("\n\n").map(p => p.trim()).filter(Boolean);
    const stepPattern = /^(?:\d+[.)]\s*|[-•]\s*|[a-z][.)]\s*)(.+)/i;
    let stepId = 0;

    for (const para of paragraphs) {
      for (const line of para.split("\n")) {
        const trimmed = line.trim();
        if (!trimmed) continue;

        const match = trimmed.match(stepPattern);
        if (match) {
          stepId++;
          const stepText = match[1];
          const title = stepText.length > 50 ? stepText.slice(0, 50) + "..." : stepText;
          const category = this.inferCategory(stepText.toLowerCase());

          result.steps.push({
            temp_id: `s${stepId}`,
            title,
            category,
            text: stepText,
          });
        }
      }
    }

    // Look for decision keywords in last paragraph
    if (paragraphs.length > 0) {
      const lastPara = paragraphs[paragraphs.length - 1].toLowerCase();
      const decisionKeywords: Record<string, string[]> = {
        approve: ["approve", "approved", "accept", "accepted", "grant", "granted"],
        reject: ["reject", "rejected", "deny", "denied", "decline", "declined"],
        escalate: ["escalate", "escalated", "review", "manual review", "human review"],
      };

      for (const [action, keywords] of Object.entries(decisionKeywords)) {
        if (keywords.some(kw => lastPara.includes(kw))) {
          result.decision = {
            action,
            rationale: paragraphs[paragraphs.length - 1],
            alternatives_considered: [],
          };
          break;
        }
      }
    }

    return result;
  }

  private inferCategory(text: string): string {
    let bestCategory = "other";
    let bestScore = 0;

    for (const [category, keywords] of Object.entries(CATEGORY_KEYWORDS)) {
      const score = keywords.filter(kw => text.includes(kw)).length;
      if (score > bestScore) {
        bestScore = score;
        bestCategory = category;
      }
    }
    return bestCategory;
  }

  /**
   * Convert extracted data to trace events ready for submission.
   */
  toTraceEvents(extracted: ExtractedReasoning, traceId?: string): Array<Record<string, unknown>> {
    const events: Array<Record<string, unknown>> = [];

    for (const inp of extracted.inputs) {
      events.push({
        trace_id: traceId,
        type: "input.snapshot",
        payload: { key: inp.key, value: inp.value, source: inp.source, classification: "internal" },
        event_key: `input_${inp.key}`,
      });
    }

    for (const step of extracted.steps) {
      events.push({
        trace_id: traceId,
        type: "deliberation.step",
        payload: {
          temp_id: step.temp_id,
          title: step.title,
          category: step.category,
          text: step.text,
          confidence: step.confidence,
          generated_by: "llm",
        },
        event_key: `step_${step.temp_id}`,
      });
    }

    for (const rel of extracted.relations) {
      events.push({
        trace_id: traceId,
        type: "deliberation.relation",
        payload: {
          parent_temp_id: rel.parent_temp_id,
          child_temp_id: rel.child_temp_id,
          is_pro: rel.is_pro,
          relation_type: rel.is_pro ? "supports" : "opposes",
          strength: 1.0,
        },
        event_key: `rel_${rel.parent_temp_id}_${rel.child_temp_id}`,
      });
    }

    if (extracted.decision?.action) {
      const id = randomUUID().replace(/-/g, "").slice(0, 8);
      events.push({
        trace_id: traceId,
        type: "decision.sealed",
        payload: {
          decision_id: `d_${id}`,
          action: extracted.decision.action,
          confidence: extracted.decision.confidence,
          rationale_summary: extracted.decision.rationale,
          alternatives_considered: extracted.decision.alternatives_considered ?? [],
        },
        event_key: `seal_${id}`,
      });
    }

    return events;
  }
}
