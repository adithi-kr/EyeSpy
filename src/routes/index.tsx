import { createFileRoute } from "@tanstack/react-router";
import { useServerFn } from "@tanstack/react-start";
import { useCallback, useEffect, useRef, useState } from "react";
import { Camera, ScanText, Mic, Square, Volume2 } from "lucide-react";
import { analyzeImage } from "@/lib/vision.functions";
import { createRecognizer, speak, stopSpeaking } from "@/lib/speech";

export const Route = createFileRoute("/")({
  head: () => ({
    meta: [
      { title: "EyeSpeak — Talking Camera for Blind & Low Vision Users" },
      {
        name: "description",
        content:
          "Point your camera and hear what's in front of you. EyeSpeak describes scenes, reads signs and documents aloud, and answers spoken questions.",
      },
      { property: "og:title", content: "EyeSpeak — Talking Camera for Blind & Low Vision Users" },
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
    navigator.mediaDevices
      ?.getUserMedia({ video: { facingMode: { ideal: "environment" } }, audio: false })
      .then((s) => {
        stream = s;
        if (videoRef.current) {
          videoRef.current.srcObject = s;
          void videoRef.current.play();
        }
      })
      .catch(() => setCameraError("Camera access is blocked. Allow camera permission and reload."));
    return () => stream?.getTracks().forEach((t) => t.stop());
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
        const msg = "Camera is not ready yet.";
        setError(msg);
        speak(msg);
        return;
      }
      setBusy(mode);
      setAnswer("");
      speak(mode === "ocr" ? "Reading text." : "One moment.");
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
    [analyze, capture],
  );

  const ask = useCallback(() => {
    const rec = createRecognizer();
    if (!rec) {
      const msg = "Voice input is not supported in this browser. Use the describe button instead.";
      setError(msg);
      speak(msg);
      return;
    }
    stopSpeaking();
    setHeard("");
    setListening(true);
    rec.onresult = (e) => {
      const transcript = e.results[0]?.[0]?.transcript ?? "";
      setHeard(transcript);
      void run("ask", transcript);
    };
    rec.onerror = () => setError("Didn't catch that. Try again.");
    rec.onend = () => setListening(false);
    rec.start();
  }, [run]);

  return (
    <main className="min-h-screen bg-background px-5 pb-10 pt-8 text-foreground">
      <div className="mx-auto flex max-w-xl flex-col gap-6">
        <header className="text-center">
          <h1 className="text-4xl font-black tracking-tight">EyeSpeak</h1>
          <p className="mt-2 text-lg text-muted-foreground">
            Point your camera. Tap a button. Hear what's there.
          </p>
        </header>

        <div
          className="relative overflow-hidden rounded-3xl border-4 border-border bg-card"
          aria-hidden="true"
        >
          <video
            ref={videoRef}
            playsInline
            muted
            className="aspect-[3/4] w-full object-cover"
          />
          {cameraError && (
            <p className="absolute inset-0 flex items-center justify-center p-6 text-center text-lg font-semibold">
              {cameraError}
            </p>
          )}
          {busy && (
            <div className="absolute inset-x-0 bottom-0 bg-primary px-4 py-3 text-center text-lg font-bold text-primary-foreground">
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
            label="Read the text aloud"
            icon={<ScanText className="size-9" aria-hidden="true" />}
          />
          <BigButton
            onClick={ask}
            disabled={busy !== null}
            variant="accent"
            label={listening ? "Listening… speak now" : "Ask a question by voice"}
            icon={<Mic className="size-9" aria-hidden="true" />}
          />
        </div>

        <section aria-live="assertive" className="min-h-24 rounded-3xl border-4 border-border bg-card p-5">
          <h2 className="sr-only">Result</h2>
          {heard && (
            <p className="mb-2 text-base font-semibold text-muted-foreground">You asked: “{heard}”</p>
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
            onClick={() => answer && speak(answer)}
            className="inline-flex items-center justify-center gap-2 rounded-2xl border-4 border-border bg-secondary px-4 py-4 text-lg font-bold text-secondary-foreground"
          >
            <Volume2 className="size-6" aria-hidden="true" /> Repeat
          </button>
          <button
            type="button"
            onClick={stopSpeaking}
            className="inline-flex items-center justify-center gap-2 rounded-2xl border-4 border-border bg-secondary px-4 py-4 text-lg font-bold text-secondary-foreground"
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
  variant?: "primary" | "accent";
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      className={`flex min-h-24 w-full items-center gap-5 rounded-3xl px-6 py-6 text-left text-2xl font-black tracking-tight transition-transform active:scale-[0.98] disabled:opacity-50 ${
        variant === "accent"
          ? "bg-accent text-accent-foreground"
          : "bg-primary text-primary-foreground"
      }`}
    >
      {icon}
      <span>{label}</span>
    </button>
  );
}
