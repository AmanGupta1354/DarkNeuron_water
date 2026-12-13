// The dashboard speaks English or Hindi. Each phrase is written in both, where it is used.
let current = "en";
export const setLanguage = (lang) => { current = lang; };
export const hindi = () => current === "hi";
export const L = (en, hi) => (hindi() ? hi : en);

export const canSpeak = () => "speechSynthesis" in window;

/** Reads the text aloud. Returns false when the device has no voice for the language. */
export function speak(text) {
  const synth = window.speechSynthesis;
  synth.cancel();
  const words = new SpeechSynthesisUtterance(text);
  words.lang = hindi() ? "hi-IN" : "en-IN";
  const voices = synth.getVoices();
  const voice = voices.find((v) => v.lang.replace("_", "-") === words.lang)
    ?? voices.find((v) => v.lang.startsWith(words.lang.slice(0, 2)));
  if (voice) words.voice = voice;
  else if (voices.length && hindi()) return false;
  words.rate = 0.95;
  synth.speak(words);
  return true;
}
