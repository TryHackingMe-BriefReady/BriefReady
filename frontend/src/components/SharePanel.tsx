import { useEffect, useState } from "react";
import { Copy, RefreshCw, Share2 } from "lucide-react";
import { createShare, getShare, revokeShare, type ShareStatus } from "../shareApi";

interface Props {
  analysisId: string;
  onRefresh: () => Promise<void>;
  onNotify: (msg: string) => void;
}

const BTN =
  "inline-flex h-8 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-2.5 text-xs font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-50";

export function SharePanel({ analysisId, onRefresh, onNotify }: Props) {
  const [share, setShare] = useState<ShareStatus | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let current = true;
    setShare(null);
    setError(null);
    getShare(analysisId)
      .then((s) => current && setShare(s))
      .catch(() => {});
    return () => {
      current = false;
    };
  }, [analysisId]);

  const url = share ? `${window.location.origin}/share/${share.token}` : "";

  const run = async (action: () => Promise<void>) => {
    setBusy(true);
    setError(null);
    try {
      await action();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong. Please retry.");
    } finally {
      setBusy(false);
    }
  };

  const copy = async (text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      onNotify("Client link copied.");
    } catch {
      onNotify("Select the link and copy it.");
    }
  };

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-3 text-xs text-slate-700">
      <div className="flex flex-wrap items-center gap-2">
        {(!share || share.submitted_at) && (
          <button
            type="button"
            disabled={busy}
            className={BTN}
            onClick={() =>
              run(async () => setShare(await createShare(analysisId)))
            }
          >
            <Share2 className="h-3.5 w-3.5" />
            {share ? "Create a new client link" : "Share client link"}
          </button>
        )}
        {share && (
          <>
            <input
              readOnly
              aria-label="Client link"
              value={url}
              onFocus={(e) => e.target.select()}
              className="h-8 w-full min-w-0 rounded-lg sm:w-auto sm:flex-1 border border-slate-300 bg-slate-50 px-2"
            />
            <button type="button" className={BTN} onClick={() => void copy(url)}>
              <Copy className="h-3.5 w-3.5" /> Copy
            </button>
            <button
              type="button"
              disabled={busy}
              className={BTN}
              onClick={() =>
                run(async () => {
                  setShare(await getShare(analysisId));
                  await onRefresh();
                })
              }
            >
              <RefreshCw className="h-3.5 w-3.5" /> Check for answers
            </button>
            <button
              type="button"
              disabled={busy}
              className={BTN}
              onClick={() =>
                run(async () => {
                  await revokeShare(analysisId);
                  setShare(null);
                  onNotify("Client link turned off.");
                })
              }
            >
              Turn off link
            </button>
          </>
        )}
      </div>
      {share && (
        <p className="mt-2 text-slate-500">
          {share.submitted_at
            ? "The client has sent their confirmation. See the Replies tab for any answers."
            : "Anyone with this link can view the brief and answer once. Ticked questions are shown."}
        </p>
      )}
      {error && (
        <p role="alert" className="mt-2 text-rose-600">
          {error}
        </p>
      )}
    </div>
  );
}
