/**
 * AIAgentree TypeScript SDK — Transport layer.
 *
 * Provides HTTP, File, and Console transports implementing the Transport interface.
 */

import { writeFile, appendFile } from "node:fs/promises";
import { randomUUID } from "node:crypto";
import type { Transport } from "./types.js";
import { AgentreeError, RateLimitError } from "./errors.js";

/** Return synthetic trace data for local transports so Trace constructor works. */
function syntheticTraceResult(path: string, data: Record<string, unknown>): Record<string, unknown> | null {
  if (path === "/traces" && data.agent_id) {
    return {
      success: true,
      data: {
        trace_id: `local_${randomUUID().replace(/-/g, "").slice(0, 12)}`,
        trace_status: "started",
      },
    };
  }
  return null;
}

// ── HTTP Transport ──────────────────────────────────────────────────

export class HttpTransport implements Transport {
  private baseUrl: string;
  private headers: Record<string, string>;
  private timeout: number;
  private maxRetries: number;

  constructor(options: {
    baseUrl: string;
    apiKey: string;
    tenantId: string;
    timeout?: number;
    maxRetries?: number;
  }) {
    this.baseUrl = options.baseUrl.replace(/\/+$/, "");
    this.timeout = (options.timeout ?? 30) * 1000;
    this.maxRetries = options.maxRetries ?? 3;
    this.headers = {
      "x-api-key": options.apiKey,
      "x-tenant-id": options.tenantId,
      "Content-Type": "application/json",
      "User-Agent": "aiagentree-typescript-sdk/0.1.0",
    };
  }

  private url(path: string): string {
    return `${this.baseUrl}/api/aiagentree${path}`;
  }

  private async handleResponse(res: Response): Promise<Record<string, unknown>> {
    const data = (await res.json().catch(() => ({}))) as Record<string, unknown>;

    if (res.status === 429) {
      throw new RateLimitError(
        (data.error as string) ?? "Rate limit exceeded",
        data.retry_after as number | undefined,
        data.resets_at as string | undefined,
      );
    }
    if (res.status >= 400) {
      throw new AgentreeError(
        (data.error as string) ?? `HTTP ${res.status}`,
        res.status,
        data,
      );
    }
    return data;
  }

  private async retryRequest(
    method: "GET" | "POST",
    url: string,
    body?: Record<string, unknown>,
    params?: Record<string, string | number>,
  ): Promise<Record<string, unknown>> {
    let finalUrl = url;
    if (params) {
      const qs = new URLSearchParams();
      for (const [k, v] of Object.entries(params)) {
        qs.set(k, String(v));
      }
      finalUrl += `?${qs.toString()}`;
    }

    for (let attempt = 0; attempt < this.maxRetries; attempt++) {
      try {
        const res = await fetch(finalUrl, {
          method,
          headers: this.headers,
          body: body ? JSON.stringify(body) : undefined,
          signal: AbortSignal.timeout(this.timeout),
        });
        return await this.handleResponse(res);
      } catch (err) {
        if (err instanceof AgentreeError) throw err;
        if (attempt === this.maxRetries - 1) {
          throw new AgentreeError(`Request failed after ${this.maxRetries} retries`);
        }
        await new Promise((r) => setTimeout(r, 2 ** attempt * 1000));
      }
    }
    throw new AgentreeError("Request failed");
  }

  async post(path: string, data: Record<string, unknown>): Promise<Record<string, unknown>> {
    return this.retryRequest("POST", this.url(path), data);
  }

  async get(path: string, params?: Record<string, string | number>): Promise<Record<string, unknown>> {
    return this.retryRequest("GET", this.url(path), undefined, params);
  }
}

// ── File Transport ──────────────────────────────────────────────────

export class FileTransport implements Transport {
  private filePath: string;
  private initialized = false;

  constructor(filePath: string) {
    this.filePath = filePath;
  }

  async post(path: string, data: Record<string, unknown>): Promise<Record<string, unknown>> {
    const line = JSON.stringify({ timestamp: new Date().toISOString(), method: "POST", path, data }) + "\n";
    if (!this.initialized) {
      await writeFile(this.filePath, line, "utf-8");
      this.initialized = true;
    } else {
      await appendFile(this.filePath, line, "utf-8");
    }
    return syntheticTraceResult(path, data) ?? { success: true };
  }

  async get(path: string, params?: Record<string, string | number>): Promise<Record<string, unknown>> {
    const line = JSON.stringify({ timestamp: new Date().toISOString(), method: "GET", path, params }) + "\n";
    if (!this.initialized) {
      await writeFile(this.filePath, line, "utf-8");
      this.initialized = true;
    } else {
      await appendFile(this.filePath, line, "utf-8");
    }
    return { success: true, data: {} };
  }
}

// ── Console Transport ───────────────────────────────────────────────

export class ConsoleTransport implements Transport {
  private colored: boolean;

  constructor(colored = true) {
    this.colored = colored;
  }

  private format(label: string, path: string, data: unknown): string {
    const ts = new Date().toISOString();
    const payload = JSON.stringify(data, null, 2);
    if (this.colored) {
      return `\x1b[36m[${ts}]\x1b[0m \x1b[33m${label}\x1b[0m ${path}\n${payload}`;
    }
    return `[${ts}] ${label} ${path}\n${payload}`;
  }

  async post(path: string, data: Record<string, unknown>): Promise<Record<string, unknown>> {
    console.log(this.format("POST", path, data));
    return syntheticTraceResult(path, data) ?? { success: true };
  }

  async get(path: string, params?: Record<string, string | number>): Promise<Record<string, unknown>> {
    console.log(this.format("GET", path, params ?? {}));
    return { success: true, data: {} };
  }
}

// ── Buffered Transport ─────────────────────────────────────────────

interface BufferedEvent {
  trace_id: string;
  data: Record<string, unknown>;
}

export class BufferedTransport implements Transport {
  private transport: Transport;
  private buffer: BufferedEvent[] = [];
  private maxBufferSize: number;
  private flushIntervalMs: number;
  private intervalHandle: ReturnType<typeof setInterval> | null = null;

  constructor(
    transport: Transport,
    options?: { maxBufferSize?: number; flushIntervalMs?: number },
  ) {
    this.transport = transport;
    this.maxBufferSize = options?.maxBufferSize ?? 10;
    this.flushIntervalMs = options?.flushIntervalMs ?? 5000;
    this.intervalHandle = setInterval(() => {
      void this.flush();
    }, this.flushIntervalMs);
  }

  async post(path: string, data: Record<string, unknown>): Promise<Record<string, unknown>> {
    if (path === "/traces/events") {
      this.buffer.push({ trace_id: data.trace_id as string, data });
      if (this.buffer.length >= this.maxBufferSize) {
        void this.flush();
      }
      return { success: true };
    }
    return this.transport.post(path, data);
  }

  async get(path: string, params?: Record<string, string | number>): Promise<Record<string, unknown>> {
    return this.transport.get(path, params);
  }

  async flush(): Promise<void> {
    if (this.buffer.length === 0) return;

    const events = this.buffer.splice(0);
    const grouped = new Map<string, Record<string, unknown>[]>();

    for (const evt of events) {
      const list = grouped.get(evt.trace_id);
      if (list) {
        list.push(evt.data);
      } else {
        grouped.set(evt.trace_id, [evt.data]);
      }
    }

    const promises: Promise<Record<string, unknown>>[] = [];
    for (const [trace_id, batch] of grouped) {
      promises.push(
        this.transport.post("/traces/batch", { trace_id, events: batch }),
      );
    }
    await Promise.all(promises);
  }

  async close(): Promise<void> {
    if (this.intervalHandle !== null) {
      clearInterval(this.intervalHandle);
      this.intervalHandle = null;
    }
    await this.flush();
  }
}
