/**
 * Browser Web Speech API (SpeechRecognition) — feature detection only.
 * Chrome/Edge: typically uses the browser vendor's cloud recognition service.
 * Does not call this app's backend.
 */

export function getSpeechRecognitionConstructor() {
  if (typeof window === "undefined") return null;
  return window.SpeechRecognition || window.webkitSpeechRecognition || null;
}

export function isSpeechRecognitionSupported() {
  return Boolean(getSpeechRecognitionConstructor());
}
