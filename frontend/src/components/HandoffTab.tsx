import { useCallback, useEffect, useState } from "react";
import { ListChecks } from "lucide-react";
import { requestJson } from "../api";
import { EmptyState } from "./EmptyState";
import { ownerKey } from "../ownerKey";
import { authHeader } from "../token";

interface Story {
  id: string;
  title: string;
  story: string;
  given: string;
  when: string;
  then: string;
  priority: string;
  client_confirmed: boolean;
}

interface Estimate {
  currency: string;
  rate: number | null;
  lines: { id: string; text: string; hours: number | null; rate: number | null }[];
  risks: { id: string; text: string; low: number | null; high: number | null }[];
  base: number;
  low: number;
  high: number;
  unestimated: number;
  unranged: number;
}

interface Pack {
  stories: Story[];
  blocked: { id: string; title: string; status: string }[];
  constraints: string[];
  unconfirmed: string[];
  advisor: {
    items: {
      signal: string;
      evidence: string;
      components: string[];
      options: { name: string; tradeoff: string }[];
    }[];
    conflicts: string[];
  };
  estimate: Estimate;
}

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "";
const CARD = "rounded-xl border border-slate-200 bg-white p-4 text-xs text-slate-700";
const BTN =
  "h-8 rounded-lg border border-slate-300 bg-white px-3 text-xs font-semibold text-slate-700 hover:bg-slate-100 disabled:opacity-50";
const NUM = "h-8 w-20 rounded-lg border border-slate-300 bg-white px-2 text-xs text-slate-900";

async function download(analysisId: string, fmt: "md" | "csv") {
  const res = await fetch(`${API_BASE}/api/analyses/${analysisId}/handoff/export?fmt=${fmt}`, {
    headers: { "X-Owner-Key": ownerKey(), ...authHeader() },
  });
  if (!res.ok) throw new Error("Export failed. Please try again.");
  const url = URL.createObjectURL(await res.blob());
  const a = document.createElement("a");
  a.href = url;
  a.download = `handoff.${fmt}`;
  a.click();
  URL.revokeObjectURL(url);
}

function num(
  label: string,
  value: number | null,
  onChange: (v: number | null) => void,
  placeholder = ""
) {
  return (
    <label className="flex items-center gap-1">
      {label}
      <input
        type="number"
        min={0}
        step="any"
        placeholder={placeholder}
        value={value ?? ""}
        onChange={(e) => onChange(e.target.value === "" ? null : Number(e.target.value))}
        className={NUM}
      />
    </label>
  );
}

/** Keyed by the analysis' updated_at, so it reloads whenever findings change. */
export function HandoffTab({
  analysisId,
  onOpenFindings,
}: {
  analysisId: string;
  onOpenFindings?: () => void;
}) {
  const [pack, setPack] = useState<Pack | null>(null);
  const [est, setEst] = useState<Estimate | null>(null);
  const [dirty, setDirty] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const show = useCallback((p: Pack) => {
    setPack(p);
    setEst(p.estimate);
    setDirty(false);
  }, []);
  const run = (task: Promise<unknown>) => {
    setError(null);
    task.catch((e: Error) => setError(e.message));
  };

  useEffect(() => {
    run(requestJson<Pack>(`/api/analyses/${analysisId}/handoff`).then(show));
  }, [analysisId, show]);

  const alert = error && (
    <p role="alert" className="text-xs text-rose-600">
      {error}
    </p>
  );
  if (!pack || !est) return alert || <p className="text-xs text-slate-500">Loading…</p>;

  const edit = (next: Partial<Estimate>) => {
    setEst({ ...est, ...next });
    setDirty(true);
  };
  const setLine = (id: string, v: object) =>
    edit({ lines: est.lines.map((l) => (l.id === id ? { ...l, ...v } : l)) });
  const setRisk = (id: string, v: object) =>
    edit({ risks: est.risks.map((r) => (r.id === id ? { ...r, ...v } : r)) });
  const save = () =>
    run(
      requestJson<Pack>(`/api/analyses/${analysisId}/handoff/estimate`, {
        method: "PUT",
        body: JSON.stringify({
          currency: est.currency,
          rate: est.rate,
          lines: Object.fromEntries(est.lines.map((l) => [l.id, { hours: l.hours, rate: l.rate }])),
          risks: Object.fromEntries(est.risks.map((r) => [r.id, { low: r.low, high: r.high }])),
        }),
      }).then(show)
    );
  const money = (v: number) => `${est.currency} ${v.toLocaleString()}`.trim();

  return (
    <div className="space-y-3">
      {alert}
      <section className={CARD}>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-semibold">User stories ({pack.stories.length})</h3>
          <div className="flex gap-2">
            <button type="button" className={BTN} onClick={() => run(download(analysisId, "md"))}>
              Export Markdown
            </button>
            <button type="button" className={BTN} onClick={() => run(download(analysisId, "csv"))}>
              Export CSV
            </button>
          </div>
        </div>
        {pack.stories.length === 0 && (
          <div className="mt-3">
            <EmptyState
              icon={ListChecks}
              title="No stories yet"
              hint="Stories are built from requirements the client has confirmed. Confirm or answer items in Findings first."
              action={onOpenFindings && { label: "Review findings", onClick: onOpenFindings }}
            />
          </div>
        )}
        {pack.stories.map((s) => (
          <details key={s.id} className="mt-2 border-t border-slate-100 pt-2">
            <summary className="cursor-pointer font-medium">
              {s.title} ({s.priority}
              {s.client_confirmed ? ", client-confirmed" : ""})
            </summary>
            <p className="mt-1">{s.story}</p>
            <p className="mt-1">
              Given {s.given}
              <br />
              When {s.when}
              <br />
              Then {s.then}
            </p>
          </details>
        ))}
      </section>

      <section className={CARD}>
        <h3 className="text-sm font-semibold">Blocked discovery spikes ({pack.blocked.length})</h3>
        {pack.blocked.length === 0 && <p className="mt-2">Nothing is blocked. Every open item has an answer.</p>}
        <ul className="mt-2 list-disc space-y-1 pl-4">
          {pack.blocked.map((b) => (
            <li key={b.id}>
              {b.title} ({b.status})
            </li>
          ))}
        </ul>
        {pack.unconfirmed.length > 0 && (
          <p className="mt-2">Awaiting client confirmation: {pack.unconfirmed.join("; ")}</p>
        )}
      </section>

      <section className={CARD}>
        <h3 className="text-sm font-semibold">Estimate</h3>
        <p className="mt-1">You enter every number. Hourly rate applies unless a row has its own.</p>
        <div className="mt-2 flex flex-wrap gap-3">
          <label className="flex items-center gap-1">
            Currency
            <input
              maxLength={8}
              value={est.currency}
              onChange={(e) => edit({ currency: e.target.value })}
              className={NUM}
            />
          </label>
          {num("Hourly rate", est.rate, (rate) => edit({ rate }))}
        </div>
        {est.lines.map((l) => (
          <div key={l.id} className="mt-2 flex flex-wrap items-center gap-2 border-t border-slate-100 pt-2">
            <span className="min-w-[12rem] flex-1">{l.text}</span>
            {num("Hours", l.hours, (hours) => setLine(l.id, { hours }))}
            {num("Rate", l.rate, (rate) => setLine(l.id, { rate }), String(est.rate ?? ""))}
          </div>
        ))}
        {est.risks.length > 0 && <h4 className="mt-4 font-semibold">Open items: your cost range</h4>}
        {est.risks.map((r) => (
          <div key={r.id} className="mt-2 flex flex-wrap items-center gap-2 border-t border-slate-100 pt-2">
            <span className="min-w-[12rem] flex-1">{r.text}</span>
            {num("Low", r.low, (low) => setRisk(r.id, { low }))}
            {num("High", r.high, (high) => setRisk(r.id, { high }))}
          </div>
        ))}
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
          <p className="font-semibold">
            Confirmed base quote: {money(est.base)}
            <br />
            At-risk buffer: {money(est.low)} to {money(est.high)}
          </p>
          <button type="button" className={BTN} disabled={!dirty} onClick={save}>
            {dirty ? "Save estimate" : "Saved"}
          </button>
        </div>
        {(est.unestimated > 0 || est.unranged > 0) && (
          <p className="mt-1 text-slate-500">
            Not included yet: {est.unestimated} deliverable(s) and {est.unranged} open item(s).
          </p>
        )}
      </section>

      <section className={CARD}>
        <h3 className="text-sm font-semibold">Architecture advisor</h3>
        <p className="mt-1">Advisor suggestions, not client requirements.</p>
        {pack.advisor.conflicts.length > 0 && (
          <p className="mt-2 font-medium">
            Resolve before designing: {pack.advisor.conflicts.join("; ")}
          </p>
        )}
        {pack.advisor.items.length === 0 && <p className="mt-2">No hidden components detected.</p>}
        {pack.advisor.items.map((i) => (
          <div key={i.signal} className="mt-3 border-t border-slate-100 pt-2">
            <p className="font-semibold">{i.signal}</p>
            <p>Triggered by “{i.evidence}”</p>
            <p>Likely needs: {i.components.join(", ")}</p>
            <ul className="mt-1 list-disc pl-4">
              {i.options.map((o) => (
                <li key={o.name}>
                  {o.name}: {o.tradeoff}
                </li>
              ))}
            </ul>
          </div>
        ))}
      </section>
    </div>
  );
}