import {
  AxiomClient,
  AxiomValidationError,
  createRecord,
  recordFromJson,
  recordToJson,
  validateKind,
  verifyChain,
  type AefRecord,
  type JsonObject,
  type VerifyChainResult,
} from "@axiom/evidence-sdk";

const fetchImpl: typeof fetch = async () =>
  new Response(JSON.stringify({ ok: true }), {
    status: 200,
    headers: { "content-type": "application/json" },
  });

const client = new AxiomClient({
  baseUrl: "https://axiom.example",
  apiKey: "test-token",
  fetchImpl,
});

const payload: JsonObject = {
  environment: "prod",
  traffic_pct: 100,
  nested: { reviewer: "model-risk", approved: true },
};

const first: AefRecord = createRecord({
  kind: "model.deployed",
  subjectId: "model-123",
  subjectType: "model",
  payload,
  previousHash: null,
  createdAt: "2026-04-29T12:00:00Z",
  recordId: "11111111-1111-4111-8111-111111111111",
  ledgerId: "ledger-prod",
});

const second = createRecord({
  kind: "x-carrier.audit_event",
  subjectId: first.subject_id,
  subjectType: first.subject_type,
  payload: { previous: first.hash, status: "reviewed" },
  previousHash: first.hash,
  createdAt: "2026-04-29T12:01:00+00:00",
});

const encoded: string = recordToJson(second);
const decoded: AefRecord = recordFromJson(new TextEncoder().encode(encoded));
const verification: VerifyChainResult = verifyChain([first, decoded]);
const proofRequest = client.buildInclusionProof({
  leaves: [{ record_id: first.record_id, sequence: 0, record_hash: first.hash, tenant_id: "tenant-alpha" }],
});

validateKind("evidence.pack_exported");

if (!verification.ok) {
  throw new AxiomValidationError(verification.errors[0]?.reason ?? "chain verification failed");
}

void proofRequest;
