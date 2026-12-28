import { createFileRoute } from "@tanstack/react-router";
import { useCallback, useEffect, useRef, useState } from "react";
import { Camera, Eye, ScanText, Mic, Square, Volume2, VolumeX } from "lucide-react";
import { takePhoto } from "@/lib/camera";
import type { Problem } from "@/lib/frame-quality";
import { analyzeImage, type Mode } from "@/lib/vision";
import { createRecognizer, speak as speakAloud, stopSpeaking } from "@/lib/speech";

export const Route = createFileRoute("/")({
  head: () => ({
    meta: [
      { title: "EYESPY — Talking Camera for Blind & Low Vision Users" },
      {
        name: "description",
        content:
          "Point your camera and hear what's in front of you. EYESPY describes scenes, reads signs and documents aloud, and answers spoken questions.",
      },
      { property: "og:title", content: "EYESPY — Talking Camera for Blind & Low Vision Users" },
      {
        property: "og:description",
        content:
          "Describe surroundings, read text aloud, and ask questions by voice — an assistive vision companion in your browser.",
      },
    ],
  }),
  component: Index,
});

const VOICE_KEY = "eyespy-voice";

const ADVICE: Record<Exclude<Problem, null>, string> = {
  blurry: "Hold still.",
  dark: "It's very dark. Turn on a light if you can.",
};
const WARNING: Record<Exclude<Problem, null>, string> = {
  blurry: "The picture may be blurry, so this could be wrong. ",
  dark: "The picture is very dark, so this could be wrong. ",
};

function Index() {
  const videoRef = useRef<HTMLVideoElement>(null);

  const [cameraError, setCameraError] = useState<string | null>(null);
  const [busy, setBusy] = useState<Mode | null>(null);
  const [listening, setListening] = useState(false);
  const [heard, setHeard] = useState("");
  const [answer, setAnswer] = useState("");
  const [error, setError] = useState<string | null>(null);
  // Screen reader users can turn our voice off, so nothing is read twice
  const [voice, setVoice] = useState(true);
  const voiceRef = useRef(true);
  const working = useRef(false);

  useEffect(() => {
    try {
      const on = localStorage.getItem(VOICE_KEY) !== "off";
      voiceRef.current = on;
      setVoice(on);
    } catch {
      // private browsing: keep the default
    }
  }, []);

  const speak = useCallback((text: string) => {
    if (voiceRef.current) speakAloud(text);
  }, []);

  /** Every problem is shown and spoken: a message on screen alone is no help here. */
  const fail = useCallback(
    (message: string) => {
      setError(message);
      speak(message);
    },
    [speak],
  );

  const toggleVoice = () => {
    const on = !voice;
    voiceRef.current = on;
    setVoice(on);
    stopSpeaking();
    if (on) speakAloud("Voice on.");
    try {
      localStorage.setItem(VOICE_KEY, on ? "on" : "off");
    } catch {
      // private browsing: lasts until the page closes
    }
  };

  useEffect(() => {
    let stream: MediaStream | null = null;
    let cancelled = false;

    if (!navigator.mediaDevices?.getUserMedia) {
      const message =
        "Camera is unavailable. Open EYESPY over https or on localhost in a supported browser.";
      setCameraError(message);
      fail(message);
      return;
    }

    navigator.mediaDevices
      .getUserMedia({
        video: {
          facingMode: { ideal: "environment" },
          width: { ideal: 1920 },
          height: { ideal: 1080 },
        },
        audio: false,
      })
      .then((s) => {
        if (cancelled) {
          s.getTracks().forEach((t) => t.stop());
          return;
        }
        stream = s;
        if (videoRef.current) {
          videoRef.current.srcObject = s;
          videoRef.current.play().catch(() => {});
        }
      })
      .catch(() => {
        const message = "Camera access is blocked. Allow camera permission and reload.";
        setCameraError(message);
        fail(message);
      });

    return () => {
      cancelled = true;
      stream?.getTracks().forEach((t) => t.stop());
    };
  }, [fail]);

  const run = useCallback(
    async (mode: Mode, question?: string) => {
      if (working.current) return;
      working.current = true;
      setBusy(mode);
      setError(null);
      setAnswer("");
      try {
        if (mode === "ocr") speak("Reading text.");
        else if (mode === "scene") speak("One moment.");

        const photo =
          videoRef.current &&
          (await takePhoto(videoRef.current, mode === "ocr" ? "text" : "scene", (problem) => {
            if (problem) speak(ADVICE[problem]);
          }));
        if (!photo) {
          fail(cameraError ?? "Camera is not ready yet.");
          return;
        }

        const { text } = await analyzeImage({ imageDataUrl: photo.dataUrl, mode, question });
        const full = (photo.problem ? WARNING[photo.problem] : "") + text;
        setAnswer(full);
        speak(full);
      } catch (e) {
        fail(e instanceof Error ? e.message : "Something went wrong.");
      } finally {
        working.current = false;
        setBusy(null);
      }
    },
    [cameraError, fail, speak],
  );

  const ask = useCallback(() => {
    if (listening || working.current) return;

    const rec = createRecognizer();

    if (!rec) {
      fail("Voice input is not supported in this browser. Use the describe button instead.");
      return;
    }

    stopSpeaking();
    setError(null);
    setHeard("");
    setAnswer("");
    setListening(true);

    rec.onresult = (e) => {
      const transcript = e.results[0]?.[0]?.transcript?.trim() ?? "";

      if (!transcript) {
        fail("I didn't hear a question. Please try again.");
        return;
      }

      setHeard(transcript);

      // Make absolutely sure the browser is not speaking
      // while we process the user's question.
      stopSpeaking();

      void run("ask", transcript);
    };

    rec.onerror = (e) => {
      setListening(false);

      if (e.error === "not-allowed" || e.error === "service-not-allowed") {
        fail("Microphone access is blocked. Please allow microphone access.");
      } else if (e.error !== "aborted") {
        fail("I didn't catch that. Please try again.");
      }
    };

    rec.onend = () => {
      setListening(false);
    };

    try {
      rec.start();
    } catch {
      setListening(false);
      fail("Could not start voice input. Please try again.");
    }
  }, [listening, run, fail]);

  return (
    <main className="min-h-screen bg-[radial-gradient(ellipse_at_top,var(--glow),transparent_55%)] px-5 pb-10 pt-8 text-foreground">
      <div className="mx-auto flex max-w-xl flex-col gap-6">
        <header className="flex flex-col items-center text-center">
          <div className="mb-3 flex size-16 items-center justify-center rounded-2xl bg-gradient-to-br from-primary to-accent text-primary-foreground shadow-lg shadow-black/15 ring-1 ring-primary-foreground/15">
            <Eye className="size-9" aria-hidden="true" strokeWidth={2.5} />
          </div>
          <h1 className="bg-gradient-to-r from-foreground to-[oklch(0.45_0.13_245)] bg-clip-text text-5xl font-black tracking-[0.15em] text-transparent">
            EYESPY
          </h1>
          <p className="mt-2 text-lg text-muted-foreground">
            Point your camera. Tap a button. Hear what's there.
          </p>
        </header>

        <div
          className="relative overflow-hidden rounded-3xl border border-border bg-card shadow-2xl shadow-black/20 ring-1 ring-white/40"
          aria-hidden="true"
        >
          <video
            ref={videoRef}
            playsInline
            muted
            className="aspect-[3/4] w-full bg-muted object-cover"
          />
          {cameraError && (
            <p className="absolute inset-0 flex items-center justify-center p-6 text-center text-lg font-semibold text-white">
              {cameraError}
            </p>
          )}
          {busy && (
            <div className="absolute inset-x-0 bottom-0 animate-pulse bg-gradient-to-r from-primary to-accent px-4 py-3 text-center text-lg font-bold text-primary-foreground">
              Analyzing…
            </div>
          )}
        </div>

        <div className="grid gap-4">
          <BigButton
            onClick={() => run("scene")}
            disabled={busy !== null}
            label="Describe what's in front of me"
            icon={<Camera className="size-9" aria-hidden="true" />}
          />
          <BigButton
            onClick={() => run("ocr")}
            disabled={busy !== null}
            variant="accent"
            label="Read the text aloud"
            icon={<ScanText className="size-9" aria-hidden="true" />}
          />
          <BigButton
            onClick={ask}
            disabled={busy !== null || listening}
            variant="gradient"
            label={listening ? "Listening… speak now" : "Ask a question by voice"}
            icon={<Mic className="size-9" aria-hidden="true" />}
          />
        </div>

        <section
          aria-live={voice ? "off" : "assertive"}
          className="min-h-24 rounded-3xl border border-border bg-card p-5 shadow-xl shadow-black/10 backdrop-blur-md"
        >
          <h2 className="sr-only">Result</h2>
          {heard && (
            <p className="mb-2 text-base font-semibold text-muted-foreground">
              You asked: “{heard}”
            </p>
          )}
          {error ? (
            <p className="text-xl font-bold text-destructive">{error}</p>
          ) : answer ? (
            <p className="whitespace-pre-line text-2xl font-semibold leading-snug">{answer}</p>
          ) : (
            <p className="text-xl text-muted-foreground">
              Results appear here and are spoken aloud.
            </p>
          )}
        </section>

        <div className="grid grid-cols-2 gap-4">
          <button
            type="button"
            onClick={() => speakAloud(error ?? answer)}
            className="inline-flex items-center justify-center gap-2 rounded-2xl border border-border bg-white/45 px-4 py-4 text-lg font-bold text-foreground shadow-md shadow-black/10 backdrop-blur-md transition hover:bg-white/65 focus-visible:outline-4 focus-visible:outline-offset-4 focus-visible:outline-ring active:scale-[0.98]"
          >
            <Volume2 className="size-6" aria-hidden="true" /> Repeat
          </button>
          <button
            type="button"
            onClick={stopSpeaking}
            className="inline-flex items-center justify-center gap-2 rounded-2xl border border-border bg-white/45 px-4 py-4 text-lg font-bold text-foreground shadow-md shadow-black/10 backdrop-blur-md transition hover:bg-white/65 focus-visible:outline-4 focus-visible:outline-offset-4 focus-visible:outline-ring active:scale-[0.98]"
          >
            <Square className="size-6" aria-hidden="true" /> Stop speech
          </button>
          <button
            type="button"
            onClick={toggleVoice}
            aria-pressed={voice}
            className="col-span-2 inline-flex items-center justify-center gap-2 rounded-2xl border border-border bg-white/45 px-4 py-4 text-lg font-bold text-foreground shadow-md shadow-black/10 backdrop-blur-md transition hover:bg-white/65 focus-visible:outline-4 focus-visible:outline-offset-4 focus-visible:outline-ring active:scale-[0.98]"
          >
            {voice ? (
              <Volume2 className="size-6" aria-hidden="true" />
            ) : (
              <VolumeX className="size-6" aria-hidden="true" />
            )}
            {voice ? "EYESPY voice is on" : "EYESPY voice is off"}
          </button>
          <p className="col-span-2 text-center text-base text-muted-foreground">
            Using a screen reader? Turn the voice off so answers aren't read twice.
          </p>
        </div>
      </div>
    </main>
  );
}

function BigButton({
  onClick,
  label,
  icon,
  disabled,
  variant = "primary",
}: {
  onClick: () => void;
  label: string;
  icon: React.ReactNode;
  disabled?: boolean;
  variant?: "primary" | "accent" | "gradient";
}) {
  const color = {
    primary: "bg-primary text-primary-foreground",
    accent: "bg-accent text-accent-foreground",
    gradient: "bg-gradient-to-r from-primary to-accent text-primary-foreground",
  }[variant];
  return (
    <button
      type="button"
      onClick={() => !disabled && onClick()}
      aria-disabled={disabled}
      className={`flex min-h-24 w-full items-center gap-5 rounded-3xl px-6 py-6 text-left text-2xl font-black tracking-tight shadow-lg shadow-black/15 ring-1 ring-primary-foreground/15 transition duration-200 hover:-translate-y-0.5 hover:shadow-xl hover:brightness-105 focus-visible:outline-4 focus-visible:outline-offset-4 focus-visible:outline-ring active:scale-[0.98] aria-disabled:opacity-50 ${color}`}
    >
      {icon}
      <span>{label}</span>
    </button>
  );
}
