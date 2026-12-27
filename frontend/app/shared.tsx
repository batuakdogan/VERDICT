import {
  CheckCircle2,
  TriangleAlert,
  CircleHelp,
  ScanEye,
  OctagonX,
} from "lucide-react";
export const titles: Record<string, string> = {
  nda: "Mutual NDA",
  saas: "SaaS Agreement",
  service: "Service Agreement",
};
export const rules: Record<string, string> = {
  payment: "Payment terms",
  liability: "Liability cap",
  termination: "Termination notice",
  renewal: "Automatic renewal",
  law: "Governing law",
};
export const statuses: Record<string, string> = {
  COMPLIANT: "Compliant",
  VIOLATION: "Violation",
  INSUFFICIENT_EVIDENCE: "Insufficient evidence",
  REQUIRES_HUMAN_REVIEW: "Needs review",
  MISSING_CLAUSE: "Missing clause",
};
export const severity = ["low", "medium", "high", "critical"];
export type Rule = {
  severity: string;
  required: boolean;
  days?: number;
  jurisdiction?: string;
};
export type Policy = { name: string; rules: Record<string, Rule> };
export type Finding = {
  rule: string;
  status: string;
  severity: string;
  evidence: {
    quote: string;
    start: number;
    end: number;
    spans?: { page: number | null }[];
  }[];
  explanation: string;
  suggested_revision: string;
  method: string;
  verification: string;
};
export type Run = {
  status: string;
  id: string;
  policy: Policy;
  findings: Finding[];
  provenance: {
    mode: string;
    prompt: string;
    error?: string;
    latency_ms: number;
    estimated_micro_usd: number | null;
    attempts: number;
  };
};
export type Entry = {
  id: string;
  review: string;
  rule: string;
  sample: string;
  created_at: string;
  action: string;
  reason: string;
  candidate: boolean;
  original: Finding;
  correction?: { status: string; severity: string; explanation: string };
};
export function Badge({ s }: { s: string }) {
  const I =
    (
      {
        COMPLIANT: CheckCircle2,
        VIOLATION: TriangleAlert,
        MISSING_CLAUSE: OctagonX,
        INSUFFICIENT_EVIDENCE: CircleHelp,
      } as Record<string, typeof CircleHelp>
    )[s] || ScanEye;
  return (
    <span className={"badge " + s}>
      <I />
      {statuses[s]}
    </span>
  );
}
export function policyText(topic: string, p: Rule) {
  return !p.required
    ? "Optional"
    : (
        {
          payment: "Maximum " + p.days + " days",
          termination: "Minimum " + p.days + " days",
          renewal: "Explicit consent required",
          liability: "Liability cap required",
          law:
            p.jurisdiction === "england_wales"
              ? "England and Wales"
              : p.jurisdiction === "new_york"
                ? "New York"
                : "Delaware",
        } as Record<string, string>
      )[topic];
}
export function mode(run: Run) {
  return run.provenance.mode === "fixture"
    ? "Saved example"
    : run.provenance.mode === "gemini"
      ? "Live Gemini"
      : "Offline rules";
}
export const money = (n: number | null) =>
  n == null ? "Unknown" : "$" + (n / 1e6).toFixed(6);
export async function api(path: string, data?: unknown) {
  const token =
    document.cookie
      .split("; ")
      .find((s) => s.startsWith("csrftoken="))
      ?.split("=")[1] || "";
  const res = await fetch("/api/v1/" + path, {
    method: data === undefined ? "GET" : "POST",
    headers: { "X-CSRFToken": token, "Content-Type": "application/json" },
    body: data == null ? undefined : JSON.stringify(data),
    cache: "no-store",
  });
  if (res.status === 401 || res.status === 403) throw Error("Session expired");
  const json = await res.json().catch(() => ({}));
  if (!res.ok)
    throw Error(
      json.error || "Could not complete this request. Check your local API.",
    );
  return json;
}

export function readable(text: string) {
  return text
    .replaceAll("england_wales", "England and Wales")
    .replaceAll("new_york", "New York")
    .replaceAll("delaware", "Delaware");
}
export function methodName(method: string) {
  return (
    (
      {
        fixture: "Saved example",
        deterministic: "Policy rules",
        gemini: "Gemini analysis",
      } as Record<string, string>
    )[method] ?? "Review"
  );
}
