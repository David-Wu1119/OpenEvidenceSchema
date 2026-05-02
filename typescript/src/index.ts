import { createHash, randomUUID } from "node:crypto";

export const AEF_SPEC_VERSION = "1.0" as const;

export const RESERVED_KINDS = new Set<string>([
  "model.proposed",
  "model.validated",
  "model.approved",
  "model.deployed",
  "model.retired",
  "run.created",
  "run.completed",
  "evidence.pack_exported",
  "evidence.pack_imported",
  "incident.opened",
  "incident.closed",
  "vendor.intake",
  "waiver.granted",
  "governance.approval",
  "agent.action",
  "policy.enforced",
]);

const CUSTOM_KIND_RE = /^x-[a-z0-9-]+\.[a-z][a-z0-9_]*$/;
const HEX_64_RE = /^[0-9a-f]{64}$/;

export type JsonPrimitive = string | number | boolean | null;
export type JsonValue = JsonPrimitive | JsonValue[] | { [key: string]: JsonValue };
export type JsonObject = { [key: string]: JsonValue };

export interface AefRecord {
  aef_version: typeof AEF_SPEC_VERSION;
  record_id: string;
  kind: string;
  subject_id: string;
  subject_type: string;
  payload: JsonObject;
  created_at: string;
  previous_hash: string | null;
  hash: string;
  signature: string | null;
  signature_algorithm: string | null;
  ledger_id: string | null;
}

export interface CreateRecordInput {
  kind: string;
  subjectId: string;
  subjectType: string;
  payload: JsonObject;
  previousHash?: string | null;
  createdAt?: string;
  recordId?: string;
  ledgerId?: string | null;
}

export interface VerifyChainError {
  index: number;
  reason: string;
  record_id?: string;
}

export interface VerifyChainResult {
  ok: boolean;
  errors: VerifyChainError[];
}

export class AxiomValidationError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "AxiomValidationError";
  }
}

function assertText(value: unknown, fieldName: string, maxLength = 255): string {
  if (typeof value !== "string" || value.length === 0 || value.length > maxLength) {
    throw new AxiomValidationError(`${fieldName} must be a non-empty string up to ${maxLength} characters`);
  }
  return value;
}

function assertJsonValue(value: unknown, path: string): asserts value is JsonValue {
  if (value === null || typeof value === "string" || typeof value === "boolean") return;
  if (typeof value === "number") {
    if (!Number.isFinite(value)) throw new AxiomValidationError(`${path} contains a non-finite number`);
    return;
  }
  if (Array.isArray(value)) {
    value.forEach((entry, index) => assertJsonValue(entry, `${path}[${index}]`));
    return;
  }
  if (typeof value === "object" && Object.getPrototypeOf(value) === Object.prototype) {
    for (const [key, entry] of Object.entries(value as Record<string, unknown>)) {
      assertJsonValue(entry, `${path}.${key}`);
    }
    return;
  }
  throw new AxiomValidationError(`${path} must be JSON-native`);
}

function assertJsonObject(value: unknown, fieldName: string): JsonObject {
  if (!value || typeof value !== "object" || Array.isArray(value) || Object.getPrototypeOf(value) !== Object.prototype) {
    throw new AxiomValidationError(`${fieldName} must be a JSON object`);
  }
  assertJsonValue(value, fieldName);
  return value as JsonObject;
}

export function normalizeCreatedAt(value: string): string {
  assertText(value, "created_at");
  if (!/(Z|\+00:00)$/.test(value)) throw new AxiomValidationError("created_at must be UTC with Z or +00:00");
  const normalized = value.endsWith("Z") ? `${value.slice(0, -1)}+00:00` : value;
  const parsed = Date.parse(normalized.replace("+00:00", "Z"));
  if (Number.isNaN(parsed)) throw new AxiomValidationError("created_at must be RFC3339");
  return normalized;
}

export function canonicalJson(value: JsonValue): string {
  assertJsonValue(value, "$"
  );
  if (value === null || typeof value === "boolean" || typeof value === "number" || typeof value === "string") {
    return JSON.stringify(value);
  }
  if (Array.isArray(value)) return `[${value.map((entry) => canonicalJson(entry)).join(",")}]`;
  return `{${Object.keys(value).sort().map((key) => `${JSON.stringify(key)}:${canonicalJson(value[key] as JsonValue)}`).join(",")}}`;
}

export function validateKind(kind: string): void {
  assertText(kind, "kind", 128);
  if (!RESERVED_KINDS.has(kind) && !CUSTOM_KIND_RE.test(kind)) {
    throw new AxiomValidationError("kind must be a reserved AEF kind or x-{org}.{name}");
  }
}

export function canonicalBody(input: {
  kind: string;
  subjectId: string;
  subjectType: string;
  payload: JsonObject;
  createdAt: string;
  previousHash?: string | null;
}): string {
  validateKind(input.kind);
  const previousHash = input.previousHash ?? null;
  if (previousHash !== null && !HEX_64_RE.test(previousHash)) {
    throw new AxiomValidationError("previous_hash must be lowercase sha256 hex or null");
  }
  return canonicalJson({
    created_at: normalizeCreatedAt(input.createdAt),
    kind: input.kind,
    payload: assertJsonObject(input.payload, "payload"),
    previous_hash: previousHash,
    subject_id: assertText(input.subjectId, "subject_id"),
    subject_type: assertText(input.subjectType, "subject_type", 50),
  });
}

export function computeHash(input: Parameters<typeof canonicalBody>[0]): string {
  return createHash("sha256").update(canonicalBody(input), "utf8").digest("hex");
}

export function createRecord(input: CreateRecordInput): AefRecord {
  const createdAt = normalizeCreatedAt(input.createdAt ?? new Date().toISOString());
  const previousHash = input.previousHash ?? null;
  const hash = computeHash({ ...input, createdAt, previousHash });
  return validateRecord({
    aef_version: AEF_SPEC_VERSION,
    record_id: input.recordId ?? randomUUID(),
    kind: input.kind,
    subject_id: input.subjectId,
    subject_type: input.subjectType,
    payload: input.payload,
    created_at: createdAt,
    previous_hash: previousHash,
    hash,
    signature: null,
    signature_algorithm: null,
    ledger_id: input.ledgerId ?? null,
  });
}

export function validateRecord(value: unknown): AefRecord {
  const record = assertJsonObject(value, "record") as unknown as AefRecord;
  if (record.aef_version !== AEF_SPEC_VERSION) throw new AxiomValidationError(`unsupported AEF version: ${record.aef_version}`);
  assertText(record.record_id, "record_id");
  validateKind(record.kind);
  assertText(record.subject_id, "subject_id");
  assertText(record.subject_type, "subject_type", 50);
  const payload = assertJsonObject(record.payload, "payload");
  const createdAt = normalizeCreatedAt(record.created_at);
  const previousHash = record.previous_hash ?? null;
  if (previousHash !== null && !HEX_64_RE.test(previousHash)) throw new AxiomValidationError("previous_hash must be lowercase sha256 hex or null");
  if (!HEX_64_RE.test(record.hash)) throw new AxiomValidationError("hash must be lowercase sha256 hex");
  return { ...record, payload, created_at: createdAt, previous_hash: previousHash, signature: record.signature ?? null, signature_algorithm: record.signature_algorithm ?? null, ledger_id: record.ledger_id ?? null };
}

export function recordToJson(record: unknown): string {
  return canonicalJson(validateRecord(record) as unknown as JsonObject);
}

export function recordFromJson(encoded: string | Uint8Array): AefRecord {
  const text = typeof encoded === "string" ? encoded : new TextDecoder().decode(encoded);
  return validateRecord(JSON.parse(text));
}

export function verifyChain(records: readonly unknown[]): VerifyChainResult {
  const errors: VerifyChainError[] = [];
  let previousHash: string | null = null;
  records.forEach((raw, index) => {
    try {
      const record = validateRecord(raw);
      const expectedHash = computeHash({
        kind: record.kind,
        subjectId: record.subject_id,
        subjectType: record.subject_type,
        payload: record.payload,
        createdAt: record.created_at,
        previousHash: record.previous_hash,
      });
      if (record.hash !== expectedHash) errors.push({ index, record_id: record.record_id, reason: "hash_mismatch" });
      if (record.previous_hash !== previousHash) errors.push({ index, record_id: record.record_id, reason: "broken_previous_hash_link" });
      previousHash = record.hash;
    } catch (error) {
      errors.push({ index, reason: `invalid_record:${error instanceof Error ? error.message : String(error)}` });
      previousHash = null;
    }
  });
  return { ok: errors.length === 0, errors };
}
