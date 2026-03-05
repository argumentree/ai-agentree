"""Trace builder for AIAgentree SDK."""

import uuid


class Trace:
    """Builder for constructing and submitting a decision trace.

    Usage:
        trace = client.start_trace(agent_id="my-agent", ...)
        trace.add_input("key", value, source="database")
        trace.add_step(temp_id="s1", title="Check X", category="risk_assessment")
        trace.add_relation("s1", "s2", is_pro=True)
        trace.set_discussion_data(title="My Decision")
        result = trace.seal(decision_id="d1", action="approve", confidence=0.9)
    """

    def __init__(self, transport, trace_data):
        self._transport = transport
        self._trace_id = trace_data["data"]["trace_id"]
        self._trace_data = trace_data["data"]
        self._steps = []

    @property
    def trace_id(self):
        return self._trace_id

    @property
    def data(self):
        return self._trace_data

    def _send_event(self, event_type, payload, event_key=None):
        """Send a single event to the trace."""
        event = {
            "trace_id": self._trace_id,
            "type": event_type,
            "payload": payload,
            "event_key": event_key or f"{event_type}_{uuid.uuid4().hex[:12]}",
        }
        return self._transport.post("/traces/events", event)

    def add_input(self, key, value, source=None, classification="internal",
                  captured_by=None):
        """Add an input snapshot to the trace."""
        payload = {
            "key": key,
            "value": value,
            "source": source,
            "classification": classification,
            "captured_by": captured_by,
        }
        return self._send_event("input.snapshot", payload,
                                event_key=f"input_{key}")

    def add_step(self, temp_id, title, category, confidence=None, text=None,
                 evidence=None, evidence_refs=None, sources=None, pros=None,
                 cons=None, preferred=None, why_preferred=None,
                 hierarchy_level=0, generated_by="llm", model_info=None):
        """Add a deliberation step to the trace."""
        payload = {
            "temp_id": temp_id,
            "title": title,
            "category": category,
            "confidence": confidence,
            "text": text,
            "evidence": evidence,
            "evidence_refs": evidence_refs or [],
            "sources": sources,
            "pros": pros or [],
            "cons": cons or [],
            "preferred": preferred,
            "why_preferred": why_preferred,
            "hierarchy_level": hierarchy_level,
            "generated_by": generated_by,
            "model_info": model_info or {},
        }
        self._steps.append(temp_id)
        return self._send_event("deliberation.step", payload,
                                event_key=f"step_{temp_id}")

    def add_relation(self, parent_temp_id, child_temp_id, is_pro=True,
                     relation_type=None, strength=1.0):
        """Add a relation between two deliberation steps."""
        payload = {
            "parent_temp_id": parent_temp_id,
            "child_temp_id": child_temp_id,
            "is_pro": is_pro,
            "relation_type": relation_type or ("supports" if is_pro else "opposes"),
            "strength": strength,
        }
        return self._send_event("deliberation.relation", payload,
                                event_key=f"rel_{parent_temp_id}_{child_temp_id}")

    def add_policy(self, policy_id, outcome, version=None, confidence=None,
                   details=None):
        """Add a policy evaluation event."""
        payload = {
            "policy_id": policy_id,
            "outcome": outcome,
            "version": version,
            "confidence": confidence,
            "details": details,
        }
        return self._send_event("policy.evaluated", payload,
                                event_key=f"policy_{policy_id}")

    def set_discussion_data(self, title, description=None, topic=None,
                            category=None, tags=None):
        """Set metadata for the Discussion that will be created on transform."""
        payload = {
            "title": title,
            "description": description,
            "topic": topic,
            "category": category,
            "tags": tags or [],
        }
        return self._send_event("discussion.data", payload,
                                event_key="discussion_data")

    def seal(self, decision_id, action, confidence=None,
             rationale_summary=None, alternatives_considered=None,
             rationale_argument_ids=None, decision_procedure=None,
             outcome=None):
        """Seal the decision and complete the trace."""
        payload = {
            "decision_id": decision_id,
            "action": action,
            "confidence": confidence,
            "rationale_summary": rationale_summary,
            "alternatives_considered": alternatives_considered or [],
            "rationale_argument_ids": rationale_argument_ids or [],
            "decision_procedure": decision_procedure,
            "outcome": outcome,
        }
        result = self._send_event("decision.sealed", payload,
                                  event_key=f"seal_{decision_id}")
        return result

    def abort(self, reason="Trace aborted by SDK"):
        """Abort the trace."""
        return self._transport.post(
            f"/traces/{self._trace_id}/abort",
            {"reason": reason}
        )

    def get_status(self):
        """Get the current status of the trace."""
        return self._transport.get(f"/traces/status/{self._trace_id}")

    def validate(self):
        """Trigger validation of the trace."""
        return self._transport.post(f"/traces/{self._trace_id}/validate", {})

    def transform(self):
        """Trigger transformation of the trace."""
        return self._transport.post(f"/traces/{self._trace_id}/transform", {})
