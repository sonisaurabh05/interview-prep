/**
 * Voice interfaces. The interview screen depends only on these two objects.
 *
 * textToSpeech works today, using the voices built into the browser.
 * speechToText is NOT implemented. To add it, call a transcription endpoint from
 * `transcribe` and set `isSupported` to true.
 */
const synth = typeof window !== 'undefined' ? window.speechSynthesis : undefined

export const textToSpeech = {
  isSupported: Boolean(synth),
  speak(text, onEnd) {
    synth.cancel()
    const utterance = new SpeechSynthesisUtterance(text)
    utterance.lang = 'en-US'
    utterance.onend = onEnd
    utterance.onerror = onEnd
    synth.speak(utterance)
  },
  stop() { synth?.cancel() },
}

export const speechToText = {
  isSupported: false,
  /** @param {Blob} _audio @returns {Promise<string>} */
  async transcribe(_audio) {
    throw new Error('Speech-to-text has not been implemented')
  },
}
