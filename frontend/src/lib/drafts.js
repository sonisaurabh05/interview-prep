/**
 * Unsaved answers, kept for this browser tab so that an expired session, the Back button or
 * a reload cannot lose them. Keyed by user, so nobody else is shown them.
 */
const PREFIX = 'draft:'
const keyFor = (userId, interviewId) => `${PREFIX}${userId}:${interviewId}`

export function readDrafts(userId, interviewId) {
  try {
    const saved = JSON.parse(sessionStorage.getItem(keyFor(userId, interviewId)))
    return saved && typeof saved === 'object' ? saved : {}
  } catch {
    return {}
  }
}

/** Keeps only the answers that differ from what the server has. */
export function writeDrafts(userId, interviewId, drafts, questions) {
  const unsaved = questions.filter((q) => drafts[q.id].trim() !== (q.answer_text || '')).map((q) => [q.id, drafts[q.id]])
  try {
    if (unsaved.length) sessionStorage.setItem(keyFor(userId, interviewId), JSON.stringify(Object.fromEntries(unsaved)))
    else sessionStorage.removeItem(keyFor(userId, interviewId))
  } catch { /* Storage is full or blocked. The answer is still on screen. */ }
}

export function clearDrafts(userId, interviewId) {
  sessionStorage.removeItem(keyFor(userId, interviewId))
}

export function clearAllDrafts() {
  Object.keys(sessionStorage).filter((key) => key.startsWith(PREFIX)).forEach((key) => sessionStorage.removeItem(key))
}
