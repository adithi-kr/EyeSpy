let pending: ReturnType<typeof setTimeout> | null = null;

// Preferred female voices, best first (natural/neural voices before classic ones).
const FEMALE_VOICES = [
  "Microsoft Aria Online (Natural)",
  "Microsoft Jenny Online (Natural)",
  "Google UK English Female",
  "Ava (Premium)",
  "Ava (Enhanced)",
  "Zoe (Premium)",
  "Zoe (Enhanced)",
  "Samantha (Enhanced)",
  "Ava",
  "Zoe",
  "Samantha",
  "Allison",
  "Serena",
  "Karen",
  "Moira",
  "Microsoft Aria",
  "Microsoft Jenny",
  "Microsoft Zira",
  "Google US English",
];

let cachedVoice: SpeechSynthesisVoice | null = null;

function pickVoice(synth: SpeechSynthesis): SpeechSynthesisVoice | null {
  if (cachedVoice) return cachedVoice;
  const voices = synth.getVoices();
  if (!voices.length) return null;
  for (const name of FEMALE_VOICES) {
    const v = voices.find((x) => x.name === name || x.name.startsWith(name));
    if (v) return (cachedVoice = v);
  }
  const female = voices.find((x) => x.lang.startsWith("en") && /female|woman/i.test(x.name));
  return (cachedVoice = female ?? null);
}

if (typeof window !== "undefined" && "speechSynthesis" in window) {
  // Voices load asynchronously in Chrome; warm the cache once they arrive.
  window.speechSynthesis.addEventListener?.("voiceschanged", () => {
    cachedVoice = null;
    pickVoice(window.speechSynthesis);
  });
}

export function speak(text: string) {
  if (typeof window === "undefined" || !("speechSynthesis" in window) || !text) return;
  const synth = window.speechSynthesis;
  if (pending) clearTimeout(pending);
  synth.cancel();
  // Chrome silently drops an utterance queued in the same tick as cancel().
  pending = setTimeout(() => {
    pending = null;
    const u = new SpeechSynthesisUtterance(text);
    const voice = pickVoice(synth);
    if (voice) u.voice = voice;
    u.lang = voice?.lang ?? "en-US";
    // Slightly lower pitch and a touch quicker for a calm, cool delivery.
    u.rate = 1.05;
    u.pitch = 0.95;
    synth.resume();
    synth.speak(u);
  }, 60);
}

export function stopSpeaking() {
  if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
  if (pending) {
    clearTimeout(pending);
    pending = null;
  }
  window.speechSynthesis.cancel();
}

type SpeechRecognitionLike = {
  lang: string;
  interimResults: boolean;
  maxAlternatives: number;
  start: () => void;
  stop: () => void;
  onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: ((e: { error?: string }) => void) | null;
  onend: (() => void) | null;
};

export function createRecognizer(): SpeechRecognitionLike | null {
  if (typeof window === "undefined") return null;
  const w = window as unknown as {
    SpeechRecognition?: new () => SpeechRecognitionLike;
    webkitSpeechRecognition?: new () => SpeechRecognitionLike;
  };
  const Ctor = w.SpeechRecognition ?? w.webkitSpeechRecognition;
  if (!Ctor) return null;
  const r = new Ctor();
  r.lang = "en-US";
  r.interimResults = false;
  r.maxAlternatives = 1;
  return r;
}
