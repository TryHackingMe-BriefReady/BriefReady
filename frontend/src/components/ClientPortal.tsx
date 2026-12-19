import { useEffect, useRef, useState } from "react";
import { fetchClientView, submitClientAnswers, type ClientView } from "../shareApi";

const CARD = "rounded-xl border border-slate-200 bg-white p-5";
const FIELD =
  "mt-2 w-full rounded-lg border border-slate-300 p-3 text-sm text-slate-900 focus:border-[#0e7c7b] focus:outline-none";

function List({ title, items }: { title: string; items: string[] }) {
  if (!items.length) return null;
  return (
    <section className={CARD}>
      <h2 className="text-base font-semibold">{title}</h2>
      <ul className="mt-2 list-disc space-y-1 pl-5 text-sm leading-relaxed">
        {items.map((item, i) => (
          <li key={i}>{item}</li>
        ))}
      </ul>
    </section>
  );
}

/** What the client sees at /share/{token}: no login, no internal diagnostics. */
export function ClientPortal({ token }: { token: string }) {
  const [view, setView] = useState<ClientView | null>(null);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [extra, setExtra] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [slow, setSlow] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const errorRef = useRef<HTMLParagraphElement>(null);

  useEffect(() => {
    if (!sending) {
      setSlow(false);
      return;
    }
    const t = window.setTimeout(() => setSlow(true), 6000);
    return () => window.clearTimeout(t);
  }, [sending]);

  // Bring a failed send into view: the button is at the bottom of a long page
  useEffect(() => {
    if (error) errorRef.current?.scrollIntoView({ behavior: "smooth", block: "center" });
  }, [error]);

  useEffect(() => {
    fetchClientView(token)
      .then(setView)
      .catch((e: Error) => setLoadError(e.message));
  }, [token]);

  const submit = async () => {
    setSending(true);
    setError(null);
    try {
      const filled = Object.entries(answers)
        .filter(([, a]) => a.trim())
        .map(([question_id, answer]) => ({ question_id, answer }));
      setView(await submitClientAnswers(token, filled, extra));
    } catch (e) {
      setError(e instanceof Error ? e.message : "We could not send your answers. Please try again.");
    } finally {
      setSending(false);
    }
  };

  return (
    <main className="min-h-screen bg-[#f4f3ee] px-4 py-8 text-[#14213d]">
      <div className="mx-auto max-w-2xl space-y-4">
        {loadError && (
          <p role="alert" className="rounded-xl border border-rose-300 bg-rose-50 px-4 py-3 text-sm text-rose-900">
            {loadError}
          </p>
        )}
        {!view && !loadError && (
          <p className="text-sm">Loading your project brief… the first load can take up to a minute.</p>
        )}
        {view && (
          <>
            <header>
              <h1 className="text-2xl font-bold">{view.title}</h1>
              {view.objective && <p className="mt-1 text-sm">{view.objective}</p>}
              <p className="mt-2 text-xs text-slate-600">
                This is a draft of what we understood. Please check it and answer what you can.
              </p>
            </header>
            <List title="What we understood you need" items={view.confirmed} />
            <List title="What we plan to deliver" items={view.deliverables} />
            <List title="Out of scope or for later" items={view.out_of_scope} />
            {view.submitted ? (
              <p role="status" className={`${CARD} text-sm font-semibold`}>
                Thank you. Your response has been sent to your developer.
              </p>
            ) : (
              <section className={CARD}>
                <h2 className="text-base font-semibold">Questions for you</h2>
                {view.questions.map((q) => (
                  <label key={q.id} className="mt-4 block text-sm">
                    {q.question}
                    <textarea
                      rows={2}
                      maxLength={1000}
                      value={answers[q.id] ?? ""}
                      onChange={(e) => setAnswers({ ...answers, [q.id]: e.target.value })}
                      className={FIELD}
                    />
                  </label>
                ))}
                <label className="mt-4 block text-sm">
                  Anything else to add or correct?
                  <textarea
                    rows={3}
                    maxLength={1500}
                    value={extra}
                    onChange={(e) => setExtra(e.target.value)}
                    className={FIELD}
                  />
                </label>
                {error && (
                  <p
                    ref={errorRef}
                    role="alert"
                    className="mt-4 rounded-xl border border-rose-300 bg-rose-50 px-4 py-3 text-sm text-rose-900"
                  >
                    {error} Your answers are still here, so you can press the button again.
                  </p>
                )}
                <button
                  type="button"
                  disabled={sending}
                  onClick={() => void submit()}
                  className="mt-4 rounded-xl bg-[#0e7c7b] px-5 py-2.5 text-sm font-semibold text-white hover:bg-[#0a5f5e] disabled:opacity-50"
                >
                  {sending ? "Sending…" : error ? "Try sending again" : "Submit answers and confirm scope"}
                </button>
                {sending && slow && (
                  <p role="status" className="mt-2 text-xs text-slate-600">
                    Still saving your response. This can take a moment if the server is waking up. Please keep this page open.
                  </p>
                )}
              </section>
            )}
          </>
        )}
      </div>
    </main>
  );
}