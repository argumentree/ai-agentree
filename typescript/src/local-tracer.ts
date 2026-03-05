/**
 * AIAgentree TypeScript SDK — Local-first tracer.
 *
 * Port of Python SDK local_tracer.py — zero-config local tracing
 * (console + file) without needing an API key or backend.
 */

import type { Transport, LocalTracerOptions } from "./types.js";
import { ConsoleTransport, FileTransport } from "./transport.js";
import { AgentreeClient } from "./client.js";
import * as path from "node:path";

/**
 * Fans out post()/get() to multiple transports.
 */
class CompositeTransport implements Transport {
  private transports: Transport[];
  private firstTraceDone = false;
  private showTeaser = true;

  constructor(transports: Transport[]) {
    this.transports = transports;
  }

  async post(urlPath: string, data: Record<string, unknown>): Promise<Record<string, unknown>> {
    let result: Record<string, unknown> | null = null;
    for (const t of this.transports) {
      const r = await t.post(urlPath, data);
      if (!result) result = r;
    }

    // Print one-time teaser after first trace is sealed
    if (
      this.showTeaser &&
      !this.firstTraceDone &&
      urlPath === "/traces/events" &&
      data.type === "decision.sealed"
    ) {
      this.firstTraceDone = true;
      this.printTeaser();
    }

    return result ?? { success: true };
  }

  async get(urlPath: string, params?: Record<string, string | number>): Promise<Record<string, unknown>> {
    let result: Record<string, unknown> | null = null;
    for (const t of this.transports) {
      const r = await t.get(urlPath, params);
      if (!result) result = r;
    }
    return result ?? { success: true, data: {} };
  }

  private printTeaser(): void {
    // Only if we have a console transport
    if (this.transports.some((t) => t instanceof ConsoleTransport)) {
      const msg = [
        "",
        "\x1b[35m╭─────────────────────────────────────────────────╮\x1b[0m",
        "\x1b[35m│\x1b[0m  \x1b[1mAIAgentree\x1b[0m — Decision traced locally!          \x1b[35m│\x1b[0m",
        "\x1b[35m│\x1b[0m                                                 \x1b[35m│\x1b[0m",
        "\x1b[35m│\x1b[0m  Connect to cloud for: validation, precedent    \x1b[35m│\x1b[0m",
        "\x1b[35m│\x1b[0m  search, audit trails & team dashboards.        \x1b[35m│\x1b[0m",
        "\x1b[35m│\x1b[0m  → https://aiagentree.com/docs/quickstart       \x1b[35m│\x1b[0m",
        "\x1b[35m╰─────────────────────────────────────────────────╯\x1b[0m",
        "",
      ].join("\n");
      console.log(msg);
    }
  }
}

/**
 * Zero-config local tracer — console + file output, no API needed.
 *
 * Usage:
 *   const tracer = new LocalTracer();
 *   const client = tracer.getClient();
 *
 *   const agent = new TracedAgent(client, { workflowId: "review", entityId: "CLM-1" });
 *   await agent.start();
 *   await agent.chat(myLlm, "Review this claim");
 *   await agent.end();
 */
export class LocalTracer {
  private filePath: string;
  private transport: Transport;

  constructor(options?: LocalTracerOptions) {
    this.filePath = options?.filePath ?? path.join(process.cwd(), "agentree-traces.jsonl");
    const console = options?.console ?? true;
    const colored = options?.colored ?? true;

    const transports: Transport[] = [];
    if (console) transports.push(new ConsoleTransport(colored));
    transports.push(new FileTransport(this.filePath));

    this.transport = new CompositeTransport(transports);
  }

  /**
   * Return an AgentreeClient wired to local transports.
   */
  getClient(): AgentreeClient {
    return new AgentreeClient({
      apiKey: "local",
      baseUrl: "local",
      tenantId: "local",
      transport: this.transport,
    });
  }
}
