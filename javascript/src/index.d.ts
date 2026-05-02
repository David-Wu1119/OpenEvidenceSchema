export type AefSpecVersion = "1.0";

export type AefReservedKind =
  | "model.proposed"
  | "model.validated"
  | "model.approved"
  | "model.deployed"
  | "model.retired"
  | "run.created"
  | "run.completed"
  | "evidence.pack_exported"
  | "evidence.pack_imported"
  | "incident.opened"
  | "incident.closed"
  | "vendor.intake"
  | "waiver.granted"
  | "governance.approval"
  | "agent.action"
  | "policy.enforced";

export type AefCustomKind = `x-${string}.${string}`;
export type AefKind = AefReservedKind | AefCustomKind;
export type AefSignatureAlgorithm = "Ed25519" | "RS256" | "ES256";

export type JsonPrimitive = string | number | boolean | null;
export type JsonValue = JsonPrimitive | JsonObject | JsonValue[];
export interface JsonObject {
  [key: string]: JsonValue;
}

export interface AefRecord {
  aef_version: AefSpecVersion;
  record_id: string;
  kind: AefKind;
  subject_id: string;
  subject_type: string;
  payload: JsonObject;
  created_at: string;
  previous_hash: string | null;
  hash: string;
  signature: string | null;
  signature_algorithm: AefSignatureAlgorithm | null;
  ledger_id: string | null;
}

export interface CanonicalBodyInput {
  kind: string;
  subjectId: string;
  subjectType: string;
  payload: JsonObject;
  createdAt: string;
  previousHash?: string | null;
}

export interface ComputeHashInput extends CanonicalBodyInput {
  previousHash?: string | null;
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
}

export interface VerifyChainResult {
  ok: boolean;
  errors: VerifyChainError[];
}

export interface AxiomClientOptions {
  baseUrl: string;
  apiKey?: string | null;
  fetchImpl?: typeof fetch | null;
  timeoutMs?: number;
}

export interface AxiomRequestOptions {
  method?: string;
  query?: Record<string, string | number | boolean | null | undefined> | null;
  body?: JsonValue;
  headers?: Record<string, string>;
}

export interface LedgerInclusionLeafInput {
  record_id: string;
  sequence: number;
  record_hash: string;
  tenant_id?: string | null;
}

export interface LedgerInclusionProofInput {
  leaves: LedgerInclusionLeafInput[];
  target_record_id?: string | null;
  target_index?: number | null;
}

export interface LedgerConsistencyProofInput {
  old_leaves: LedgerInclusionLeafInput[];
  new_leaves: LedgerInclusionLeafInput[];
}

export interface TenantIsolationSnapshotInput {
  tenant_id: string;
  record_hashes: string[];
}

export interface MultiCustomerIsolationProofInput {
  tenant_snapshots: TenantIsolationSnapshotInput[];
  namespace?: string;
}

export interface RuntimeReceiptBatchInput {
  records: JsonObject[];
  batch_id?: string | null;
  max_batch_size?: number;
  require_single_tenant?: boolean;
}

export const AEF_SPEC_VERSION: AefSpecVersion;
export const RESERVED_KINDS: ReadonlySet<AefReservedKind>;

export class AxiomValidationError extends Error {
  constructor(message: string);
}

export class AxiomHttpError extends Error {
  status: number | null;
  body: unknown;
  constructor(message: string, options?: { status?: number | null; body?: unknown });
}

export class AxiomClient {
  constructor(options: AxiomClientOptions);
  request(path: string, options?: AxiomRequestOptions): Promise<unknown>;
  getStandalonePublicApi(): Promise<unknown>;
  getStandaloneBillingTiers(): Promise<unknown>;
  getStandaloneOnboarding(options?: { planId?: string | null }): Promise<unknown>;
  buildInclusionProof(payload: LedgerInclusionProofInput): Promise<unknown>;
  verifyInclusionProof(proof: JsonObject): Promise<unknown>;
  buildConsistencyProof(payload: LedgerConsistencyProofInput): Promise<unknown>;
  verifyConsistencyProof(proof: JsonObject): Promise<unknown>;
  buildIsolationProof(payload: MultiCustomerIsolationProofInput): Promise<unknown>;
  verifyIsolationProof(proof: JsonObject): Promise<unknown>;
  summarizeRuntimeReceiptBatch(payload: RuntimeReceiptBatchInput): Promise<unknown>;
}

export function normalizeCreatedAt(value: string): string;
export function canonicalBody(input: CanonicalBodyInput): string;
export function computeHash(input: ComputeHashInput): string;
export function validateKind(kind: string): void;
export function createRecord(input: CreateRecordInput): AefRecord;
export function recordToJson(record: unknown): string;
export function recordFromJson(value: string | Uint8Array): AefRecord;
export function validateRecord(record: unknown): AefRecord;
export function verifyChain(records: readonly unknown[]): VerifyChainResult;
