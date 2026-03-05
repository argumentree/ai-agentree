/**
 * AIAgentree TypeScript SDK — Client.
 *
 * Main entry point for interacting with the AIAgentree API.
 */

import { HttpTransport } from "./transport.js";
import { Trace } from "./trace.js";
import type {
  AgentreeClientOptions,
  StartTraceOptions,
  ListTracesOptions,
  Transport,
} from "./types.js";

export class AgentreeClient {
  private transport: Transport;

  constructor(options: AgentreeClientOptions) {
    this.transport =
      options.transport ??
      new HttpTransport({
        baseUrl: options.baseUrl,
        apiKey: options.apiKey,
        tenantId: options.tenantId,
        timeout: options.timeout,
        maxRetries: options.maxRetries,
      });
  }

  async startTrace(options: StartTraceOptions): Promise<Trace> {
    const data = {
      agent_id: options.agentId,
      workflow_id: options.workflowId,
      entity_type: options.entityType,
      entity_id: options.entityId,
      agent_version: options.agentVersion,
      agent_category: options.agentCategory,
      correlation_id: options.correlationId,
      discussion_data: options.discussionData,
    };
    const result = await this.transport.post("/traces", data);
    return new Trace(this.transport, result);
  }

  async getTrace(traceId: string): Promise<Record<string, unknown>> {
    return this.transport.get(`/traces/${traceId}`);
  }

  async listTraces(options?: ListTracesOptions): Promise<Record<string, unknown>> {
    const params: Record<string, string | number> = {
      page: options?.page ?? 1,
      limit: options?.limit ?? 20,
    };
    if (options?.status) params.status = options.status;
    if (options?.agentId) params.agent_id = options.agentId;
    return this.transport.get("/traces", params);
  }

  async validateTrace(traceId: string): Promise<Record<string, unknown>> {
    return this.transport.post(`/traces/${traceId}/validate`, {});
  }

  async transformTrace(traceId: string): Promise<Record<string, unknown>> {
    return this.transport.post(`/traces/${traceId}/transform`, {});
  }

  async getValidationStats(): Promise<Record<string, unknown>> {
    return this.transport.get("/traces/stats/validation");
  }
}
