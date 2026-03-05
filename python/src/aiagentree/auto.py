"""
AIAgentree SDK - Automatic Tracing for Any LLM.

This module provides zero-configuration decision tracing that works
with any LLM provider. Just wrap your LLM call and traces are created
automatically.

Usage:
    from aiagentree import AgentreeClient
    from aiagentree.auto import traced_decision, TracedAgent

    client = AgentreeClient(api_key="...", base_url="...", tenant_id="...")

    # Option 1: Decorator
    @traced_decision(client, workflow_id="claim_review")
    def review_claim(claim_id):
        return my_llm.chat(f"Review claim {claim_id}")

    # Option 2: Context manager
    with TracedAgent(client, workflow_id="claim_review", entity_id="CLM-4821") as agent:
        response = agent.chat(my_llm, "Review this claim")

    # Option 3: Direct wrapper
    response = client.traced_chat(
        llm=my_llm,
        messages=[{"role": "user", "content": "Review claim CLM-4821"}],
        entity_id="CLM-4821"
    )
"""

import functools
import json
import os
from typing import Callable, Any, Dict, List, Optional, Union
from .prompts import DECISION_SYSTEM_PROMPT, ARGUMENT_SYSTEM_PROMPT, format_decision_prompt, format_argument_prompt
from .extractor import ReasoningExtractor
from .redaction import RedactionConfig


class TracedAgent:
    """
    Context manager for automatic decision tracing.

    Wraps LLM interactions and automatically extracts reasoning
    into AIAgentree traces.

    Usage:
        with TracedAgent(client, workflow_id="review", entity_id="CLM-123") as agent:
            response = agent.chat(llm, "Review this claim")
            # Trace is automatically created, populated, and sealed
    """

    def __init__(
        self,
        client,
        workflow_id: str,
        entity_type: str = "decision",
        entity_id: str = None,
        agent_id: str = None,
        title: str = None,
        auto_seal: bool = True,
        auto_transform: bool = True,
        use_argument_prompt: bool = False,
        redaction: Optional[RedactionConfig] = None,
    ):
        """
        Initialize a traced agent session.

        Args:
            client: AgentreeClient instance
            workflow_id: Workflow identifier (e.g., "claim_review")
            entity_type: Type of entity being decided on (e.g., "claim")
            entity_id: ID of the entity (e.g., "CLM-4821")
            agent_id: Agent identifier (defaults to workflow_id)
            title: Title for the decision trace
            auto_seal: Automatically seal the trace on exit
            auto_transform: Automatically transform after sealing
            use_argument_prompt: Use ARGUMENT_SYSTEM_PROMPT for full pro/con tree (Stage 3)
        """
        self.client = client
        self.workflow_id = workflow_id
        self.entity_type = entity_type
        self.entity_id = entity_id or f"auto_{workflow_id}"
        self.agent_id = agent_id or workflow_id
        self.title = title
        self.auto_seal = auto_seal
        self.auto_transform = auto_transform
        self.use_argument_prompt = use_argument_prompt
        self._redaction = redaction or RedactionConfig()

        self.trace = None
        self.extractor = ReasoningExtractor()
        self._last_response = None
        self._extracted = None
        self._prompt_overrides = None
        self._prompt_version = None

    def __enter__(self):
        """Start the trace."""
        discussion_data = None
        if self.title:
            discussion_data = {"title": self.title}

        self.trace = self.client.start_trace(
            agent_id=self.agent_id,
            workflow_id=self.workflow_id,
            entity_type=self.entity_type,
            entity_id=self.entity_id,
            discussion_data=discussion_data,
        )

        # Use backend-served prompt overrides if available (falls back to SDK defaults)
        trace_data = self.trace.data
        if isinstance(trace_data, dict) and trace_data.get("prompt_overrides"):
            self._prompt_overrides = trace_data["prompt_overrides"]
            self._prompt_version = trace_data.get("prompt_version")

        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Seal and optionally transform the trace."""
        if exc_type is not None:
            # An error occurred - abort the trace
            if self.trace:
                self.trace.abort(reason=f"Error: {exc_val}")
            return False

        if self.trace and self._extracted and self.auto_seal:
            decision = self._extracted.get("decision")
            if decision:
                self.trace.seal(
                    decision_id=f"d_{self.entity_id}",
                    action=decision.get("action", "completed"),
                    confidence=decision.get("confidence"),
                    rationale_summary=decision.get("rationale"),
                    alternatives_considered=decision.get("alternatives_considered", []),
                )

                if self.auto_transform:
                    try:
                        self.trace.transform()
                    except Exception:
                        pass  # Transform failure shouldn't break the flow

        return False

    def chat(
        self,
        llm: Any,
        message: str,
        context: Dict = None,
        use_structured_prompt: bool = True,
        **llm_kwargs,
    ) -> str:
        """
        Send a message to the LLM and automatically trace the reasoning.

        Args:
            llm: Any LLM client with a chat/generate method
            message: The user message
            context: Optional context dict to include
            use_structured_prompt: Whether to prepend structured output instructions
            **llm_kwargs: Additional kwargs to pass to the LLM

        Returns:
            The LLM response text
        """
        # Prepare the prompt
        if self.use_argument_prompt:
            system_prompt = (self._prompt_overrides or {}).get("argument") or ARGUMENT_SYSTEM_PROMPT
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": format_argument_prompt(message)},
            ]
        elif use_structured_prompt:
            system_prompt = (self._prompt_overrides or {}).get("decision") or DECISION_SYSTEM_PROMPT
            formatted_message = format_decision_prompt(message, context)
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": formatted_message},
            ]
        else:
            messages = [{"role": "user", "content": message}]

        # Apply PII redaction before sending to LLM
        if self._redaction.enabled:
            messages = [
                {**m, "content": self._redaction.redact_string(m.get("content", ""))}
                for m in messages
            ]
            if context:
                context = self._redaction.redact_value(context)

        # Call the LLM (support various interfaces)
        response_text = self._call_llm(llm, messages, **llm_kwargs)
        self._last_response = response_text

        # Extract reasoning and submit to trace
        self._extracted = self.extractor.extract(response_text)
        self._submit_to_trace(self._extracted)

        return response_text

    def _call_llm(self, llm: Any, messages: List[Dict], **kwargs) -> str:
        """
        Call the LLM using the appropriate interface.
        Supports: OpenAI, Anthropic, LangChain, Ollama, and generic interfaces.
        """
        # OpenAI-style interface
        if hasattr(llm, 'chat') and hasattr(llm.chat, 'completions'):
            response = llm.chat.completions.create(messages=messages, **kwargs)
            return response.choices[0].message.content

        # Anthropic-style interface
        if hasattr(llm, 'messages') and hasattr(llm.messages, 'create'):
            # Anthropic uses system separately
            system = None
            user_messages = []
            for msg in messages:
                if msg["role"] == "system":
                    system = msg["content"]
                else:
                    user_messages.append(msg)

            response = llm.messages.create(
                messages=user_messages,
                system=system,
                **kwargs
            )
            return response.content[0].text

        # LangChain-style interface
        if hasattr(llm, 'invoke'):
            from langchain_core.messages import HumanMessage, SystemMessage
            lc_messages = []
            for msg in messages:
                if msg["role"] == "system":
                    lc_messages.append(SystemMessage(content=msg["content"]))
                else:
                    lc_messages.append(HumanMessage(content=msg["content"]))
            response = llm.invoke(lc_messages, **kwargs)
            return response.content if hasattr(response, 'content') else str(response)

        # Ollama-style interface
        if hasattr(llm, 'chat'):
            response = llm.chat(messages=messages, **kwargs)
            if isinstance(response, dict):
                return response.get('message', {}).get('content', '')
            return response

        # Generic callable
        if callable(llm):
            return llm(messages, **kwargs)

        raise ValueError(f"Unsupported LLM interface: {type(llm)}")

    def _submit_to_trace(self, extracted: Dict):
        """Submit extracted reasoning to the trace."""
        if not self.trace:
            return

        # Submit inputs
        for inp in extracted.get("inputs", []):
            self.trace.add_input(
                key=inp["key"],
                value=inp["value"],
                source=inp.get("source"),
            )

        # Submit steps
        for step in extracted.get("steps", []):
            self.trace.add_step(
                temp_id=step["temp_id"],
                title=step["title"],
                category=step["category"],
                text=step.get("text"),
                confidence=step.get("confidence"),
                generated_by="llm",
            )

        # Submit relations
        for rel in extracted.get("relations", []):
            self.trace.add_relation(
                parent_temp_id=rel["parent_temp_id"],
                child_temp_id=rel["child_temp_id"],
                is_pro=rel["is_pro"],
            )

    @property
    def trace_id(self) -> Optional[str]:
        """Get the current trace ID."""
        return self.trace.trace_id if self.trace else None

    @property
    def extracted_reasoning(self) -> Optional[Dict]:
        """Get the last extracted reasoning."""
        return self._extracted

    # ── Export methods ────────────────────────────────────────────────

    def print_raw(self):
        """Pretty-print the last raw LLM response to stdout."""
        if self._last_response is None:
            print("[TracedAgent] No response captured yet.")
            return
        print("─── Raw LLM Response ───")
        print(self._last_response)
        print("─" * 24)

    def export_json(self, path: str):
        """Write extracted reasoning as formatted JSON."""
        data = self._export_data()
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, default=str)

    def export_text(self, path: str):
        """Write human-readable plain text summary."""
        data = self._export_data()
        lines = []
        lines.append("DECISION TRACE")
        lines.append(f"Workflow: {self.workflow_id}")
        lines.append(f"Entity: {self.entity_type}/{self.entity_id}")
        lines.append("")

        if data.get("inputs"):
            lines.append("INPUTS:")
            for inp in data["inputs"]:
                lines.append(f"  - {inp['key']}: {inp.get('value', '')}")
            lines.append("")

        if data.get("steps"):
            lines.append("REASONING STEPS:")
            for i, step in enumerate(data["steps"], 1):
                conf = f" (confidence: {step['confidence']})" if step.get("confidence") else ""
                lines.append(f"  {i}. [{step.get('category', 'other')}] {step['title']}{conf}")
                if step.get("text"):
                    lines.append(f"     {step['text']}")
            lines.append("")

        if data.get("relations"):
            lines.append("RELATIONS:")
            for rel in data["relations"]:
                kind = "supports" if rel["is_pro"] else "opposes"
                lines.append(f"  {rel['child_temp_id']} {kind} {rel['parent_temp_id']}")
            lines.append("")

        decision = data.get("decision")
        if decision:
            lines.append("DECISION:")
            lines.append(f"  Action: {decision.get('action', 'N/A')}")
            if decision.get("confidence") is not None:
                lines.append(f"  Confidence: {decision['confidence']}")
            if decision.get("rationale"):
                lines.append(f"  Rationale: {decision['rationale']}")
            if decision.get("alternatives_considered"):
                lines.append(f"  Alternatives: {', '.join(decision['alternatives_considered'])}")

        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")

    def export_markdown(self, path: str):
        """Write Markdown-formatted trace with headers."""
        data = self._export_data()
        lines = []
        lines.append(f"# Decision Trace: {self.workflow_id}")
        lines.append(f"**Entity:** {self.entity_type}/{self.entity_id}")
        lines.append("")

        if data.get("inputs"):
            lines.append("## Inputs")
            for inp in data["inputs"]:
                lines.append(f"- **{inp['key']}**: {inp.get('value', '')}")
            lines.append("")

        if data.get("steps"):
            lines.append("## Reasoning Steps")
            for i, step in enumerate(data["steps"], 1):
                conf = f" _{step['confidence']:.0%}_" if step.get("confidence") else ""
                lines.append(f"### {i}. {step['title']}{conf}")
                lines.append(f"*Category: {step.get('category', 'other')}*")
                if step.get("text"):
                    lines.append(f"\n{step['text']}")
                lines.append("")

        if data.get("relations"):
            lines.append("## Relations")
            for rel in data["relations"]:
                emoji = "+" if rel["is_pro"] else "-"
                lines.append(f"- {rel['child_temp_id']} ({emoji}) {rel['parent_temp_id']}")
            lines.append("")

        decision = data.get("decision")
        if decision:
            lines.append("## Decision")
            lines.append(f"**Action:** {decision.get('action', 'N/A')}")
            if decision.get("confidence") is not None:
                lines.append(f"**Confidence:** {decision['confidence']:.0%}")
            if decision.get("rationale"):
                lines.append(f"\n{decision['rationale']}")
            if decision.get("alternatives_considered"):
                lines.append(f"\n*Alternatives:* {', '.join(decision['alternatives_considered'])}")

        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")

    def export_mermaid(self, path: str):
        """Write simplified Mermaid graph (nodes = steps, edges = relations)."""
        data = self._export_data()
        lines = ["graph TD"]

        for step in data.get("steps", []):
            safe_title = step["title"].replace('"', "'")
            lines.append(f'  {step["temp_id"]}["{safe_title}"]')

        for rel in data.get("relations", []):
            label = "supports" if rel["is_pro"] else "opposes"
            lines.append(f'  {rel["child_temp_id"]} -->|{label}| {rel["parent_temp_id"]}')

        decision = data.get("decision")
        if decision and data.get("steps"):
            action = (decision.get("action") or "decide").replace('"', "'")
            lines.append(f'  decision["{action}"]')
            # Link last step to decision
            last = data["steps"][-1]["temp_id"]
            lines.append(f"  {last} --> decision")

        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")

    def export_jsonl(self, path: str):
        """Append extracted data as a single JSONL line."""
        data = self._export_data()
        data["workflow_id"] = self.workflow_id
        data["entity_type"] = self.entity_type
        data["entity_id"] = self.entity_id
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(data, default=str) + "\n")

    def stats(self) -> Dict:
        """Return summary statistics for the last traced interaction."""
        data = self._export_data()
        raw = self._last_response or ""
        steps = data.get("steps", [])
        categories = set(s.get("category") for s in steps if s.get("category"))
        return {
            "word_count": len(raw.split()) if isinstance(raw, str) else 0,
            "step_count": len(steps),
            "relation_count": len(data.get("relations", [])),
            "input_count": len(data.get("inputs", [])),
            "categories": sorted(categories),
            "has_decision": data.get("decision") is not None,
        }

    def _export_data(self) -> Dict:
        """Return extracted data or empty structure."""
        return self._extracted or {"inputs": [], "steps": [], "relations": [], "decision": None}


def traced_decision(
    client,
    workflow_id: str,
    entity_type: str = "decision",
    auto_transform: bool = True,
):
    """
    Decorator to automatically trace any function that makes a decision.

    The decorated function should return either:
    - A string (LLM response to parse)
    - A dict with 'response' and optionally 'entity_id'

    Usage:
        @traced_decision(client, workflow_id="claim_review")
        def review_claim(claim_id):
            response = my_llm.chat(f"Review claim {claim_id}")
            return {"response": response, "entity_id": claim_id}
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            # Call the original function
            result = func(*args, **kwargs)

            # Parse result
            if isinstance(result, dict):
                response_text = result.get("response", "")
                entity_id = result.get("entity_id", f"auto_{func.__name__}")
            else:
                response_text = str(result)
                entity_id = f"auto_{func.__name__}"

            # Extract and trace
            extractor = ReasoningExtractor()
            extracted = extractor.extract(response_text)

            # Start trace
            trace = client.start_trace(
                agent_id=func.__name__,
                workflow_id=workflow_id,
                entity_type=entity_type,
                entity_id=entity_id,
            )

            # Submit events
            for inp in extracted.get("inputs", []):
                trace.add_input(inp["key"], inp["value"], inp.get("source"))

            for step in extracted.get("steps", []):
                trace.add_step(
                    temp_id=step["temp_id"],
                    title=step["title"],
                    category=step["category"],
                    text=step.get("text"),
                    confidence=step.get("confidence"),
                )

            for rel in extracted.get("relations", []):
                trace.add_relation(
                    rel["parent_temp_id"],
                    rel["child_temp_id"],
                    rel["is_pro"],
                )

            # Seal
            decision = extracted.get("decision")
            if decision:
                trace.seal(
                    decision_id=f"d_{entity_id}",
                    action=decision.get("action", "completed"),
                    confidence=decision.get("confidence"),
                    rationale_summary=decision.get("rationale"),
                )

                if auto_transform:
                    try:
                        trace.transform()
                    except Exception:
                        pass

            return result

        return wrapper
    return decorator


class TracedLLM:
    """
    Wrapper that adds automatic tracing to any LLM client.

    Usage:
        from openai import OpenAI
        from aiagentree.auto import TracedLLM

        openai_client = OpenAI()
        traced_llm = TracedLLM(openai_client, agentree_client, workflow_id="review")

        # Use exactly like the original client
        response = traced_llm.chat.completions.create(
            model="gpt-4",
            messages=[...],
            # Trace metadata
            _entity_id="CLM-4821",
        )
    """

    def __init__(
        self,
        llm: Any,
        client,
        workflow_id: str,
        agent_id: str = None,
        entity_type: str = "decision",
        auto_transform: bool = True,
    ):
        self._llm = llm
        self._client = client
        self._workflow_id = workflow_id
        self._agent_id = agent_id or workflow_id
        self._entity_type = entity_type
        self._auto_transform = auto_transform
        self._extractor = ReasoningExtractor()

    def __getattr__(self, name):
        """Proxy attribute access to the underlying LLM."""
        attr = getattr(self._llm, name)

        # Wrap callable attributes
        if callable(attr):
            return self._wrap_method(attr)

        # Wrap nested objects (like openai.chat.completions)
        if hasattr(attr, '__dict__'):
            return _TracedLLMProxy(attr, self)

        return attr

    def _wrap_method(self, method):
        """Wrap an LLM method to add tracing."""
        @functools.wraps(method)
        def wrapper(*args, **kwargs):
            # Extract trace metadata from kwargs
            entity_id = kwargs.pop('_entity_id', None)
            entity_type = kwargs.pop('_entity_type', self._entity_type)
            title = kwargs.pop('_title', None)

            # Call original method
            response = method(*args, **kwargs)

            # Extract response text
            response_text = self._extract_response_text(response)

            if response_text and entity_id:
                # Create trace
                self._create_trace(response_text, entity_id, entity_type, title)

            return response

        return wrapper

    def _extract_response_text(self, response) -> Optional[str]:
        """Extract text from various response formats."""
        # OpenAI format
        if hasattr(response, 'choices') and response.choices:
            return response.choices[0].message.content

        # Anthropic format
        if hasattr(response, 'content') and response.content:
            return response.content[0].text

        # String
        if isinstance(response, str):
            return response

        # Dict
        if isinstance(response, dict):
            return response.get('content') or response.get('text')

        return None

    def _create_trace(self, response_text: str, entity_id: str, entity_type: str, title: str = None):
        """Create a trace from the response."""
        extracted = self._extractor.extract(response_text)

        discussion_data = {"title": title} if title else None

        trace = self._client.start_trace(
            agent_id=self._agent_id,
            workflow_id=self._workflow_id,
            entity_type=entity_type,
            entity_id=entity_id,
            discussion_data=discussion_data,
        )

        # Submit events
        for inp in extracted.get("inputs", []):
            trace.add_input(inp["key"], inp["value"], inp.get("source"))

        for step in extracted.get("steps", []):
            trace.add_step(
                temp_id=step["temp_id"],
                title=step["title"],
                category=step["category"],
                text=step.get("text"),
                confidence=step.get("confidence"),
            )

        for rel in extracted.get("relations", []):
            trace.add_relation(
                rel["parent_temp_id"],
                rel["child_temp_id"],
                rel["is_pro"],
            )

        decision = extracted.get("decision")
        if decision:
            trace.seal(
                decision_id=f"d_{entity_id}",
                action=decision.get("action", "completed"),
                confidence=decision.get("confidence"),
                rationale_summary=decision.get("rationale"),
            )

            if self._auto_transform:
                try:
                    trace.transform()
                except Exception:
                    pass


class _TracedLLMProxy:
    """Proxy for nested LLM objects (e.g., openai.chat.completions)."""

    def __init__(self, obj, traced_llm: TracedLLM):
        self._obj = obj
        self._traced_llm = traced_llm

    def __getattr__(self, name):
        attr = getattr(self._obj, name)

        if callable(attr):
            return self._traced_llm._wrap_method(attr)

        if hasattr(attr, '__dict__'):
            return _TracedLLMProxy(attr, self._traced_llm)

        return attr
