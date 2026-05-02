import { createHash, randomUUID } from "node:crypto";

export const AEF_SPEC_VERSION = "1.0";

export const RESERVED_KINDS = new Set([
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
const DEFAULT_HTTP_TIMEOUT_MS = 10_000;
const STANDALONE_API_PREFIX = "/v1/axiom";

export class AxiomValidationError extends Error {
  constructor(message) {
    super(message);
    this.name = "AxiomValidationError";
  }
}

export class AxiomHttpError extends Error {
  constructor(message, { status = null, body = null } = {}) {
    super(message);
    this.name = "AxiomHttpError";
    this.status = status;
    this.body = body;
  }
}

function ensureJsonNative(value, path) {
  if (value === null) {
    return;
  }
  const valueType = typeof value;
  if (valueType === "string" || valueType === "boolean") {
    return;
  }
  if (valueType === "number") {
    if (!Number.isFinite(value)) {
      throw new AxiomValidationError(`${path} contains a non-finite number`);
    }
    return;
  }
  if (Array.isArray(value)) {
    value.forEach((item, index) => ensureJsonNative(item, `${path}[${index}]`));
    return;
  }
  if (valueType === "object" && Object.getPrototypeOf(value) === Object.prototype) {
    for (const [key, item] of Object.entries(value)) {
      ensureJsonNative(item, `${path}.${key}`);
    }
    return;
  }
  throw new AxiomValidationError(`${path} contains a non-JSON-native value`);
}

function assertString(value, fieldName, { minLength = 1, maxLength = 255 } = {}) {
  if (typeof value !== "string") {
    throw new AxiomValidationError(`${fieldName} must be a string`);
  }
  if (value.length < minLength || value.length > maxLength) {
    throw new AxiomValidationError(`${fieldName} must be ${minLength}..${maxLength} characters`);
  }
}

export function normalizeCreatedAt(value) {
  assertString(value, "created_at");
  if (!/(Z|\+00:00)$/.test(value)) {
    throw new AxiomValidationError("created_at must use UTC with Z or +00:00");
  }
  const isoCandidate = value.endsWith("Z") ? value : value.replace("+00:00", "Z");
  const parsed = new Date(isoCandidate);
  if (Number.isNaN(parsed.getTime())) {
    throw new AxiomValidationError("created_at must be RFC3339");
  }
  return value.endsWith("Z") ? value.slice(0, -1) + "+00:00" : value;
}

function canonicalize(value, path = "$") {
  ensureJsonNative(value, path);
  if (value === null || typeof value === "number" || typeof value === "boolean") {
    return JSON.stringify(value);
  }
  if (typeof value === "string") {
    return JSON.stringify(value);
  }
  if (Array.isArray(value)) {
    return `[${value.map((item, index) => canonicalize(item, `${path}[${index}]`)).join(",")}]`;
  }
  return `{${Object.keys(value)
    .sort()
    .map((key) => `${JSON.stringify(key)}:${canonicalize(value[key], `${path}.${key}`)}`)
    .join(",")}}`;
}

export function canonicalBody({ kind, subjectId, subjectType, payload, createdAt, previousHash }) {
  validateKind(kind);
  assertString(subjectId, "subject_id");
  assertString(subjectType, "subject_type", { maxLength: 50 });
  if (previousHash !== null && previousHash !== undefined && !HEX_64_RE.test(previousHash)) {
    throw new AxiomValidationError("previous_hash must be a lowercase 64-character hex string or null");
  }
  if (!payload || typeof payload !== "object" || Array.isArray(payload)) {
    throw new AxiomValidationError("payload must be a JSON object");
  }
  return canonicalize({
    created_at: normalizeCreatedAt(createdAt),
    kind,
    payload,
    previous_hash: previousHash ?? null,
    subject_id: subjectId,
    subject_type: subjectType,
  });
}

export function computeHash({ kind, subjectId, subjectType, payload, createdAt, previousHash = null }) {
  return createHash("sha256")
    .update(canonicalBody({ kind, subjectId, subjectType, payload, createdAt, previousHash }), "utf8")
    .digest("hex");
}

export function validateKind(kind) {
  assertString(kind, "kind", { maxLength: 128 });
  if (!RESERVED_KINDS.has(kind) && !CUSTOM_KIND_RE.test(kind)) {
    throw new AxiomValidationError("kind must be a reserved AEF kind or an x-{org}.{name} custom kind");
  }
}

export function createRecord({
  kind,
  subjectId,
  subjectType,
  payload,
  previousHash = null,
  createdAt = new Date().toISOString().replace("Z", "+00:00"),
  recordId = randomUUID(),
  ledgerId = null,
}) {
  const hash = computeHash({ kind, subjectId, subjectType, payload, createdAt, previousHash });
  return validateRecord({
    aef_version: AEF_SPEC_VERSION,
    record_id: recordId,
    kind,
    subject_id: subjectId,
    subject_type: subjectType,
    payload,
    created_at: normalizeCreatedAt(createdAt),
    previous_hash: previousHash,
    hash,
    signature: null,
    signature_algorithm: null,
    ledger_id: ledgerId,
  });
}

export function recordToJson(record) {
  return canonicalize(validateRecord(record));
}

export function recordFromJson(value) {
  const raw = typeof value === "string" ? value : new TextDecoder().decode(value);
  return validateRecord(JSON.parse(raw));
}

export function validateRecord(record) {
  if (!record || typeof record !== "object" || Array.isArray(record)) {
    throw new AxiomValidationError("record must be a JSON object");
  }
  if (record.aef_version !== AEF_SPEC_VERSION) {
    throw new AxiomValidationError(`unsupported AEF version: ${record.aef_version}`);
  }
  assertString(record.record_id, "record_id");
  validateKind(record.kind);
  assertString(record.subject_id, "subject_id");
  assertString(record.subject_type, "subject_type", { maxLength: 50 });
  if (!record.payload || typeof record.payload !== "object" || Array.isArray(record.payload)) {
    throw new AxiomValidationError("payload must be a JSON object");
  }
  ensureJsonNative(record.payload, "payload");
  const normalizedCreatedAt = normalizeCreatedAt(record.created_at);
  if (record.previous_hash !== null && record.previous_hash !== undefined && !HEX_64_RE.test(record.previous_hash)) {
    throw new AxiomValidationError("previous_hash must be a lowercase 64-character hex string or null");
  }
  if (!HEX_64_RE.test(record.hash)) {
    throw new AxiomValidationError("hash must be a lowercase 64-character hex string");
  }
  if ((record.signature && !record.signature_algorithm) || (record.signature_algorithm && !record.signature)) {
    throw new AxiomValidationError("signature and signature_algorithm must be provided together");
  }
  if (record.signature_algorithm && !["Ed25519", "RS256", "ES256"].includes(record.signature_algorithm)) {
    throw new AxiomValidationError("signature_algorithm must be Ed25519, RS256, or ES256");
  }
  if (record.ledger_id !== null && record.ledger_id !== undefined) {
    assertString(record.ledger_id, "ledger_id");
  }
  return {
    ...record,
    created_at: normalizedCreatedAt,
    previous_hash: record.previous_hash ?? null,
    ledger_id: record.ledger_id ?? null,
    signature: record.signature ?? null,
    signature_algorithm: record.signature_algorithm ?? null,
  };
}

export function verifyChain(records) {
  const errors = [];
  let previousHash = null;
  records.forEach((rawRecord, index) => {
    try {
      const record = validateRecord(rawRecord);
      const expectedHash = computeHash({
        kind: record.kind,
        subjectId: record.subject_id,
        subjectType: record.subject_type,
        payload: record.payload,
        createdAt: record.created_at,
        previousHash: record.previous_hash,
      });
      if (record.hash !== expectedHash) {
        errors.push({ index, reason: "hash_mismatch" });
      }
      if (record.previous_hash !== previousHash) {
        errors.push({ index, reason: "broken_previous_hash_link" });
      }
      previousHash = record.hash;
    } catch (error) {
      errors.push({ index, reason: `invalid_record:${error.message}` });
    }
  });
  return { ok: errors.length === 0, errors };
}

function normalizeBaseUrl(value) {
  assertString(value, "baseUrl", { maxLength: 2048 });
  let parsed;
  try {
    parsed = new URL(value);
  } catch (error) {
    throw new AxiomValidationError("baseUrl must be an absolute HTTP(S) URL");
  }
  if (!["http:", "https:"].includes(parsed.protocol)) {
    throw new AxiomValidationError("baseUrl must use http or https");
  }
  parsed.hash = "";
  parsed.search = "";
  return parsed.toString().replace(/\/$/, "");
}

function normalizeTimeoutMs(value) {
  const normalized = Number(value);
  if (!Number.isSafeInteger(normalized) || normalized <= 0 || normalized > 300_000) {
    throw new AxiomValidationError("timeoutMs must be a positive integer up to 300000");
  }
  return normalized;
}

function normalizeFetchImpl(fetchImpl) {
  const resolved = fetchImpl ?? globalThis.fetch;
  if (typeof resolved !== "function") {
    throw new AxiomValidationError("fetch implementation is required in this runtime");
  }
  return resolved;
}

function encodeQuery(params) {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(params || {})) {
    if (value !== null && value !== undefined && value !== "") {
      query.set(key, String(value));
    }
  }
  const rendered = query.toString();
  return rendered ? `?${rendered}` : "";
}

function normalizePath(path) {
  assertString(path, "path", { maxLength: 512 });
  if (!path.startsWith("/")) {
    throw new AxiomValidationError("path must start with /");
  }
  if (path.includes("..")) {
    throw new AxiomValidationError("path must not contain .. segments");
  }
  return path;
}

async function parseResponseBody(response) {
  const contentType = response.headers?.get?.("content-type") ?? "";
  if (contentType.includes("application/json")) {
    return response.json();
  }
  const text = await response.text();
  if (!text) {
    return null;
  }
  try {
    return JSON.parse(text);
  } catch {
    return text;
  }
}

export class AxiomClient {
  constructor({ baseUrl, apiKey = null, fetchImpl = null, timeoutMs = DEFAULT_HTTP_TIMEOUT_MS } = {}) {
    this.baseUrl = normalizeBaseUrl(baseUrl);
    this.apiKey = apiKey == null ? null : String(apiKey).trim();
    if (this.apiKey === "") {
      throw new AxiomValidationError("apiKey must not be empty when provided");
    }
    this.fetchImpl = normalizeFetchImpl(fetchImpl);
    this.timeoutMs = normalizeTimeoutMs(timeoutMs);
  }

  async request(path, { method = "GET", query = null, body = undefined, headers = {} } = {}) {
    const normalizedMethod = String(method || "GET").toUpperCase();
    const normalizedPath = normalizePath(path);
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), this.timeoutMs);
    const requestHeaders = {
      Accept: "application/json",
      ...headers,
    };
    const requestInit = {
      method: normalizedMethod,
      headers: requestHeaders,
      signal: controller.signal,
    };
    if (this.apiKey) {
      requestHeaders.Authorization = `Bearer ${this.apiKey}`;
    }
    if (body !== undefined) {
      ensureJsonNative(body, "body");
      requestHeaders["Content-Type"] = "application/json";
      requestInit.body = JSON.stringify(body);
    }

    try {
      const response = await this.fetchImpl(`${this.baseUrl}${normalizedPath}${encodeQuery(query)}`, requestInit);
      const parsedBody = await parseResponseBody(response);
      if (!response.ok) {
        throw new AxiomHttpError(`Axiom request failed with HTTP ${response.status}`, {
          status: response.status,
          body: parsedBody,
        });
      }
      return parsedBody;
    } catch (error) {
      if (error instanceof AxiomHttpError) {
        throw error;
      }
      if (error?.name === "AbortError") {
        throw new AxiomHttpError(`Axiom request timed out after ${this.timeoutMs}ms`, { status: null });
      }
      throw error;
    } finally {
      clearTimeout(timeout);
    }
  }

  getStandalonePublicApi() {
    return this.request(`${STANDALONE_API_PREFIX}/standalone/public-api`);
  }

  getStandaloneBillingTiers() {
    return this.request(`${STANDALONE_API_PREFIX}/standalone/billing-tiers`);
  }

  getStandaloneOnboarding({ planId = null } = {}) {
    return this.request(`${STANDALONE_API_PREFIX}/standalone/onboarding`, {
      query: { plan_id: planId },
    });
  }

  buildInclusionProof(payload) {
    return this.request(`${STANDALONE_API_PREFIX}/inclusion-proof`, {
      method: "POST",
      body: payload,
    });
  }

  verifyInclusionProof(proof) {
    return this.request(`${STANDALONE_API_PREFIX}/inclusion-proof/verify`, {
      method: "POST",
      body: { proof },
    });
  }

  buildConsistencyProof(payload) {
    return this.request(`${STANDALONE_API_PREFIX}/consistency-proof`, {
      method: "POST",
      body: payload,
    });
  }

  verifyConsistencyProof(proof) {
    return this.request(`${STANDALONE_API_PREFIX}/consistency-proof/verify`, {
      method: "POST",
      body: { proof },
    });
  }

  buildIsolationProof(payload) {
    return this.request(`${STANDALONE_API_PREFIX}/isolation-proof`, {
      method: "POST",
      body: payload,
    });
  }

  verifyIsolationProof(proof) {
    return this.request(`${STANDALONE_API_PREFIX}/isolation-proof/verify`, {
      method: "POST",
      body: { proof },
    });
  }

  summarizeRuntimeReceiptBatch(payload) {
    return this.request(`${STANDALONE_API_PREFIX}/runtime-receipts/batch`, {
      method: "POST",
      body: payload,
    });
  }
}
