export const formatDate = (iso) =>
  iso ? new Date(iso).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' }) : 'Unknown date'

export const formatDuration = (seconds) => {
  const s = Math.max(0, Math.round(seconds || 0))
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
}

export const formatSize = (bytes) =>
  bytes < 1024 * 1024 ? `${Math.max(1, Math.round(bytes / 1024))} KB` : `${(bytes / 1024 / 1024).toFixed(1)} MB`

export const plural = (count, word) => `${count} ${word}${count === 1 ? '' : 's'}`

export const signed = (n) => (n > 0 ? `+${n}` : n < 0 ? `−${Math.abs(n)}` : '0')

export const CATEGORY_LABELS = {
  technical: 'Technical', hr: 'HR', behavioral: 'Behavioral', coding: 'Coding', system_design: 'System design',
}
export const DIFFICULTY_LABELS = { easy: 'Easy', medium: 'Medium', hard: 'Hard' }
export const LEVEL_LABELS = { entry: 'Entry level', mid: 'Mid level', senior: 'Senior' }

/** Score bands, shared by every score in the product. */
export const scoreTone = (score) =>
  score == null ? 'neutral' : score >= 75 ? 'good' : score >= 50 ? 'warn' : 'bad'
export const scoreLabel = (score) =>
  ({ good: 'Strong', warn: 'Developing', bad: 'Needs work', neutral: 'Not scored' })[scoreTone(score)]

export const PROVIDER_LABELS = { gemini: 'Google Gemini', openai: 'OpenAI', claude: 'Anthropic Claude' }
export const providerLabel = (name) => PROVIDER_LABELS[name] || 'AI'
export const MODE_LABELS = { ai: 'AI interviews', bank: 'Question bank' }

/** A small dollar amount. Never shows a real cost as zero. */
export const formatCost = (usd) => (usd === 0 ? '$0.00' : usd < 0.01 ? 'under $0.01' : `$${usd.toFixed(2)}`)

export const ANSWER_TIPS = {
  behavioral: 'Tell one real story: the situation, your task, what you did and what came of it.',
  hr: 'Answer directly, then support it with a specific example.',
  coding: 'Explain your approach, its complexity and the edge cases. Code is optional.',
  system_design: 'Start with requirements and scale, then components, then trade-offs.',
  technical: 'State the main idea first, then explain it with an example.',
}
