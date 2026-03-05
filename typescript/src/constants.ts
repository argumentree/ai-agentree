/**
 * AIAgentree TypeScript SDK — Constants and recommended categories.
 */

/** Recommended deliberation categories (free-text, not enforced). */
export const RECOMMENDED_CATEGORIES = [
  "risk_assessment",
  "cost_benefit",
  "compliance_check",
  "customer_context",
  "historical_pattern",
  "financial_threshold",
  "data_validation",
  "regulatory_requirement",
  "policy_evaluation",
  "priority_assessment",
  "sentiment_analysis",
  "business_rule",
  "margin_impact",
  "technical_feasibility",
  "ethical_consideration",
  "security_review",
  "performance_impact",
  "resource_availability",
  "stakeholder_impact",
  "legal_review",
  "operational_readiness",
] as const;

/** Event types accepted by the ingestion API. */
export const EVENT_TYPES = [
  "trace.started",
  "input.snapshot",
  "deliberation.step",
  "deliberation.relation",
  "relation.defined",
  "policy.evaluated",
  "decision.sealed",
  "approval.submitted",
  "approval.requested",
  "approval.recorded",
  "exception.raised",
  "exception.resolved",
  "discussion.data",
  "tool.called",
  "tool.result",
  "trace.completed",
  "trace.aborted",
  "trace.error",
] as const;

/** Significance levels for decision traces. */
export const SIGNIFICANCE_LEVELS = [
  "routine",
  "exception",
  "precedent_setting",
  "policy_override",
  "crisis",
] as const;
