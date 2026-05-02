import assert from "node:assert/strict";
import { test } from "node:test";

import {
  AxiomClient,
  AxiomHttpError,
  AxiomValidationError,
  computeHash,
  createRecord,
  recordFromJson,
  recordToJson,
  verifyChain,
} from "../src/index.mjs";

test("creates deterministic AEF records and verifies a hash chain", () => {
  const first = createRecord({
    kind: "model.deployed",
    subjectId: "model-123",
    subjectType: "model",
    payload: { traffic_pct: 10, environment: "prod" },
    previousHash: null,
    createdAt: "2026-04-29T12:00:00Z",
    recordId: "11111111-1111-4111-8111-111111111111",
  });
  const second = createRecord({
    kind: "model.deployed",
    subjectId: "model-123",
    subjectType: "model",
    payload: { traffic_pct: 100, environment: "prod" },
    previousHash: first.hash,
    createdAt: "2026-04-29T12:01:00+00:00",
    recordId: "22222222-2222-4222-8222-222222222222",
  });

  assert.equal(first.created_at, "2026-04-29T12:00:00+00:00");
  assert.equal(first.hash, "6175b4c1baf2aac2e574bd8b7a896124958e4179f57e3190d3c132f2b74e998f");
  assert.deepEqual(verifyChain([first, second]), { ok: true, errors: [] });
});

test("round-trips records through canonical JSON", () => {
  const record = createRecord({
    kind: "x-demo.audit_event",
    subjectId: "custom-subject",
    subjectType: "custom",
    payload: { b: [2, 1], a: { ok: true } },
    previousHash: null,
    createdAt: "2026-04-29T12:00:00Z",
    recordId: "33333333-3333-4333-8333-333333333333",
  });

  const encoded = recordToJson(record);
  const decoded = recordFromJson(encoded);

  assert.deepEqual(decoded, record);
  assert.equal(encoded, recordToJson(decoded));
});

test("detects tampering and broken previous-hash links", () => {
  const first = createRecord({
    kind: "run.completed",
    subjectId: "run-1",
    subjectType: "run",
    payload: { accuracy: 0.98 },
    previousHash: null,
    createdAt: "2026-04-29T12:00:00Z",
    recordId: "44444444-4444-4444-8444-444444444444",
  });
  const second = createRecord({
    kind: "run.completed",
    subjectId: "run-1",
    subjectType: "run",
    payload: { accuracy: 0.99 },
    previousHash: first.hash,
    createdAt: "2026-04-29T12:01:00Z",
    recordId: "55555555-5555-4555-8555-555555555555",
  });

  const tampered = { ...second, payload: { accuracy: 0.75 } };
  const broken = { ...second, previous_hash: "0".repeat(64) };

  assert.deepEqual(verifyChain([first, tampered]).errors.map((error) => error.reason), ["hash_mismatch"]);
  assert.deepEqual(verifyChain([first, broken]).errors.map((error) => error.reason), [
    "hash_mismatch",
    "broken_previous_hash_link",
  ]);
});

test("fails closed on invalid values", () => {
  assert.throws(
    () =>
      computeHash({
        kind: "not-reserved",
        subjectId: "model-1",
        subjectType: "model",
        payload: {},
        createdAt: "2026-04-29T12:00:00Z",
      }),
    AxiomValidationError,
  );

  assert.throws(
    () =>
      createRecord({
        kind: "model.deployed",
        subjectId: "model-1",
        subjectType: "model",
        payload: { bad: Number.POSITIVE_INFINITY },
        createdAt: "2026-04-29T12:00:00Z",
      }),
    /non-finite number/,
  );

  assert.throws(
    () =>
      createRecord({
        kind: "model.deployed",
        subjectId: "model-1",
        subjectType: "model",
        payload: {},
        createdAt: "2026-04-29T12:00:00-05:00",
      }),
    /UTC/,
  );
});

test("AxiomClient calls standalone contract endpoints with auth and query params", async () => {
  const calls = [];
  const fetchImpl = async (url, init) => {
    calls.push({ url, init });
    return {
      ok: true,
      status: 200,
      headers: new Map([["content-type", "application/json"]]),
      async json() {
        return { ok: true, url };
      },
    };
  };
  const client = new AxiomClient({
    baseUrl: "https://axiom.example/",
    apiKey: "test-token",
    fetchImpl,
  });

  const response = await client.getStandaloneOnboarding({ planId: "team" });

  assert.deepEqual(response, {
    ok: true,
    url: "https://axiom.example/v1/axiom/standalone/onboarding?plan_id=team",
  });
  assert.equal(calls[0].init.method, "GET");
  assert.equal(calls[0].init.headers.Authorization, "Bearer test-token");
  assert.equal(calls[0].init.headers.Accept, "application/json");
});

test("AxiomClient posts proof payloads as JSON", async () => {
  const calls = [];
  const fetchImpl = async (url, init) => {
    calls.push({ url, init });
    return {
      ok: true,
      status: 200,
      headers: new Map([["content-type", "application/json"]]),
      async json() {
        return { proof_id: "proof-1" };
      },
    };
  };
  const client = new AxiomClient({ baseUrl: "https://axiom.example", fetchImpl });
  const payload = {
    leaves: [{ record_id: "record-1", sequence: 0, record_hash: "a".repeat(64) }],
  };

  const response = await client.buildInclusionProof(payload);

  assert.deepEqual(response, { proof_id: "proof-1" });
  assert.equal(calls[0].url, "https://axiom.example/v1/axiom/inclusion-proof");
  assert.equal(calls[0].init.method, "POST");
  assert.equal(calls[0].init.headers["Content-Type"], "application/json");
  assert.deepEqual(JSON.parse(calls[0].init.body), payload);
});

test("AxiomClient surfaces HTTP errors with status and parsed body", async () => {
  const fetchImpl = async () => ({
    ok: false,
    status: 422,
    headers: new Map([["content-type", "application/json"]]),
    async json() {
      return { detail: "bad proof" };
    },
  });
  const client = new AxiomClient({ baseUrl: "https://axiom.example", fetchImpl });

  await assert.rejects(
    () => client.verifyInclusionProof({ invalid: true }),
    (error) => {
      assert.ok(error instanceof AxiomHttpError);
      assert.equal(error.status, 422);
      assert.deepEqual(error.body, { detail: "bad proof" });
      return true;
    },
  );
});

test("AxiomClient validates unsafe configuration and payloads", async () => {
  assert.throws(() => new AxiomClient({ baseUrl: "file:///tmp/axiom" }), /http or https/);
  assert.throws(() => new AxiomClient({ baseUrl: "https://axiom.example", apiKey: " " }), /apiKey/);
  assert.throws(
    () => new AxiomClient({ baseUrl: "https://axiom.example", fetchImpl: async () => {}, timeoutMs: 0 }),
    /timeoutMs/,
  );

  const client = new AxiomClient({
    baseUrl: "https://axiom.example",
    fetchImpl: async () => {
      throw new Error("must not be called");
    },
  });

  await assert.rejects(
    () => client.summarizeRuntimeReceiptBatch({ records: [{ bad: Number.NaN }] }),
    /non-finite number/,
  );
});
