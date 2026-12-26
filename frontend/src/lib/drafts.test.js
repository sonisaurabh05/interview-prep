import { beforeEach, describe, expect, it, vi } from 'vitest'
import { clearAllDrafts, clearDrafts, readDrafts, writeDrafts } from './drafts'

const questions = [{ id: 1, answer_text: 'saved' }, { id: 2, answer_text: null }]

describe('drafts', () => {
  beforeEach(() => {
    const storage = Object.create({
      getItem(k) { return this[k] ?? null }, setItem(k, v) { this[k] = v }, removeItem(k) { delete this[k] },
    })
    vi.stubGlobal('sessionStorage', storage)
  })

  it('keeps only answers that differ from the saved ones', () => {
    writeDrafts(7, 1, { 1: 'saved', 2: 'typing' }, questions)
    expect(readDrafts(7, 1)).toEqual({ 2: 'typing' })
    writeDrafts(7, 1, { 1: 'saved', 2: '' }, questions)
    expect(sessionStorage.getItem('draft:7:1')).toBeNull()
  })

  it('keeps an emptied answer, so that a deletion is not undone', () => {
    writeDrafts(7, 1, { 1: '', 2: '' }, questions)
    expect(readDrafts(7, 1)).toEqual({ 1: '' })
  })

  it('is separate for each user and interview', () => {
    writeDrafts(7, 1, { 1: 'x', 2: '' }, questions)
    expect(readDrafts(8, 1)).toEqual({})
    expect(readDrafts(7, 2)).toEqual({})
    clearDrafts(7, 1)
    expect(readDrafts(7, 1)).toEqual({})
  })

  it('survives damaged or blocked storage', () => {
    sessionStorage.setItem('draft:7:1', '{oops')
    expect(readDrafts(7, 1)).toEqual({})
    vi.stubGlobal('sessionStorage', { getItem() { throw new Error() }, setItem() { throw new Error() }, removeItem() {} })
    expect(readDrafts(7, 1)).toEqual({})
    expect(() => writeDrafts(7, 1, { 1: 'x', 2: '' }, questions)).not.toThrow()
  })

  it('clears every draft on sign-out, and nothing else', () => {
    sessionStorage.setItem('other', '1')
    writeDrafts(7, 1, { 1: 'x', 2: '' }, questions)
    clearAllDrafts()
    expect(Object.keys(sessionStorage)).toEqual(['other'])
  })
})
