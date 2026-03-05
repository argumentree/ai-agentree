/**
 * AIAgentree TypeScript SDK — PII Redaction.
 *
 * Regex-based PII detection and masking for trace events.
 */

const PII_PATTERNS: Record<string, { pattern: RegExp; token: string }> = {
  email: {
    pattern: /[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}/g,
    token: "[EMAIL_REDACTED]",
  },
  phone: {
    pattern: /(?<!\d)(?:\+?1[\s\-.]?)?\(?\d{3}\)?[\s\-.]?\d{3}[\s\-.]?\d{4}(?!\d)/g,
    token: "[PHONE_REDACTED]",
  },
  ssn: {
    pattern: /(?<!\d)\d{3}[\s\-]?\d{2}[\s\-]?\d{4}(?!\d)/g,
    token: "[SSN_REDACTED]",
  },
  credit_card: {
    pattern: /(?<!\d)(?:4\d{3}|5[1-5]\d{2}|3[47]\d{2}|6(?:011|5\d{2}))[\s\-]?\d{4}[\s\-]?\d{4}[\s\-]?\d{4}(?!\d)/g,
    token: "[CC_REDACTED]",
  },
  ip_address: {
    pattern: /(?<!\d)(?:(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\.){3}(?:25[0-5]|2[0-4]\d|[01]?\d\d?)(?!\d)/g,
    token: "[IP_REDACTED]",
  },
};

export interface RedactionOptions {
  /** Whether redaction is active (default: false) */
  enabled?: boolean;
  /** Which PII types to redact (default: all) */
  patterns?: Set<string>;
  /** Custom patterns: name -> { pattern, token } */
  additionalPatterns?: Record<string, { pattern: RegExp; token: string }>;
}

export class RedactionConfig {
  readonly enabled: boolean;
  readonly patterns: Set<string>;
  readonly additionalPatterns: Record<string, { pattern: RegExp; token: string }>;

  constructor(options: RedactionOptions = {}) {
    this.enabled = options.enabled ?? false;
    this.patterns = options.patterns ?? new Set(Object.keys(PII_PATTERNS));
    this.additionalPatterns = options.additionalPatterns ?? {};
  }

  /** Redact PII from a string. */
  redactString(text: string): string {
    if (!this.enabled || typeof text !== "string") return text;

    let result = text;
    for (const name of this.patterns) {
      const entry = PII_PATTERNS[name];
      if (entry) {
        result = result.replace(new RegExp(entry.pattern.source, "g"), entry.token);
      }
    }
    for (const { pattern, token } of Object.values(this.additionalPatterns)) {
      result = result.replace(new RegExp(pattern.source, "g"), token);
    }
    return result;
  }

  /** Recursively redact PII from a value. */
  redactValue(value: unknown): unknown {
    if (!this.enabled) return value;
    if (typeof value === "string") return this.redactString(value);
    if (Array.isArray(value)) return value.map((v) => this.redactValue(v));
    if (value && typeof value === "object") {
      const result: Record<string, unknown> = {};
      for (const [k, v] of Object.entries(value as Record<string, unknown>)) {
        result[k] = this.redactValue(v);
      }
      return result;
    }
    return value;
  }
}
