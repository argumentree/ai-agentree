# Changelog

## 0.1.0 (2026-03-05)

Initial release.

- `AgentreeClient` with full trace lifecycle (start, events, seal, validate, transform)
- `Trace` builder with `add_input`, `add_step`, `add_relation`, `add_policy`, `seal`, `abort`
- `TracedAgent` and `TracedLLM` for auto-tracing OpenAI/Anthropic/Ollama calls
- `ReasoningExtractor` for structured reasoning extraction from LLM output
- `LocalTracer` for offline-first tracing (file/console output)
- `instrument_llm` for monkey-patching LLM clients
- `RedactionConfig` for PII redaction (emails, phones, SSNs, credit cards, IPs)
- `BufferedTransport` for batched event submission
- `FileTransport` and `ConsoleTransport` for local development
- `DECISION_SYSTEM_PROMPT` and `ARGUMENT_SYSTEM_PROMPT` with backend prompt override support
- Deterministic event keys for idempotent ingestion
- Auto-retry with exponential backoff on connection failures
- Seal response includes `validation_status` and `quality_score` (auto-validate on seal)
