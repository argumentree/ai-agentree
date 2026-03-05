"""
AIAgentree SDK - Automatic Reasoning Extractor.

Parses LLM output (JSON or freeform text) and converts it into
structured trace events that can be submitted to the AIAgentree API.

Usage:
    from aiagentree.extractor import ReasoningExtractor

    extractor = ReasoningExtractor()
    events = extractor.extract(llm_response_text)
    # Returns list of trace events ready to submit
"""

import json
import re
import uuid
from typing import List, Dict, Any, Optional, Union
from .constants import RECOMMENDED_CATEGORIES


class ExtractionError(Exception):
    """Raised when extraction fails."""
    pass


class ReasoningExtractor:
    """
    Extracts structured reasoning from LLM output.

    Supports:
    - JSON output (from structured prompts)
    - Markdown/numbered lists (from freeform output)
    - Function call results (from OpenAI/Anthropic tool use)
    """

    def __init__(self, strict: bool = False):
        """
        Initialize the extractor.

        Args:
            strict: If True, raise errors on invalid format. If False, do best-effort extraction.
        """
        self.strict = strict
        self._category_keywords = self._build_category_keywords()

    def _build_category_keywords(self) -> Dict[str, List[str]]:
        """Build keyword mappings for category inference."""
        return {
            "risk_assessment": ["risk", "danger", "hazard", "threat", "vulnerability", "exposure"],
            "cost_benefit": ["cost", "benefit", "roi", "investment", "return", "expense", "savings"],
            "compliance_check": ["compliance", "compliant", "regulation", "policy", "rule", "requirement"],
            "customer_context": ["customer", "client", "user", "account", "history", "relationship"],
            "historical_pattern": ["history", "pattern", "previous", "past", "trend", "precedent"],
            "financial_threshold": ["threshold", "limit", "amount", "budget", "cap", "ceiling"],
            "data_validation": ["valid", "verify", "check", "confirm", "validate", "accurate"],
            "regulatory_requirement": ["regulatory", "legal", "law", "statute", "mandate"],
            "policy_evaluation": ["policy", "guideline", "procedure", "protocol", "standard"],
            "priority_assessment": ["priority", "urgent", "important", "critical", "severity"],
            "technical_feasibility": ["technical", "feasible", "possible", "implement", "capability"],
            "ethical_consideration": ["ethical", "moral", "fair", "bias", "discrimination"],
            "security_review": ["security", "secure", "protect", "authentication", "authorization"],
        }

    def extract(self, content: Union[str, Dict, List]) -> Dict[str, Any]:
        """
        Extract structured reasoning from LLM output.

        Args:
            content: LLM response - can be:
                - JSON string
                - Dict (already parsed JSON or function call result)
                - List of messages (conversation format)

        Returns:
            Dict with keys: inputs, steps, relations, decision
        """
        # Handle different input types
        if isinstance(content, dict):
            return self._extract_from_dict(content)
        elif isinstance(content, list):
            return self._extract_from_conversation(content)
        elif isinstance(content, str):
            return self._extract_from_string(content)
        else:
            raise ExtractionError(f"Unsupported content type: {type(content)}")

    def _extract_from_string(self, text: str) -> Dict[str, Any]:
        """Extract from string - try JSON first, then freeform."""
        # Try to find and parse JSON
        json_match = re.search(r'\{[\s\S]*\}', text)
        if json_match:
            try:
                data = json.loads(json_match.group())
                return self._extract_from_dict(data)
            except json.JSONDecodeError:
                pass

        # Fall back to freeform extraction
        return self._extract_from_freeform(text)

    def _extract_from_dict(self, data: Dict) -> Dict[str, Any]:
        """Extract from parsed JSON/dict."""
        result = {
            "inputs": [],
            "steps": [],
            "relations": [],
            "decision": None,
        }

        # Extract inputs
        inputs = data.get("inputs_considered") or data.get("inputs") or []
        for inp in inputs:
            result["inputs"].append({
                "key": inp.get("key", inp.get("name", "unknown")),
                "value": inp.get("value"),
                "source": inp.get("source"),
            })

        # Extract reasoning steps
        steps = data.get("reasoning_steps") or data.get("steps") or []
        for i, step in enumerate(steps):
            step_id = step.get("id", f"s{i+1}")
            category = step.get("category", "other")

            # Infer category if not provided or is "other"
            if category == "other" or not category:
                text = f"{step.get('title', '')} {step.get('reasoning', '')}".lower()
                category = self._infer_category(text)

            result["steps"].append({
                "temp_id": step_id,
                "title": step.get("title", f"Step {i+1}"),
                "category": category,
                "text": step.get("reasoning") or step.get("text") or step.get("explanation"),
                "confidence": step.get("confidence"),
            })

            # Extract relations from supports/opposes
            for supported_id in step.get("supports", []):
                result["relations"].append({
                    "parent_temp_id": supported_id,
                    "child_temp_id": step_id,
                    "is_pro": True,
                })

            for opposed_id in step.get("opposes", []):
                result["relations"].append({
                    "parent_temp_id": opposed_id,
                    "child_temp_id": step_id,
                    "is_pro": False,
                })

        # Extract decision
        decision = data.get("decision")
        if decision:
            result["decision"] = {
                "action": decision.get("action"),
                "confidence": decision.get("confidence"),
                "rationale": decision.get("rationale") or decision.get("rationale_summary"),
                "alternatives_considered": decision.get("alternatives_considered", []),
            }

        return result

    def _extract_from_conversation(self, messages: List[Dict]) -> Dict[str, Any]:
        """Extract from a conversation (list of messages)."""
        # Find the last assistant message
        for msg in reversed(messages):
            if msg.get("role") == "assistant":
                content = msg.get("content", "")
                if isinstance(content, str):
                    return self._extract_from_string(content)
                elif isinstance(content, list):
                    # Handle content blocks (Anthropic format)
                    for block in content:
                        if block.get("type") == "text":
                            return self._extract_from_string(block.get("text", ""))
                        elif block.get("type") == "tool_use":
                            return self._extract_from_dict(block.get("input", {}))

        raise ExtractionError("No assistant message found in conversation")

    def _extract_from_freeform(self, text: str) -> Dict[str, Any]:
        """
        Extract reasoning from freeform text (not JSON).
        Uses heuristics to identify reasoning steps.
        """
        result = {
            "inputs": [],
            "steps": [],
            "relations": [],
            "decision": None,
        }

        # Split into paragraphs/sentences
        paragraphs = [p.strip() for p in text.split('\n\n') if p.strip()]

        # Look for numbered lists or bullet points
        step_pattern = r'^(?:\d+[\.\)]\s*|[-•]\s*|[a-z][\.\)]\s*)(.+)'
        step_id = 0

        for para in paragraphs:
            lines = para.split('\n')
            for line in lines:
                line = line.strip()
                if not line:
                    continue

                # Check for numbered/bulleted items
                match = re.match(step_pattern, line, re.IGNORECASE)
                if match:
                    step_id += 1
                    step_text = match.group(1)
                    title = step_text[:50] + "..." if len(step_text) > 50 else step_text
                    category = self._infer_category(step_text.lower())

                    result["steps"].append({
                        "temp_id": f"s{step_id}",
                        "title": title,
                        "category": category,
                        "text": step_text,
                        "confidence": None,
                    })

        # Look for decision keywords in last paragraph
        if paragraphs:
            last_para = paragraphs[-1].lower()
            decision_keywords = {
                "approve": ["approve", "approved", "accept", "accepted", "grant", "granted"],
                "reject": ["reject", "rejected", "deny", "denied", "decline", "declined"],
                "escalate": ["escalate", "escalated", "review", "manual review", "human review"],
            }

            for action, keywords in decision_keywords.items():
                if any(kw in last_para for kw in keywords):
                    result["decision"] = {
                        "action": action,
                        "confidence": None,
                        "rationale": paragraphs[-1],
                        "alternatives_considered": [],
                    }
                    break

        return result

    def _infer_category(self, text: str) -> str:
        """Infer the most likely category from text content."""
        best_category = "other"
        best_score = 0

        for category, keywords in self._category_keywords.items():
            score = sum(1 for kw in keywords if kw in text)
            if score > best_score:
                best_score = score
                best_category = category

        return best_category

    def to_trace_events(self, extracted: Dict[str, Any], trace_id: str = None) -> List[Dict]:
        """
        Convert extracted data to trace events ready for submission.

        Args:
            extracted: Output from extract()
            trace_id: Optional trace ID to include

        Returns:
            List of event dicts ready to POST to /traces/events
        """
        events = []

        # Input events
        for inp in extracted.get("inputs", []):
            events.append({
                "trace_id": trace_id,
                "type": "input.snapshot",
                "payload": {
                    "key": inp["key"],
                    "value": inp["value"],
                    "source": inp.get("source"),
                    "classification": "internal",
                },
                "event_key": f"input_{inp['key']}",
            })

        # Step events
        for step in extracted.get("steps", []):
            events.append({
                "trace_id": trace_id,
                "type": "deliberation.step",
                "payload": {
                    "temp_id": step["temp_id"],
                    "title": step["title"],
                    "category": step["category"],
                    "text": step.get("text"),
                    "confidence": step.get("confidence"),
                    "generated_by": "llm",
                },
                "event_key": f"step_{step['temp_id']}",
            })

        # Relation events
        for rel in extracted.get("relations", []):
            events.append({
                "trace_id": trace_id,
                "type": "deliberation.relation",
                "payload": {
                    "parent_temp_id": rel["parent_temp_id"],
                    "child_temp_id": rel["child_temp_id"],
                    "is_pro": rel["is_pro"],
                    "relation_type": "supports" if rel["is_pro"] else "opposes",
                    "strength": 1.0,
                },
                "event_key": f"rel_{rel['parent_temp_id']}_{rel['child_temp_id']}",
            })

        # Decision event
        decision = extracted.get("decision")
        if decision and decision.get("action"):
            events.append({
                "trace_id": trace_id,
                "type": "decision.sealed",
                "payload": {
                    "decision_id": f"d_{uuid.uuid4().hex[:8]}",
                    "action": decision["action"],
                    "confidence": decision.get("confidence"),
                    "rationale_summary": decision.get("rationale"),
                    "alternatives_considered": decision.get("alternatives_considered", []),
                },
                "event_key": f"seal_{uuid.uuid4().hex[:8]}",
            })

        return events
