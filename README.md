# AI Agentree SDK

Trace, audit, and govern AI agent decisions. Works with OpenAI, Anthropic, Ollama, LangChain, and any other LLM.

| SDK | Package | Install |
|-----|---------|---------|
| **Python** | [`ai-agentree-sdk`](https://pypi.org/project/ai-agentree-sdk/) | `pip install ai-agentree-sdk` |
| **TypeScript** | [`@ai-agentree/sdk`](https://www.npmjs.com/package/@ai-agentree/sdk) | `npm install @ai-agentree/sdk` |

## Quick Start — Local Mode (No API Key Needed)

### Python

```python
from aiagentree import LocalTracer, TracedAgent

tracer = LocalTracer()
client = tracer.get_client()

with TracedAgent(client, workflow_id="claim_review", entity_id="CLM-4821") as agent:
    response = agent.chat(your_llm, "Review this insurance claim for $15,000")
    agent.export_markdown("trace.md")
    print(agent.stats())
```

### TypeScript

```typescript
import { LocalTracer, TracedAgent } from "@ai-agentree/sdk";

const tracer = new LocalTracer();
const client = tracer.getClient();

const agent = new TracedAgent(client, { workflowId: "claim_review", entityId: "CLM-4821" });
await agent.start();
const response = await agent.chat(myLlm, "Review this insurance claim for $15,000");
await agent.end();
await agent.exportMarkdown("trace.md");
```

## Documentation

- [Python SDK README](python/README.md)
- [TypeScript SDK README](typescript/README.md)
- [AI Agentree Website](https://ai-agentree.com)

## Features

- **Zero-config local tracing** — no API key needed to get started
- **Auto-tracing** — TracedAgent wraps any LLM and extracts reasoning automatically
- **3 integration stages** — passive, structured prompts, or full argument trees
- **7 export formats** — JSON, text, Markdown, Mermaid, JSONL, raw print, stats
- **PII redaction** — regex-based redaction of emails, phones, SSNs, credit cards, IPs
- **Buffered transport** — batch event submission for high-throughput agents
- **MCP + Function Calling** — built-in tool definitions for Claude, OpenAI, Anthropic

## License

MIT
