import { describe, expect, it } from 'vitest'
import { formatCost, formatDuration, formatSize, plural, providerLabel, scoreLabel, signed } from './format'

describe('format', () => {
  it('formats durations and sizes', () => {
    expect(formatDuration(65.4)).toBe('1:05')
    expect(formatDuration(null)).toBe('0:00')
    expect(formatSize(10)).toBe('1 KB')
    expect(formatSize(1.5 * 1024 * 1024)).toBe('1.5 MB')
  })
  it('formats counts and changes', () => {
    expect(plural(1, 'day')).toBe('1 day')
    expect(plural(0, 'day')).toBe('0 days')
    expect([signed(4), signed(-4), signed(0)]).toEqual(['+4', '−4', '0'])
  })
  it('never shows a real cost as zero', () => {
    expect([0, 0.0004, 1.236].map(formatCost)).toEqual(['$0.00', 'under $0.01', '$1.24'])
  })
  it('names AI providers', () => {
    expect([providerLabel('gemini'), providerLabel(null)]).toEqual(['Google Gemini', 'AI'])
  })
  it('never shows a missing score as a low one', () => {
    expect([90, 60, 0, null].map(scoreLabel)).toEqual(['Strong', 'Developing', 'Needs work', 'Not scored'])
  })
})
