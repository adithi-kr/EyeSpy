export type Mode = "scene" | "ocr" | "ask";

const ENDPOINTS: Record<Mode, string> = {
  scene: "/api/describe",
  ocr: "/api/ocr",
  ask: "/api/ask",
};

/** Send a camera frame to the EYESPY backend (served from the same origin). */
export async function analyzeImage({
  imageDataUrl,
  mode,
  question,
}: {
  imageDataUrl: string;
  mode: Mode;
  question?: string | undefined;
}): Promise<{ text: string }> {
  const q = question?.trim();
  if (mode === "ask" && !q) throw new Error("I didn't hear a question. Please try again.");

  const body: { image: string; question?: string } = { image: imageDataUrl };
  if (mode === "ask" && q) body.question = q.slice(0, 300);

  let response: Response;
  try {
    response = await fetch(ENDPOINTS[mode], {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      signal: AbortSignal.timeout(90_000),
    });
  } catch (e) {
    if (e instanceof Error && (e.name === "TimeoutError" || e.name === "AbortError")) {
      throw new Error("The vision service took too long. Please try again.");
    }
    throw new Error("Can't reach the EYESPY vision service. Check your connection and try again.");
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
}
