import { createFileRoute } from "@tanstack/react-router";
import { useServerFn } from "@tanstack/react-start";
import { useCallback, useEffect, useRef, useState } from "react";
import { Camera, Eye, ScanText, Mic, Square, Volume2 } from "lucide-react";
import { analyzeImage } from "@/lib/vision.functions";
import { createRecognizer, speak, stopSpeaking } from "@/lib/speech";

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

type Mode = "scene" | "ocr" | "ask";

function Index() {
  const videoRef = useRef<HTMLVideoElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const analyze = useServerFn(analyzeImage);

  const [cameraError, setCameraError] = useState<string | null>(null);
  const [busy, setBusy] = useState<Mode | null>(null);
  const [listening, setListening] = useState(false);
  const [heard, setHeard] = useState("");
  const [answer, setAnswer] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let stream: MediaStream | null = null;
    let cancelled = false;

    if (!navigator.mediaDevices?.getUserMedia) {
      setCameraError(
        "Camera is unavailable. Open EYESPY over https or on localhost in a supported browser.",
      );
      return;
    }

    navigator.mediaDevices
      .getUserMedia({ video: { facingMode: { ideal: "environment" } }, audio: false })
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
      .catch(() => setCameraError("Camera access is blocked. Allow camera permission and reload."));

    return () => {
      cancelled = true;
      stream?.getTracks().forEach((t) => t.stop());
    };
  }, []);

  const capture = useCallback(() => {
    const video = videoRef.current;
    const canvas = canvasRef.current;
    if (!video || !canvas || !video.videoWidth) return null;
    const w = Math.min(1024, video.videoWidth);
    const scale = w / video.videoWidth;
    canvas.width = w;
    canvas.height = Math.round(video.videoHeight * scale);
    canvas.getContext("2d")?.drawImage(video, 0, 0, canvas.width, canvas.height);
    return canvas.toDataURL("image/jpeg", 0.8);
  }, []);

  const run = useCallback(
    async (mode: Mode, question?: string) => {
      setError(null);
      const imageDataUrl = capture();
      if (!imageDataUrl) {
        const msg = cameraError ?? "Camera is not ready yet.";
        setError(msg);
        speak(msg);
        return;
      }
      setBusy(mode);
      setAnswer("");

      if (mode === "ocr") {
        speak("Reading text.");
      } else if (mode === "scene") {
        speak("One moment.");
      }
      try {
        const { text } = await analyze({ data: { imageDataUrl, mode, question } });
        setAnswer(text);
        speak(text);
      } catch (e) {
        const msg = e instanceof Error ? e.message : "Something went wrong.";
        setError(msg);
        speak(msg);
      } finally {
        setBusy(null);
      }
    },
    [analyze, capture, cameraError],
  );

  const ask = useCallback(() => {
    if (listening || busy !== null) return;

    const rec = createRecognizer();

    if (!rec) {
      const msg = "Voice input is not supported in this browser. Use the describe button instead.";
      setError(msg);
      speak(msg);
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
        setError("I didn't hear a question. Please try again.");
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
        setError("Microphone access is blocked. Please allow microphone access.");
      } else if (e.error !== "aborted") {
        setError("I didn't catch that. Please try again.");
      }
    };

    rec.onend = () => {
      setListening(false);
    };

    try {
      rec.start();
    } catch {
      setListening(false);
      setError("Could not start voice input. Please try again.");
    }
  }, [listening, busy, run]);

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
          <canvas ref={canvasRef} className="hidden" />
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
          aria-live="assertive"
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
            <p className="text-2xl font-semibold leading-snug">{answer}</p>
          ) : (
            <p className="text-xl text-muted-foreground">
              Results appear here and are spoken aloud.
            </p>
          )}
        </section>

        <div className="grid grid-cols-2 gap-4">
          <button
            type="button"
            onClick={() => speak(error ?? answer)}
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
      onClick={onClick}
      disabled={disabled}
      className={`flex min-h-24 w-full items-center gap-5 rounded-3xl px-6 py-6 text-left text-2xl font-black tracking-tight shadow-lg shadow-black/15 ring-1 ring-primary-foreground/15 transition duration-200 hover:-translate-y-0.5 hover:shadow-xl hover:brightness-105 focus-visible:outline-4 focus-visible:outline-offset-4 focus-visible:outline-ring active:scale-[0.98] disabled:opacity-50 ${color}`}
    >
      {icon}
      <span>{label}</span>
    </button>
  );
}
