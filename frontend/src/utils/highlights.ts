import type { Finding, FindingStatus } from "../types";

export interface HighlightSpan {
  start: number;
  end: number;
  status: FindingStatus;
  findingId: string;
  statement: string;
}

export interface TextSegment {
  start: number;
  end: number;
  text: string;
  dominantStatus: FindingStatus | null;
  spans: HighlightSpan[];
}

const STATUS_SEVERITY: Record<FindingStatus, number> = {
  conflicting: 3,
  unclear: 2,
  confirmed: 1,
  missing: 0,
};

/**
 * Split originalText into non-overlapping atomic segments preserving overlapping quote spans.
 */
export function buildTextSegments(
  originalText: string,
  findings: Finding[]
): TextSegment[] {
  if (!originalText) return [];

  const spans: HighlightSpan[] = [];
  for (const f of findings) {
    if (f.status === "missing") continue;
    for (const q of f.quotes) {
      // Quotes from a client reply (version 2+) index into the reply, not the original.
      if ((q.version ?? 1) !== 1) continue;
      if (
        q.verified &&
        q.start >= 0 &&
        q.end > q.start &&
        q.end <= originalText.length
      ) {
        spans.push({
          start: q.start,
          end: q.end,
          status: f.status,
          findingId: f.id,
          statement: f.statement,
        });
      }
    }
  }

  if (spans.length === 0) {
    return [
      {
        start: 0,
        end: originalText.length,
        text: originalText,
        dominantStatus: null,
        spans: [],
      },
    ];
  }

  const boundarySet = new Set<number>([0, originalText.length]);
  for (const s of spans) {
    boundarySet.add(s.start);
    boundarySet.add(s.end);
  }
  const boundaries = Array.from(boundarySet).sort((a, b) => a - b);

  const segments: TextSegment[] = [];
  for (let i = 0; i < boundaries.length - 1; i++) {
    const segStart = boundaries[i];
    const segEnd = boundaries[i + 1];
    if (segEnd <= segStart) continue;

    const active = spans.filter((s) => s.start <= segStart && s.end >= segEnd);
    let dominant: FindingStatus | null = null;
    for (const a of active) {
      if (
        dominant === null ||
        STATUS_SEVERITY[a.status] > STATUS_SEVERITY[dominant]
      ) {
        dominant = a.status;
      }
    }

    segments.push({
      start: segStart,
      end: segEnd,
      text: originalText.slice(segStart, segEnd),
      dominantStatus: dominant,
      spans: active,
    });
  }

  return segments;
}
