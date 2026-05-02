package axiom

import "testing"

func TestCreateRecordAndVerifyChain(t *testing.T) {
	first, err := CreateRecord(CreateRecordInput{Kind: "model.deployed", SubjectID: "model-123", SubjectType: "model", Payload: map[string]any{"environment": "prod", "traffic_pct": 10}, CreatedAt: "2026-04-29T12:00:00Z", RecordID: "11111111-1111-4111-8111-111111111111"})
	if err != nil { t.Fatal(err) }
	second, err := CreateRecord(CreateRecordInput{Kind: "model.deployed", SubjectID: "model-123", SubjectType: "model", Payload: map[string]any{"environment": "prod", "traffic_pct": 100}, PreviousHash: &first.Hash, CreatedAt: "2026-04-29T12:01:00Z", RecordID: "22222222-2222-4222-8222-222222222222"})
	if err != nil { t.Fatal(err) }
	if !VerifyChain([]Record{first, second}).OK { t.Fatal("expected valid chain") }
}

func TestRecordRoundTrip(t *testing.T) {
	record, err := CreateRecord(CreateRecordInput{Kind: "x-demo.audit_event", SubjectID: "custom-subject", SubjectType: "custom", Payload: map[string]any{"a": map[string]any{"ok": true}, "b": []any{2, 1}}, CreatedAt: "2026-04-29T12:00:00Z", RecordID: "33333333-3333-4333-8333-333333333333"})
	if err != nil { t.Fatal(err) }
	encoded, err := RecordToJSON(record)
	if err != nil { t.Fatal(err) }
	decoded, err := RecordFromJSON([]byte(encoded))
	if err != nil { t.Fatal(err) }
	if decoded.Hash != record.Hash { t.Fatalf("hash mismatch: %s", decoded.Hash) }
}
