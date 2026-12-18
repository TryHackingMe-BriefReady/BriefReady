import {
  ArrowRight,
  Calculator,
  FileText,
  Hammer,
  ListChecks,
  MessageSquareQuote,
  Moon,
  RefreshCw,
  Share2,
  ShieldCheck,
  Sparkles,
  Sun,
} from "lucide-react";

interface Props {
  onStart: () => void;
  onTrySample: () => void;
  theme: "light" | "dark";
  onToggleTheme: () => void;
}

const MESSAGE: { text: string; tone?: "unclear" | "ok" | "conflict" }[] = [
  { text: "Hey! Need a " },
  { text: "simple", tone: "unclear" },
  { text: " one-page site for our bakery " },
  { text: "soon", tone: "unclear" },
  { text: ". " },
  { text: "Flexible budget", tone: "unclear" },
  { text: ". Gallery and contact form. " },
  { text: "Customers must log in and pay online.", tone: "conflict" },
];

const TONE = {
  unclear: "bg-amber-100 text-amber-900 dark:bg-amber-900/40 dark:text-amber-100",
  ok: "bg-emerald-100 text-emerald-900 dark:bg-emerald-900/40 dark:text-emerald-100",
  conflict: "bg-rose-100 text-rose-900 dark:bg-rose-900/40 dark:text-rose-100",
};

const FINDINGS = [
  { tone: "unclear", tag: "Unclear", quote: "Flexible budget", note: "No amount or range stated." },
  { tone: "unclear", tag: "Unclear", quote: "simple", note: "Could mean 1 page or 10. Ask." },
  { tone: "conflict", tag: "Conflict", quote: "one-page site / log in and pay", note: "Static page or full app? Settle before quoting." },
  { tone: "ok", tag: "Confirmed", quote: "Gallery and contact form", note: "Clear, quoted, ready to build." },
] as const;

const STEPS = [
  ["Paste the message", "Drop in the client’s email, chat or call notes. Their words are never changed."],
  ["Review the evidence", "Every finding is tied to an exact quote and marked confirmed, unclear, missing or conflicting."],
  ["Ask, agree, hand off", "Send the right questions, get answers on a link, then export stories and a quote."],
] as const;

const FEATURES = [
  [ShieldCheck, "Quote-verified", "A finding only counts as confirmed if the client’s exact words back it up."],
  [MessageSquareQuote, "Questions that unblock", "The few questions that matter most, in plain English, ready to send."],
  [Share2, "Client link, no signup", "Your client answers on a simple page. Nothing internal is shown to them."],
  [ListChecks, "Engineering handoff", "User stories, blocked spikes, architecture hints and your own estimate."],
] as const;

const USE_CASES = [
  [Calculator, "Before you quote", "Spot vague words like “simple” or “flexible budget” early, so your price rests on facts and not guesses."],
  [Hammer, "Before you build", "Turn what the client confirmed into user stories and a handoff, and keep the open questions visible."],
  [RefreshCw, "When the client changes their mind", "Their replies come back to the brief, so contradictions show up before they turn into rework."],
] as const;

const FAQ = [
  ["Does BriefReady change the client’s wording?", "No. The original message is stored exactly as pasted, and every finding points back to a quote from it."],
  ["Does my client need an account?", "No. You send a link, they type their answers on a simple page, and the answers appear in your Replies tab. They never see your internal notes."],
  ["What can I export?", "A Markdown summary, plus a development document as Word or PDF. Anything still unsettled is marked “To be confirmed” instead of being guessed."],
  ["Do I need to sign in?", "Not to try it. Guest briefs are deleted after a day. Sign in with email, Google or GitHub to keep your history across devices."],
  ["Can I rely on the AI’s output?", "Treat it as a draft. Findings only count as confirmed when the client’s own words back them up, and the final brief still needs your client’s approval."],
] as const;

export function WelcomePage({ onStart, onTrySample, theme, onToggleTheme }: Props) {
  return (
    <div className="min-h-screen bg-[#f4f3ee] text-[#14213d] dark:bg-[#020617] dark:text-slate-100">
      <div className="mx-auto max-w-6xl px-5 pb-16 pt-5 sm:px-8">
        <nav className="flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#14213d] text-white">
              <FileText className="h-5 w-5" aria-hidden="true" />
            </span>
            <span className="text-base font-bold">BriefReady</span>
          </div>
          <button
            type="button"
            onClick={onToggleTheme}
            aria-label={`Switch to ${theme === "light" ? "dark" : "light"} mode`}
            title={`Switch to ${theme === "light" ? "dark" : "light"} mode`}
            className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-slate-300 bg-white text-slate-700 hover:bg-slate-100"
          >
            {theme === "light" ? (
              <Moon className="h-4 w-4" aria-hidden="true" />
            ) : (
              <Sun className="h-4 w-4 text-amber-400" aria-hidden="true" />
            )}
          </button>
        </nav>

        <header className="wl-rise mx-auto mt-12 max-w-3xl text-center sm:mt-16">
          <p className="inline-flex items-center gap-1.5 rounded-full border border-[#0e7c7b]/30 bg-[#0e7c7b]/10 px-3 py-1 text-xs font-semibold text-[#0e7c7b] dark:text-teal-300">
            <Sparkles className="h-3.5 w-3.5" aria-hidden="true" /> For developers and freelancers
          </p>
          <h1 className="mt-5 text-4xl font-extrabold leading-[1.1] tracking-tight sm:text-5xl">
            Know what your client <span className="text-[#0e7c7b] dark:text-teal-300">really</span>{" "}
            means, before you quote.
          </h1>
          <p className="mx-auto mt-4 max-w-xl text-base leading-relaxed text-slate-600">
            Paste a vague client message. BriefReady shows what is clear, what is missing and where
            it contradicts itself, with the client’s own words as proof.
          </p>
          <div className="mt-7 flex flex-col items-center justify-center gap-3 sm:flex-row">
            <button
              type="button"
              onClick={onStart}
              className="inline-flex h-12 items-center gap-2 rounded-xl bg-[#0e7c7b] px-6 text-sm font-semibold text-white shadow-lg shadow-teal-900/20 transition hover:bg-[#0a5f5e]"
            >
              Start a brief <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </button>
            <button
              type="button"
              onClick={onTrySample}
              className="inline-flex h-12 items-center rounded-xl border border-slate-300 bg-white px-6 text-sm font-semibold text-slate-700 hover:bg-slate-100"
            >
              Try a sample request
            </button>
          </div>
          <p className="mt-3 text-xs text-slate-500">No sign-in needed to try it.</p>
        </header>

        <section
          aria-label="Example"
          className="wl-rise mt-14 grid grid-cols-1 gap-4 lg:grid-cols-2"
          style={{ animationDelay: "120ms" }}
        >
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              What the client wrote
            </p>
            <p className="mt-3 text-base leading-8">
              {MESSAGE.map((part, i) =>
                part.tone ? (
                  <mark
                    key={i}
                    className={`wl-mark rounded px-1 ${TONE[part.tone]}`}
                    style={{ animationDelay: `${600 + i * 180}ms` }}
                  >
                    {part.text}
                  </mark>
                ) : (
                  <span key={i}>{part.text}</span>
                )
              )}
            </p>
          </div>
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              What BriefReady finds
            </p>
            <ul className="mt-3 space-y-2.5">
              {FINDINGS.map((f, i) => (
                <li
                  key={f.quote}
                  className="wl-rise flex items-start gap-2.5 text-sm"
                  style={{ animationDelay: `${900 + i * 200}ms` }}
                >
                  <span className={`mt-0.5 shrink-0 rounded-full px-2 py-0.5 text-[11px] font-semibold ${TONE[f.tone]}`}>
                    {f.tag}
                  </span>
                  <span>
                    <span className="font-medium">“{f.quote}”</span>
                    <span className="text-slate-600"> {f.note}</span>
                  </span>
                </li>
              ))}
            </ul>
          </div>
        </section>

        <section className="mt-16" aria-labelledby="how-heading">
          <h2 id="how-heading" className="text-center text-2xl font-bold">
            How it works
          </h2>
          <ol className="mt-6 grid grid-cols-1 gap-4 md:grid-cols-3">
            {STEPS.map(([title, body], i) => (
              <li key={title} className="rounded-2xl border border-slate-200 bg-white p-5">
                <span className="flex h-8 w-8 items-center justify-center rounded-full bg-[#14213d] text-sm font-bold text-white">
                  {i + 1}
                </span>
                <h3 className="mt-3 text-base font-semibold">{title}</h3>
                <p className="mt-1 text-sm leading-relaxed text-slate-600">{body}</p>
              </li>
            ))}
          </ol>
        </section>

        <section className="mt-12 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4" aria-label="Features">
          {FEATURES.map(([Icon, title, body]) => (
            <div key={title} className="rounded-2xl border border-slate-200 bg-white p-5">
              <Icon className="h-6 w-6 text-[#0e7c7b] dark:text-teal-300" aria-hidden="true" />
              <h3 className="mt-3 text-sm font-semibold">{title}</h3>
              <p className="mt-1 text-sm leading-relaxed text-slate-600">{body}</p>
            </div>
          ))}
        </section>

        <section className="mt-16" aria-labelledby="use-heading">
          <h2 id="use-heading" className="text-center text-2xl font-bold">
            Where it helps most
          </h2>
          <div className="mt-6 grid grid-cols-1 gap-4 md:grid-cols-3">
            {USE_CASES.map(([Icon, title, body]) => (
              <div key={title} className="rounded-2xl border border-slate-200 bg-white p-5">
                <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#0e7c7b]/10">
                  <Icon className="h-5 w-5 text-[#0e7c7b] dark:text-teal-300" aria-hidden="true" />
                </span>
                <h3 className="mt-3 text-base font-semibold">{title}</h3>
                <p className="mt-1 text-sm leading-relaxed text-slate-600">{body}</p>
              </div>
            ))}
          </div>
        </section>

        <section className="mx-auto mt-16 max-w-3xl" aria-labelledby="faq-heading">
          <h2 id="faq-heading" className="text-center text-2xl font-bold">
            Common questions
          </h2>
          <div className="mt-6 space-y-3">
            {FAQ.map(([q, a]) => (
              <details key={q} className="rounded-2xl border border-slate-200 bg-white px-5 py-4">
                <summary className="cursor-pointer text-sm font-semibold">{q}</summary>
                <p className="mt-2 text-sm leading-relaxed text-slate-600">{a}</p>
              </details>
            ))}
          </div>
        </section>

        <section className="mt-16 rounded-2xl border border-[#0e7c7b]/30 bg-[#0e7c7b]/10 px-6 py-10 text-center">
          <h2 className="text-2xl font-bold">Ready to quote with confidence?</h2>
          <p className="mx-auto mt-2 max-w-lg text-sm leading-relaxed text-slate-600">
            Paste your next client message and see what is clear, what is missing and what needs
            settling, in under a minute. No account needed.
          </p>
          <div className="mt-6 flex flex-col items-center justify-center gap-3 sm:flex-row">
            <button
              type="button"
              onClick={onStart}
              className="inline-flex h-12 items-center gap-2 rounded-xl bg-[#0e7c7b] px-6 text-sm font-semibold text-white shadow-lg shadow-teal-900/20 transition hover:bg-[#0a5f5e]"
            >
              Start a brief <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </button>
            <button
              type="button"
              onClick={onTrySample}
              className="inline-flex h-12 items-center rounded-xl border border-slate-300 bg-white px-6 text-sm font-semibold text-slate-700 hover:bg-slate-100"
            >
              Try a sample request
            </button>
          </div>
        </section>

        <footer className="mt-12 border-t border-slate-200 pt-6 text-center text-xs text-slate-500">
          <p className="font-semibold text-slate-600">BriefReady</p>
          <p className="mt-1">
            Evidence-backed brief review for developers and freelancers. Guest briefs are deleted
            after a day. AI-assisted drafts always need client approval.
          </p>
        </footer>
      </div>
    </div>
  );
}