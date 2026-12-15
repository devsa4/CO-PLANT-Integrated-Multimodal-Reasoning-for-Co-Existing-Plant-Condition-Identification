const storageKey = 'cplant.field-journal.v1'

export function readFieldJournal() {
  try {
    const records = JSON.parse(localStorage.getItem(storageKey) || '[]')
    return Array.isArray(records) ? records : []
  } catch {
    return []
  }
}

export function saveFieldJournalEntry(entry) {
  const record = {
    id: globalThis.crypto?.randomUUID?.() || `${Date.now()}-${Math.random().toString(36).slice(2)}`,
    createdAt: new Date().toISOString(),
    ...entry,
  }
  const records = [record, ...readFieldJournal()].slice(0, 100)
  localStorage.setItem(storageKey, JSON.stringify(records))
  return record
}

export function updateFieldJournalEntry(id, updates) {
  const records = readFieldJournal()
  const index = records.findIndex(record => record.id === id)
  if (index < 0) return null
  records[index] = { ...records[index], ...updates }
  localStorage.setItem(storageKey, JSON.stringify(records))
  return records[index]
}
