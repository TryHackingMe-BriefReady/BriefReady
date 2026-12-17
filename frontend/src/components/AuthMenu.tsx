import { useEffect, useState } from "react";
import { LogIn, LogOut, X } from "lucide-react";
import {
  fetchMe,
  fetchProviders,
  signIn,
  signOut,
  signUp,
  startOAuth,
  type User,
} from "../auth";

const BTN =
  "inline-flex h-8 items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 text-xs font-medium text-slate-700 hover:bg-slate-100";
const FIELD =
  "mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-[#0e7c7b] focus:outline-none";
const LABELS: Record<string, string> = { google: "Google", github: "GitHub" };
const EMPTY = { login: "", username: "", email: "", name: "", date_of_birth: "", password: "" };

export function AuthMenu({ initialError }: { initialError?: string | null }) {
  const [user, setUser] = useState<User | null>(null);
  const [open, setOpen] = useState(Boolean(initialError));
  const [mode, setMode] = useState<"in" | "up">("in");
  const [providers, setProviders] = useState<string[]>([]);
  const [form, setForm] = useState(EMPTY);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(initialError ?? null);

  useEffect(() => {
    fetchMe().then(setUser).catch(() => {});
  }, []);

  useEffect(() => {
    if (!open) return;
    fetchProviders().then(setProviders).catch(() => {});
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const { login, ...data } = form;
      await (mode === "in" ? signIn(login, form.password) : signUp(data));
    } catch (err) {
      setError(
        err instanceof Error ? err.message.replace("Value error, ", "") : "Please try again."
      );
      setBusy(false);
    }
  };

  const field = (
    key: keyof typeof EMPTY,
    label: string,
    type = "text",
    autoComplete = "off"
  ) => (
    <label className="block text-xs font-medium text-slate-700">
      {label}
      <input
        required
        type={type}
        autoComplete={autoComplete}
        minLength={key === "password" && mode === "up" ? 8 : undefined}
        value={form[key]}
        onChange={(e) => setForm({ ...form, [key]: e.target.value })}
        className={FIELD}
      />
    </label>
  );

  if (user) {
    return (
      <div className="flex items-center gap-1.5">
        <span className="max-w-[10rem] truncate text-xs text-slate-600" title={user.email}>
          {user.name}
        </span>
        <button type="button" className={BTN} onClick={signOut}>
          <LogOut className="h-3.5 w-3.5" /> Sign out
        </button>
      </div>
    );
  }

  return (
    <>
      <button
        type="button"
        className={BTN}
        onClick={() => setOpen(true)}
        title="Guest briefs are not kept in history after you close this tab"
      >
        <LogIn className="h-3.5 w-3.5" /> Sign in to save history
      </button>
      {open && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={mode === "in" ? "Sign in" : "Create account"}
          className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-slate-900/50 p-4"
        >
          <div className="my-auto w-full max-w-sm rounded-2xl bg-white p-6 shadow-xl">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-bold text-slate-900">
                {mode === "in" ? "Sign in" : "Create account"}
              </h2>
              <button type="button" aria-label="Close" className={BTN} onClick={() => setOpen(false)}>
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
            {providers.map((p) => (
              <button
                key={p}
                type="button"
                onClick={() => startOAuth(p)}
                className={`${BTN} mt-3 w-full justify-center`}
              >
                Continue with {LABELS[p] ?? p}
              </button>
            ))}
            <form onSubmit={submit} className="mt-4 space-y-3">
              {mode === "in" ? (
                field("login", "Username or email", "text", "username")
              ) : (
                <>
                  {field("username", "Username", "text", "username")}
                  {field("email", "Email", "email", "email")}
                  {field("name", "Name", "text", "name")}
                  {field("date_of_birth", "Date of birth", "date", "bday")}
                </>
              )}
              {field(
                "password",
                "Password",
                "password",
                mode === "in" ? "current-password" : "new-password"
              )}
              {error && (
                <p role="alert" className="text-xs text-rose-600">
                  {error}
                </p>
              )}
              <button
                type="submit"
                disabled={busy}
                className="w-full rounded-lg bg-[#0e7c7b] py-2 text-sm font-semibold text-white hover:bg-[#0a5f5e] disabled:opacity-50"
              >
                {busy ? "Please wait…" : mode === "in" ? "Sign in" : "Create account"}
              </button>
            </form>
            <button
              type="button"
              className="mt-3 text-xs text-[#0e7c7b] underline"
              onClick={() => {
                setMode(mode === "in" ? "up" : "in");
                setError(null);
              }}
            >
              {mode === "in" ? "New here? Create an account" : "Already have an account? Sign in"}
            </button>
          </div>
        </div>
      )}
    </>
  );
}
