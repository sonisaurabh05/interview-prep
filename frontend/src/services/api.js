import { request } from './http'

const post = (path, json, options) => request(path, { method: 'POST', json, ...options })
const patch = (path, json) => request(path, { method: 'PATCH', json })
const remove = (path) => request(path, { method: 'DELETE' })
const formOf = (fields) => {
  const form = new FormData()
  Object.entries(fields).forEach(([key, value]) => form.append(key, value))
  return form
}

// The server gives up on the AI before this, so its explanation arrives first.
const AI = { timeout: 180_000 }

export const authAPI = {
  signup: (data) => post('/auth/signup', data, { auth: false }),
  login: (data) => post('/auth/login', data, { auth: false }),
  me: () => request('/auth/me'),
  logoutAll: () => post('/auth/logout-all'),
}

export const userAPI = {
  update: (changes) => patch('/users/me', changes),
  changePassword: (data) => post('/users/me/password', data),
  settings: () => request('/users/me/settings'),
  updateSettings: (changes) => patch('/users/me/settings', changes),
}

let catalogRequest = null
/** The setup options never change while the page is open, so fetch them once. */
export function getCatalog() {
  catalogRequest ??= request('/catalog', { auth: false }).catch((error) => {
    catalogRequest = null
    throw error
  })
  return catalogRequest
}

export const interviewAPI = {
  create: (data) => post('/interviews', data, AI),
  list: (params = {}) => request(`/interviews?${new URLSearchParams(params)}`),
  get: (id) => request(`/interviews/${id}`),
  remove: (id) => remove(`/interviews/${id}`),
  complete: (id) => post(`/interviews/${id}/complete`, undefined, AI),
  submit: (id, questionId, data) => post(`/interviews/${id}/questions/${questionId}/submit`, data, AI),
  evaluate: (id, questionId) => post(`/interviews/${id}/questions/${questionId}/evaluate`, undefined, AI),
  writeReport: (id) => post(`/interviews/${id}/report`, undefined, AI),
  answer: (id, questionId, data) =>
    request(`/interviews/${id}/questions/${questionId}/answer`, { method: 'PUT', json: data }),
  saveAudio: (id, questionId, file) =>
    request(`/interviews/${id}/questions/${questionId}/audio`, { method: 'PUT', form: formOf({ file }) }),
  audio: (id, questionId) => request(`/interviews/${id}/questions/${questionId}/audio`, { blob: true }),
  removeAudio: (id, questionId) => remove(`/interviews/${id}/questions/${questionId}/audio`),
}

export const analysisAPI = {
  upload: (file, role) => request('/analyses', { method: 'POST', form: formOf({ file, role }) }),
  assess: (id, jobDescription) => post(`/analyses/${id}/assessment`, { job_description: jobDescription }, AI),
  list: () => request('/analyses'),
  get: (id) => request(`/analyses/${id}`),
  setPlanDay: (id, dayIndex, completed) =>
    patch(`/analyses/${id}/plan-progress`, { day_index: dayIndex, completed }),
  report: (id) => request(`/analyses/${id}/report`, { blob: true }),
  remove: (id) => remove(`/analyses/${id}`),
}

export const progressAPI = {
  dashboard: () => request('/dashboard'),
  get: (mode) => request(`/progress${mode ? `?mode=${mode}` : ''}`),
}

export const aiAPI = {
  usage: () => request('/ai/usage'),
}
