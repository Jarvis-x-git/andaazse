export type Config = {
  engine: "cpu" | "gpu" | "aws";
  days: number;
  maxBytes: number;
  maxSeconds?: number;
};
export type Summary = {
  id: string;
  title: string;
  cook: string;
  state: "ready" | "queued" | "running" | "failed";
  updated: number;
  phase: string;
  error: string | null;
};
export type Source = {
  start: number;
  end: number;
  quote: string;
  flags: string[];
  matched: boolean;
  matchKind?: "ml" | "bilingual" | "motion" | "timing";
  motion?: boolean;
  caption: string;
  visualNote?: string;
  visualConfidence?: number;
  gestureVisibility?: "visible" | "unclear";
  suggested: number;
  translation?: string;
  gestureEstimate?: string;
  gestureFrames?: { file: string; t: number }[];
  gestureWindow?: { start: number; end: number; peak: number } | null;
  beforeMoment?: number;
  afterMoment?: number;
};
export type Step = {
  instruction: string;
  cue: string;
  source: number | null;
  moment: number;
  checked: boolean;
};
export type Recipe = Summary & {
  method: Config["engine"] | "notes" | "sample";
  ingredients: { name: string; amount: string }[];
  steps: Step[];
  sources: Source[];
  safetyFlags?: string[];
  metrics?: Record<string, number>;
  duration: number;
  frames: number;
  revision: number;
  transcript: { start_s: number; end_s: number; text: string }[];
  checks?: {
    seconds: number;
    ingredient: string;
    screen: string;
    generated: string | null;
    status: string;
  }[];
};

function parseNumToken(token: string): number | null {
  const clean = token.trim();
  const mixed = clean.match(/^(\d+)\s+(\d+)\/(\d+)$/);
  if (mixed) return Number(mixed[1]) + Number(mixed[2]) / Number(mixed[3]);
  const frac = clean.match(/^(\d+)\/(\d+)$/);
  if (frac && Number(frac[2])) return Number(frac[1]) / Number(frac[2]);
  const num = Number(clean);
  return Number.isFinite(num) ? num : null;
}

function formatScaled(val: number): string {
  const rounded = Math.round(val * 100) / 100;
  return Number.isInteger(rounded) ? String(rounded) : String(rounded);
}

export function scaleAmount(amount: string, factor: number): string {
  if (!amount.trim() || factor === 1) return amount;
  const m = amount
    .trim()
    .match(
      /^(\d+\s+\d+\/\d+|\d+\/\d+|\d+(?:\.\d+)?)(?:\s*(?:to|–|-)\s*(\d+\s+\d+\/\d+|\d+\/\d+|\d+(?:\.\d+)?))?\s*(.*)$/,
    );
  if (!m) return amount;
  const n1 = parseNumToken(m[1]);
  if (n1 === null) return amount;
  const scaled1 = formatScaled(n1 * factor);
  if (m[2]) {
    const n2 = parseNumToken(m[2]);
    if (n2 !== null) {
      return `${scaled1}–${formatScaled(n2 * factor)}${m[3] ? " " + m[3] : ""}`;
    }
  }
  return `${scaled1}${m[3] ? " " + m[3] : ""}`;
}
export const stamp = (time: number) =>
  [Math.floor(time / 60), Math.floor(time % 60)]
    .map((n) => String(n).padStart(2, "0"))
    .join(":");
export const message = (err: unknown) =>
  err instanceof Error
    ? err.message
    : "Something went wrong. Please try again.";
export const frame = (id: string, index: number) =>
  "/api/recipes/" +
  id +
  "/media/frame_" +
  String(index).padStart(3, "0") +
  ".jpg";
export const media = (id: string, file: string) =>
  "/api/recipes/" + id + "/media/" + file;
export const endpoint = (id: string) => "/api/recipes/" + id;
export async function api<T>(
  url: string,
  method = "GET",
  body?: FormData | string,
  signal?: AbortSignal,
): Promise<T> {
  const res = await fetch(url, {
    method,
    body,
    signal,
    cache: "no-store",
    headers: {
      "X-Andaaz": "1",
      ...(typeof body === "string"
        ? { "Content-Type": "application/json" }
        : {}),
    },
  });
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => null);
  if (!res.ok || data === null)
    throw new Error(
      typeof data?.detail === "string"
        ? data.detail
        : data?.detail?.[0]?.msg ||
            "Could not reach the kitchen. Check the server and try again.",
    );
  return data as T;
}
export function download(recipe: Recipe) {
  const file = URL.createObjectURL(
    new Blob([JSON.stringify(recipe, null, 2)], { type: "application/json" }),
  );
  const a = document.createElement("a");
  a.href = file;
  a.download = recipe.title.replace(/[^\p{L}\p{N}_-]+/gu, "-") + ".json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(file), 2000);
}
