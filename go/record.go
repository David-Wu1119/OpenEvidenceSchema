package axiom

import (
	"bytes"
	"crypto/rand"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"math"
	"regexp"
	"sort"
	"strings"
	"time"
)

const AEFSpecVersion = "1.0"

var reservedKinds = map[string]struct{}{
	"model.proposed": {}, "model.validated": {}, "model.approved": {}, "model.deployed": {}, "model.retired": {},
	"run.created": {}, "run.completed": {}, "evidence.pack_exported": {}, "evidence.pack_imported": {},
	"incident.opened": {}, "incident.closed": {}, "vendor.intake": {}, "waiver.granted": {}, "governance.approval": {},
	"agent.action": {}, "policy.enforced": {},
}

var customKindRE = regexp.MustCompile(`^x-[a-z0-9-]+\.[a-z][a-z0-9_]*$`)
var hex64RE = regexp.MustCompile(`^[0-9a-f]{64}$`)

type Record struct {
	AEFVersion         string         `json:"aef_version"`
	RecordID           string         `json:"record_id"`
	Kind               string         `json:"kind"`
	SubjectID          string         `json:"subject_id"`
	SubjectType        string         `json:"subject_type"`
	Payload            map[string]any `json:"payload"`
	CreatedAt          string         `json:"created_at"`
	PreviousHash       *string        `json:"previous_hash"`
	Hash               string         `json:"hash"`
	Signature          *string        `json:"signature"`
	SignatureAlgorithm *string        `json:"signature_algorithm"`
	LedgerID           *string        `json:"ledger_id"`
}

type CreateRecordInput struct {
	Kind         string
	SubjectID    string
	SubjectType  string
	Payload      map[string]any
	PreviousHash *string
	CreatedAt    string
	RecordID     string
	LedgerID     *string
}

type VerifyChainError struct {
	Index    int    `json:"index"`
	RecordID string `json:"record_id,omitempty"`
	Reason   string `json:"reason"`
}

type VerifyChainResult struct {
	OK     bool               `json:"ok"`
	Errors []VerifyChainError `json:"errors"`
}

func ValidateKind(kind string) error {
	if kind == "" || len(kind) > 128 {
		return errors.New("kind must be 1..128 characters")
	}
	if _, ok := reservedKinds[kind]; ok || customKindRE.MatchString(kind) {
		return nil
	}
	return errors.New("kind must be a reserved AEF kind or x-{org}.{name}")
}

func NormalizeCreatedAt(value string) (string, error) {
	if value == "" {
		return "", errors.New("created_at is required")
	}
	if strings.HasSuffix(value, "Z") {
		parsed, err := time.Parse(time.RFC3339, value)
		if err != nil {
			return "", fmt.Errorf("created_at must be RFC3339: %w", err)
		}
		if parsed.Location() != time.UTC {
			return "", errors.New("created_at must be UTC")
		}
		return strings.TrimSuffix(value, "Z") + "+00:00", nil
	}
	if !strings.HasSuffix(value, "+00:00") {
		return "", errors.New("created_at must be UTC with Z or +00:00")
	}
	if _, err := time.Parse(time.RFC3339, strings.Replace(value, "+00:00", "Z", 1)); err != nil {
		return "", fmt.Errorf("created_at must be RFC3339: %w", err)
	}
	return value, nil
}

func CanonicalJSON(value any) (string, error) {
	switch typed := value.(type) {
	case nil:
		return "null", nil
	case string:
		encoded, _ := json.Marshal(typed)
		return string(encoded), nil
	case bool:
		if typed { return "true", nil }
		return "false", nil
	case int, int8, int16, int32, int64, uint, uint8, uint16, uint32, uint64, json.Number:
		encoded, err := json.Marshal(typed)
		return string(encoded), err
	case float32:
		if math.IsInf(float64(typed), 0) || math.IsNaN(float64(typed)) { return "", errors.New("non-finite number") }
		encoded, err := json.Marshal(typed)
		return string(encoded), err
	case float64:
		if math.IsInf(typed, 0) || math.IsNaN(typed) { return "", errors.New("non-finite number") }
		encoded, err := json.Marshal(typed)
		return string(encoded), err
	case []any:
		parts := make([]string, 0, len(typed))
		for _, entry := range typed {
			encoded, err := CanonicalJSON(entry)
			if err != nil { return "", err }
			parts = append(parts, encoded)
		}
		return "[" + strings.Join(parts, ",") + "]", nil
	case map[string]any:
		keys := make([]string, 0, len(typed))
		for key := range typed { keys = append(keys, key) }
		sort.Strings(keys)
		parts := make([]string, 0, len(keys))
		for _, key := range keys {
			encodedKey, _ := json.Marshal(key)
			encodedValue, err := CanonicalJSON(typed[key])
			if err != nil { return "", err }
			parts = append(parts, string(encodedKey)+":"+encodedValue)
		}
		return "{" + strings.Join(parts, ",") + "}", nil
	default:
		return "", fmt.Errorf("unsupported JSON value type %T", value)
	}
}

func ComputeHash(kind, subjectID, subjectType string, payload map[string]any, createdAt string, previousHash *string) (string, error) {
	body, err := canonicalBody(kind, subjectID, subjectType, payload, createdAt, previousHash)
	if err != nil { return "", err }
	digest := sha256.Sum256([]byte(body))
	return hex.EncodeToString(digest[:]), nil
}

func canonicalBody(kind, subjectID, subjectType string, payload map[string]any, createdAt string, previousHash *string) (string, error) {
	if err := ValidateKind(kind); err != nil { return "", err }
	if subjectID == "" || len(subjectID) > 255 { return "", errors.New("subject_id must be 1..255 characters") }
	if subjectType == "" || len(subjectType) > 50 { return "", errors.New("subject_type must be 1..50 characters") }
	if payload == nil { return "", errors.New("payload is required") }
	normalizedCreatedAt, err := NormalizeCreatedAt(createdAt)
	if err != nil { return "", err }
	if previousHash != nil && !hex64RE.MatchString(*previousHash) { return "", errors.New("previous_hash must be lowercase sha256 hex or nil") }
	var previous any
	if previousHash != nil { previous = *previousHash }
	return CanonicalJSON(map[string]any{"created_at": normalizedCreatedAt, "kind": kind, "payload": payload, "previous_hash": previous, "subject_id": subjectID, "subject_type": subjectType})
}

func CreateRecord(input CreateRecordInput) (Record, error) {
	createdAt := input.CreatedAt
	if createdAt == "" { createdAt = time.Now().UTC().Format(time.RFC3339) }
	normalizedCreatedAt, err := NormalizeCreatedAt(createdAt)
	if err != nil { return Record{}, err }
	recordID := input.RecordID
	if recordID == "" { recordID = uuidV4() }
	hash, err := ComputeHash(input.Kind, input.SubjectID, input.SubjectType, input.Payload, normalizedCreatedAt, input.PreviousHash)
	if err != nil { return Record{}, err }
	record := Record{AEFVersion: AEFSpecVersion, RecordID: recordID, Kind: input.Kind, SubjectID: input.SubjectID, SubjectType: input.SubjectType, Payload: input.Payload, CreatedAt: normalizedCreatedAt, PreviousHash: input.PreviousHash, Hash: hash, LedgerID: input.LedgerID}
	return ValidateRecord(record)
}

func ValidateRecord(record Record) (Record, error) {
	if record.AEFVersion != AEFSpecVersion { return Record{}, fmt.Errorf("unsupported AEF version: %s", record.AEFVersion) }
	if record.RecordID == "" { return Record{}, errors.New("record_id is required") }
	if _, err := NormalizeCreatedAt(record.CreatedAt); err != nil { return Record{}, err }
	if !hex64RE.MatchString(record.Hash) { return Record{}, errors.New("hash must be lowercase sha256 hex") }
	expected, err := ComputeHash(record.Kind, record.SubjectID, record.SubjectType, record.Payload, record.CreatedAt, record.PreviousHash)
	if err != nil { return Record{}, err }
	if record.Hash != expected { return Record{}, errors.New("hash_mismatch") }
	return record, nil
}

func RecordToJSON(record Record) (string, error) {
	valid, err := ValidateRecord(record)
	if err != nil { return "", err }
	data, err := json.Marshal(valid)
	if err != nil { return "", err }
	var decoded map[string]any
	if err := json.Unmarshal(data, &decoded); err != nil { return "", err }
	return CanonicalJSON(decoded)
}

func RecordFromJSON(encoded []byte) (Record, error) {
	decoder := json.NewDecoder(bytes.NewReader(encoded))
	decoder.UseNumber()
	var record Record
	if err := decoder.Decode(&record); err != nil { return Record{}, err }
	return ValidateRecord(record)
}

func VerifyChain(records []Record) VerifyChainResult {
	result := VerifyChainResult{OK: true, Errors: []VerifyChainError{}}
	var previousHash *string
	for index, record := range records {
		valid, err := ValidateRecord(record)
		if err != nil {
			result.OK = false
			result.Errors = append(result.Errors, VerifyChainError{Index: index, RecordID: record.RecordID, Reason: "invalid_record:" + err.Error()})
			previousHash = nil
			continue
		}
		if (valid.PreviousHash == nil) != (previousHash == nil) || (valid.PreviousHash != nil && previousHash != nil && *valid.PreviousHash != *previousHash) {
			result.OK = false
			result.Errors = append(result.Errors, VerifyChainError{Index: index, RecordID: valid.RecordID, Reason: "broken_previous_hash_link"})
		}
		previousHash = &valid.Hash
	}
	return result
}

func uuidV4() string {
	buf := make([]byte, 16)
	if _, err := rand.Read(buf); err != nil { panic(err) }
	buf[6] = (buf[6] & 0x0f) | 0x40
	buf[8] = (buf[8] & 0x3f) | 0x80
	return fmt.Sprintf("%08x-%04x-%04x-%04x-%012x", buf[0:4], buf[4:6], buf[6:8], buf[8:10], buf[10:])
}
