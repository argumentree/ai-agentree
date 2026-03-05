/**
 * AIAgentree TypeScript SDK — Error classes.
 */

export class AgentreeError extends Error {
  statusCode?: number;
  response?: Record<string, unknown>;

  constructor(message: string, statusCode?: number, response?: Record<string, unknown>) {
    super(message);
    this.name = "AgentreeError";
    this.statusCode = statusCode;
    this.response = response;
  }
}

export class ValidationError extends AgentreeError {
  errors: string[];

  constructor(message: string, errors?: string[]) {
    super(message);
    this.name = "ValidationError";
    this.errors = errors ?? [];
  }
}

export class RateLimitError extends AgentreeError {
  retryAfter?: number;
  resetsAt?: string;

  constructor(message: string, retryAfter?: number, resetsAt?: string) {
    super(message, 429);
    this.name = "RateLimitError";
    this.retryAfter = retryAfter;
    this.resetsAt = resetsAt;
  }
}
