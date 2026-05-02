const RESERVED_KINDS = [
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
]

const STORAGE_KEY = "axiom.playground.chain.v1"
const QUOTA_KEY = "axiom.playground.quota.v1"
const MONTHLY_LIMIT = 1000

const elements = {
  kind: document.querySelector("#kind"),
  subjectId: document.querySelector("#subject-id"),
  subjectType: document.querySelector("#subject-type"),
  payload: document.querySelector("#payload"),
  appendButton: document.querySelector("#append-button"),
  verifyButton: document.querySelector("#verify-button"),
  exportButton: document.querySelector("#export-button"),
  resetButton: document.querySelector("#reset-button"),
  recordCount: document.querySelector("#record-count"),
  quotaCount: document.querySelector("#quota-count"),
  verifyStatus: document.querySelector("#verify-status"),
  message: document.querySelector("#message"),
  ledger: document.querySelector("#ledger"),
}

function monthKey() {
  const now = new Date()
  return `${now.getUTCFullYear()}-${String(now.getUTCMonth() + 1).padStart(2, "0")}`
}

function loadQuotaState() {
  try {
    const parsed = JSON.parse(localStorage.getItem(QUOTA_KEY) || "{}")
    const currentMonth = monthKey()
    if (parsed.month !== currentMonth || typeof parsed.count !== "number") {
      return { month: currentMonth, count: 0 }
    }
    return { month: currentMonth, count: parsed.count }
  } catch {
    return { month: monthKey(), count: 0 }
  }
}

function saveQuotaState(state) {
  localStorage.setItem(QUOTA_KEY, JSON.stringify(state))
}

function loadLedger() {
  try {
    const parsed = JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]")
    return Array.isArray(parsed) ? parsed : []
  } catch {
    return []
  }
}

function saveLedger(records) {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(records))
}

function sortValue(value) {
  if (Array.isArray(value)) {
    return value.map(sortValue)
  }
  if (value && typeof value === "object") {
    return Object.keys(value)
      .sort()
      .reduce((accumulator, key) => {
        accumulator[key] = sortValue(value[key])
        return accumulator
      }, {})
  }
  return value
}

function canonicalBody(record) {
  const body = {
    kind: record.kind,
    subject_id: record.subject_id,
    subject_type: record.subject_type,
    payload: sortValue(record.payload),
    created_at: record.created_at,
    previous_hash: record.previous_hash,
  }
  return JSON.stringify(sortValue(body))
}

async function sha256Hex(input) {
  const bytes = new TextEncoder().encode(input)
  const digest = await crypto.subtle.digest("SHA-256", bytes)
  return Array.from(new Uint8Array(digest)).map((value) => value.toString(16).padStart(2, "0")).join("")
}

function setMessage(kind, text) {
  elements.message.className = `notice ${kind}`
  elements.message.textContent = text
}

function setVerifyStatus(text) {
  elements.verifyStatus.textContent = text
}

function download(filename, content, mimeType) {
  const blob = new Blob([content], { type: mimeType })
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement("a")
  anchor.href = url
  anchor.download = filename
  anchor.rel = "noopener"
  document.body.appendChild(anchor)
  anchor.click()
  anchor.remove()
  URL.revokeObjectURL(url)
}

function nowRfc3339() {
  return new Date().toISOString().replace(".000Z", "Z")
}

function renderLedger(records, verification = { ok: false, errors: [] }) {
  elements.recordCount.textContent = String(records.length)
  const quotaState = loadQuotaState()
  elements.quotaCount.textContent = `${quotaState.count} / ${MONTHLY_LIMIT}`
  elements.ledger.innerHTML = ""

  if (records.length === 0) {
    const empty = document.createElement("div")
    empty.className = "notice info"
    empty.textContent = "No records yet. Append a record to create the first genesis entry."
    elements.ledger.appendChild(empty)
    return
  }

  records.forEach((record, index) => {
    const card = document.createElement("article")
    card.className = "record"
    const error = verification.errors.find((item) => item.record_index === index)
    card.innerHTML = `
      <div class="record-top">
        <div>
          <div class="record-kind">${record.kind}</div>
          <div class="record-meta">${record.subject_type} · ${record.subject_id}</div>
        </div>
        <div class="record-meta">#${index + 1}</div>
      </div>
      <div class="record-meta">record_id <span class="mono">${record.record_id}</span></div>
      <div class="record-meta">created_at <span class="mono">${record.created_at}</span></div>
      <div class="record-meta">hash <span class="mono">${record.hash}</span></div>
      <div class="record-meta">previous_hash <span class="mono">${record.previous_hash || "null"}</span></div>
      <pre>${JSON.stringify(record.payload, null, 2)}</pre>
      ${error ? `<div class="notice error">${error.reason}</div>` : ""}
    `
    elements.ledger.appendChild(card)
  })
}

async function verifyChain(records) {
  const errors = []
  for (let index = 0; index < records.length; index += 1) {
    const record = records[index]
    const expectedHash = await sha256Hex(canonicalBody(record))
    if (expectedHash !== record.hash) {
      errors.push({ record_index: index, record_id: record.record_id, reason: "hash mismatch" })
    }
    const expectedPrevious = index === 0 ? null : records[index - 1].hash
    if ((record.previous_hash || null) !== expectedPrevious) {
      errors.push({ record_index: index, record_id: record.record_id, reason: "previous_hash mismatch" })
    }
  }
  return { ok: errors.length === 0, errors }
}

async function appendRecord() {
  const quotaState = loadQuotaState()
  if (quotaState.count >= MONTHLY_LIMIT) {
    setMessage("warning", "Anonymous playground quota reached for this browser month. Reset next month or export the ledger and continue with the SDK.")
    return
  }

  let payload
  try {
    payload = JSON.parse(elements.payload.value)
  } catch (error) {
    setMessage("error", `Payload must be valid JSON: ${error.message}`)
    return
  }
  if (!payload || typeof payload !== "object" || Array.isArray(payload)) {
    setMessage("error", "Payload must be a JSON object.")
    return
  }

  const subjectId = elements.subjectId.value.trim()
  const subjectType = elements.subjectType.value.trim()
  if (!subjectId || !subjectType) {
    setMessage("error", "Subject id and subject type are required.")
    return
  }

  const ledger = loadLedger()
  const previousHash = ledger.length === 0 ? null : ledger[ledger.length - 1].hash
  const record = {
    aef_version: "1.0",
    record_id: crypto.randomUUID(),
    kind: elements.kind.value,
    subject_id: subjectId,
    subject_type: subjectType,
    payload,
    created_at: nowRfc3339(),
    previous_hash: previousHash,
  }
  record.hash = await sha256Hex(canonicalBody(record))
  ledger.push(record)
  saveLedger(ledger)
  saveQuotaState({ month: quotaState.month, count: quotaState.count + 1 })

  const verification = await verifyChain(ledger)
  renderLedger(ledger, verification)
  if (verification.ok) {
    setVerifyStatus("Verified")
    setMessage("success", "Record appended and chain verified locally.")
  } else {
    setVerifyStatus("Verification failed")
    setMessage("error", "Record appended, but local verification found a chain defect. Export the ledger before resetting.")
  }
}

async function verifyCurrentLedger() {
  const ledger = loadLedger()
  const verification = await verifyChain(ledger)
  renderLedger(ledger, verification)
  if (verification.ok) {
    setVerifyStatus("Verified")
    setMessage("success", ledger.length === 0 ? "Empty ledger verified." : "Ledger verified. Every hash and previous-hash link is intact.")
  } else {
    setVerifyStatus("Verification failed")
    setMessage("error", `${verification.errors.length} verification issue(s) found in the current ledger.`)
  }
}

function exportLedger() {
  const ledger = loadLedger()
  download("axiom-playground-records.json", JSON.stringify(ledger, null, 2), "application/json")
  setMessage("info", "Ledger exported as JSON. You can verify it with the Python SDK CLI.")
}

function resetLedger() {
  localStorage.removeItem(STORAGE_KEY)
  renderLedger([])
  setVerifyStatus("Unverified")
  setMessage("info", "Ledger reset. Monthly anonymous quota usage is preserved.")
}

function bootstrap() {
  RESERVED_KINDS.forEach((kind) => {
    const option = document.createElement("option")
    option.value = kind
    option.textContent = kind
    elements.kind.appendChild(option)
  })
  elements.kind.value = "model.proposed"

  elements.appendButton.addEventListener("click", () => {
    void appendRecord()
  })
  elements.verifyButton.addEventListener("click", () => {
    void verifyCurrentLedger()
  })
  elements.exportButton.addEventListener("click", exportLedger)
  elements.resetButton.addEventListener("click", resetLedger)

  const ledger = loadLedger()
  void verifyChain(ledger).then((verification) => {
    renderLedger(ledger, verification)
    if (verification.ok && ledger.length > 0) {
      setVerifyStatus("Verified")
      setMessage("success", "Loaded the existing browser-local ledger and verified the chain.")
    }
  })
}

bootstrap()
