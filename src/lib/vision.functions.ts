import { createServerFn } from "@tanstack/react-start";
import { z } from "zod";

const Input = z.object({
  imageDataUrl: z.string().min(20),
  mode: z.enum(["scene", "ocr", "ask"]),
  question: z.string().max(300).optional(),
});

const BACKEND_URL = (process.env["EYESPY_BACKEND_URL"] || "http://127.0.0.1:5000").replace(
  /\/+$/,
  "",
);

const ENDPOINTS = {
  scene: "/api/describe",
  ocr: "/api/ocr",
  ask: "/api/ask",
} as const;

export const analyzeImage = createServerFn({ method: "POST" })
  .validator((data: unknown) => Input.parse(data))
  .handler(async ({ data }) => {
    const question = data.question?.trim();
    if (data.mode === "ask" && !question) {
      throw new Error("I didn't hear a question. Please try again.");
    }

    const body: { image: string; question?: string } = { image: data.imageDataUrl };
    if (data.mode === "ask" && question) body.question = question;

    let response: Response;
    try {
      response = await fetch(`${BACKEND_URL}${ENDPOINTS[data.mode]}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
        signal: AbortSignal.timeout(75_000),
      });
    } catch (e) {
      if (e instanceof Error && (e.name === "TimeoutError" || e.name === "AbortError")) {
        throw new Error("The vision service took too long. Please try again.");
      }
      throw new Error(
        "Can't reach the EYESPY vision service. Make sure the Python backend is running.",
      );
    }

    let result: { text?: string; error?: string } = {};
    try {
      result = (await response.json()) as typeof result;
    } catch {
      // Non-JSON body; handled below.
    }

    if (!response.ok || result.error) {
      throw new Error(result.error || `Vision service error (${response.status}).`);
    }

    const text = result.text?.trim();
    if (!text) throw new Error("No description returned.");

    return { text };
  });
