import { createServerFn } from "@tanstack/react-start";
import { z } from "zod";

const Input = z.object({
  imageDataUrl: z.string().min(20),
  mode: z.enum(["scene", "ocr", "ask"]),
  question: z.string().max(300).optional(),
});

const BACKEND_URL = "http://localhost:5000";

export const analyzeImage = createServerFn({ method: "POST" })
  .inputValidator((data: unknown) => Input.parse(data))
  .handler(async ({ data }) => {
    const endpoint =
      data.mode === "scene"
        ? "/api/describe"
        : data.mode === "ocr"
          ? "/api/ocr"
          : "/api/ask";

    const body: Record<string, string> = {
      image: data.imageDataUrl,
    };

    if (data.mode === "ask" && data.question?.trim()) {
      body.question = data.question.trim();
    }

    const response = await fetch(`${BACKEND_URL}${endpoint}`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(body),
    });

    if (!response.ok) {
      let message = `Backend request failed (${response.status}).`;

      try {
        const error = await response.json();
        message = error.error || message;
      } catch {
        // Keep the default error message.
      }

      throw new Error(message);
    }

    const result = (await response.json()) as {
      text?: string;
      error?: string;
    };

    if (result.error) {
      throw new Error(result.error);
    }

    if (!result.text?.trim()) {
      throw new Error("No description returned.");
    }

    return {
      text: result.text.trim(),
    };
  });