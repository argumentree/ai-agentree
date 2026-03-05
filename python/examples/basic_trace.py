"""
Basic Trace Example — ai-agentree-sdk

This script demonstrates the full trace lifecycle:
  1. Connect to AIAgentree
  2. Create a decision trace
  3. Add inputs, deliberation steps, and relations
  4. Seal the decision
  5. Validate and transform into an Argumentree discussion

Prerequisites:
  - Backend running at http://localhost:5000
  - AIAGENTREE_ENABLED=true in backend .env
  - An API key (create via Admin UI or POST /api/aiagentree/api-keys)
  - Your tenant ID (visible in the browser URL or admin panel)

Usage:
  pip install -e sdk/python
  python sdk/python/examples/basic_trace.py
"""

import sys
import os

# Allow running from repo root without installing
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from aiagentree import AgentreeClient, AgentreeError, RateLimitError

# ── Configuration ────────────────────────────────────────────────────
# Replace these with your actual values:
API_KEY = os.environ.get("AGENTREE_API_KEY", "ask_replace_me")
BASE_URL = os.environ.get("AGENTREE_BASE_URL", "http://localhost:5000")
TENANT_ID = os.environ.get("AGENTREE_TENANT_ID", "replace-with-your-tenant-id")


def main():
    # ── Step 1: Connect ──────────────────────────────────────────────
    print("Connecting to AIAgentree...")
    client = AgentreeClient(
        api_key=API_KEY,
        base_url=BASE_URL,
        tenant_id=TENANT_ID,
    )

    # ── Step 2: Create trace ─────────────────────────────────────────
    print("Creating trace...")
    trace = client.start_trace(
        agent_id="claims-processor",
        workflow_id="claim_review",
        entity_type="claim",
        entity_id="CLM-4821",
    )
    print(f"  Trace ID: {trace.trace_id}")

    # ── Step 3: Add inputs ───────────────────────────────────────────
    print("Adding inputs...")
    trace.add_input("claim_amount", 2340.00, source="database")
    trace.add_input("customer_tier", "gold", source="crm")
    trace.add_input("claim_type", "auto_damage", source="form")

    # ── Step 4: Add deliberation steps ───────────────────────────────
    print("Adding deliberation steps...")
    trace.add_step(
        temp_id="s1",
        title="Check claim threshold",
        category="financial_threshold",
        confidence=0.95,
        text="Claim amount $2,340 is under the $5,000 auto-approve threshold.",
    )

    trace.add_step(
        temp_id="s2",
        title="Verify customer history",
        category="customer_context",
        confidence=0.88,
        text="Gold-tier customer with 3 prior approved claims, no fraud flags.",
    )

    trace.add_step(
        temp_id="s3",
        title="Policy compliance check",
        category="compliance_check",
        confidence=0.92,
        text="Claim meets all documentation requirements per policy v2.1.",
    )

    # ── Step 5: Define relations ─────────────────────────────────────
    print("Adding relations...")
    trace.add_relation("s1", "s2", is_pro=True)   # history supports threshold check
    trace.add_relation("s1", "s3", is_pro=True)   # compliance supports threshold check

    # ── Step 6: Set discussion metadata ──────────────────────────────
    print("Setting discussion data...")
    trace.set_discussion_data(
        title="Claim Review: CLM-4821",
        description="Automated review of auto damage claim for gold-tier customer.",
        tags=["insurance", "auto-approve", "gold-tier"],
    )

    # ── Step 7: Seal the decision ────────────────────────────────────
    # Sealing auto-validates the trace on the backend. The response includes
    # validation_status and quality_score so you know immediately if it's
    # ready for transformation — no separate validate() call needed.
    print("Sealing decision...")
    seal_result = trace.seal(
        decision_id="d1",
        action="approve",
        confidence=0.94,
        rationale_summary="Auto-approved: under threshold, clean history, fully compliant.",
        alternatives_considered=["manual_review", "escalate_to_manager"],
    )
    seal_data = seal_result.get("data", seal_result)
    print(f"  Decision sealed!")
    print(f"  Validation: {seal_data.get('validation_status', 'unknown')}")
    print(f"  Quality score: {seal_data.get('quality_score', '-')}")

    # ── Step 8: Transform ─────────────────────────────────────────────
    print("Transforming to Argumentree...")
    transform = trace.transform()
    t_data = transform.get("data", transform)
    t_result = t_data.get("transform_result", {})
    print(f"  Discussion ID: {t_result.get('discussion_id', '-')}")
    print(f"  Arguments: {len(t_result.get('argument_ids', []))}")
    print(f"  Fix relations: {len(t_result.get('fix_relation_ids', []))}")
    print(f"  Flex relations: {len(t_result.get('flex_relation_ids', []))}")

    print()
    print("Done! View the trace at:")
    print(f"  http://localhost:3000/aiagentree/decisions/{trace.trace_id}")


if __name__ == "__main__":
    try:
        main()
    except RateLimitError as e:
        print(f"Rate limited: {e}. Retry after {e.retry_after}s.")
        sys.exit(1)
    except AgentreeError as e:
        print(f"API error ({e.status_code}): {e}")
        sys.exit(1)
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)
