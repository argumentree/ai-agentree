/**
 * Basic Trace Example — @aiagentree/sdk
 *
 * Demonstrates the full trace lifecycle:
 *   1. Connect to AIAgentree
 *   2. Create a decision trace
 *   3. Add inputs, deliberation steps, and relations
 *   4. Seal the decision
 *   5. Validate and transform into an Argumentree discussion
 *
 * Prerequisites:
 *   - Backend running at http://localhost:5000
 *   - AIAGENTREE_ENABLED=true in backend .env
 *   - An API key (create via Admin UI or POST /api/aiagentree/api-keys)
 *   - Your tenant ID (visible in the browser URL or admin panel)
 *
 * Usage:
 *   npx tsx sdk/typescript/examples/basic-trace.ts
 */

import { AgentreeClient, RateLimitError, AgentreeError } from "../src/index.js";

// ── Configuration ────────────────────────────────────────────────────
const API_KEY = process.env.AGENTREE_API_KEY ?? "ask_replace_me";
const BASE_URL = process.env.AGENTREE_BASE_URL ?? "http://localhost:5000";
const TENANT_ID = process.env.AGENTREE_TENANT_ID ?? "replace-with-your-tenant-id";

async function main() {
  // ── Step 1: Connect ──────────────────────────────────────────────
  console.log("Connecting to AIAgentree...");
  const client = new AgentreeClient({
    apiKey: API_KEY,
    baseUrl: BASE_URL,
    tenantId: TENANT_ID,
  });

  // ── Step 2: Create trace ─────────────────────────────────────────
  console.log("Creating trace...");
  const trace = await client.startTrace({
    agentId: "claims-processor",
    workflowId: "claim_review",
    entityType: "claim",
    entityId: "CLM-4821",
  });
  console.log(`  Trace ID: ${trace.traceId}`);

  // ── Step 3: Add inputs ───────────────────────────────────────────
  console.log("Adding inputs...");
  await trace.addInput("claim_amount", 2340.0, { source: "database" });
  await trace.addInput("customer_tier", "gold", { source: "crm" });
  await trace.addInput("claim_type", "auto_damage", { source: "form" });

  // ── Step 4: Add deliberation steps ───────────────────────────────
  console.log("Adding deliberation steps...");
  await trace.addStep({
    tempId: "s1",
    title: "Check claim threshold",
    category: "financial_threshold",
    confidence: 0.95,
    text: "Claim amount $2,340 is under the $5,000 auto-approve threshold.",
  });

  await trace.addStep({
    tempId: "s2",
    title: "Verify customer history",
    category: "customer_context",
    confidence: 0.88,
    text: "Gold-tier customer with 3 prior approved claims, no fraud flags.",
  });

  await trace.addStep({
    tempId: "s3",
    title: "Policy compliance check",
    category: "compliance_check",
    confidence: 0.92,
    text: "Claim meets all documentation requirements per policy v2.1.",
  });

  // ── Step 5: Define relations ─────────────────────────────────────
  console.log("Adding relations...");
  await trace.addRelation("s1", "s2", { isPro: true });
  await trace.addRelation("s1", "s3", { isPro: true });

  // ── Step 6: Set discussion metadata ──────────────────────────────
  console.log("Setting discussion data...");
  await trace.setDiscussionData({
    title: "Claim Review: CLM-4821",
    description: "Automated review of auto damage claim for gold-tier customer.",
    tags: ["insurance", "auto-approve", "gold-tier"],
  });

  // ── Step 7: Seal the decision ────────────────────────────────────
  // Sealing auto-validates the trace on the backend. The response includes
  // validation_status and quality_score so you know immediately if it's
  // ready for transformation — no separate validate() call needed.
  console.log("Sealing decision...");
  const sealResult = await trace.seal({
    decisionId: "d1",
    action: "approve",
    confidence: 0.94,
    rationaleSummary: "Auto-approved: under threshold, clean history, fully compliant.",
    alternativesConsidered: ["manual_review", "escalate_to_manager"],
  });
  const sealData = (sealResult.data ?? sealResult) as Record<string, unknown>;
  console.log("  Decision sealed!");
  console.log(`  Validation: ${sealData.validation_status ?? "unknown"}`);
  console.log(`  Quality score: ${sealData.quality_score ?? "-"}`);

  // ── Step 8: Transform ─────────────────────────────────────────────
  console.log("Transforming to Argumentree...");
  const transform = await trace.transform();
  const tData = (transform.data ?? transform) as Record<string, unknown>;
  const tResult = (tData.transform_result ?? {}) as Record<string, unknown>;
  console.log(`  Discussion ID: ${tResult.discussion_id ?? "-"}`);
  console.log(`  Arguments: ${(tResult.argument_ids as string[])?.length ?? 0}`);
  console.log(`  Fix relations: ${(tResult.fix_relation_ids as string[])?.length ?? 0}`);
  console.log(`  Flex relations: ${(tResult.flex_relation_ids as string[])?.length ?? 0}`);

  console.log();
  console.log("Done! View the trace at:");
  console.log(`  http://localhost:3000/aiagentree/decisions/${trace.traceId}`);
}

main().catch((err) => {
  if (err instanceof RateLimitError) {
    console.error(`Rate limited: ${err.message}. Retry after ${err.retryAfter}s.`);
    process.exit(1);
  }
  if (err instanceof AgentreeError) {
    console.error(`API error (${err.statusCode}): ${err.message}`);
    process.exit(1);
  }
  console.error(`Error: ${err}`);
  process.exit(1);
});
