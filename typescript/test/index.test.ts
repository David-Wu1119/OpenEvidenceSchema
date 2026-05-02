import assert from "node:assert/strict";
import { test } from "node:test";
import { createRecord, recordFromJson, recordToJson, verifyChain } from "../src/index.js";

test("creates deterministic AEF records and verifies a chain", () => {
  const first = createRecord({
    kind: "model.deployed",
    subjectId: "model-123",
    subjectType: "model",
    payload: { environment: "prod", traffic_pct: 10 },
    previousHash: null,
    createdAt: "2026-04-29T12:00:00Z",
    recordId: "11111111-1111-4111-8111-111111111111",
  });
  const second = createRecord({
    kind: "model.deployed",
    subjectId: "model-123",
    subjectType: "model",
    payload: { environment: "prod", traffic_pct: 100 },
    previousHash: first.hash,
    createdAt: "2026-04-29T12:01:00Z",
    recordId: "22222222-2222-4222-8222-222222222222",
  });

  assert.equal(first.created_at, "2026-04-29T12:00:00+00:00");
  assert.equal(first.hash.length, 64);
  assert.deepEqual(verifyChain([first, second]), { ok: true, errors: [] });
});

test("round-trips canonical record JSON", () => {
  const record = createRecord({
    kind: "x-demo.audit_event",
    subjectId: "custom-subject",
    subjectType: "custom",
    payload: { b: [2, 1], a: { ok: true } },
    previousHash: null,
    createdAt: "2026-04-29T12:00:00Z",
    recordId: "33333333-3333-4333-8333-333333333333",
  });

  assert.deepEqual(recordFromJson(recordToJson(record)), record);
});
