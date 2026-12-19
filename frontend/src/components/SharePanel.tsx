import { useEffect, useState } from "react";
import { Copy, Link2, RefreshCw } from "lucide-react";
import { createShare, getShare, revokeShare, type ShareStatus } from "../shareApi";

interface Props {
  analysisId: string;
  /** How many questions are ticked: the client link shows exactly those. */
  selectedCount: number;
  onRefresh: () => Promise<void>;
  onNotify: (msg: string) => void;
  /** Jumps to the Replies tab. */
  onOpenReplies?: () => void;
}

const BTN =
  "inline-flex h-8 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-2.5 text-xs font-medium text-slate-700 hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-50";

/** "Let the client answer online": lives inside the Questions tab, in the client view only. */
export function SharePanel({ analysisId, selectedCount, onRefresh, onNotify, onOpenReplies }: Props) {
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

  // While a link is waiting for an answer, check quietly every 15 seconds so the reply shows up by itself.
  useEffect(() => {
    if (!share || share.submitted_at) return;
    const timer = window.setInterval(async () => {
      try {
        const fresh = await getShare(analysisId);
        if (fresh?.submitted_at) {
          setShare(fresh);
          await onRefresh();
          onNotify(
            fresh.pending_count
              ? "The client's answers are in. Open Replies to read and analyse them."
              : "The client's answers are in. Open the Replies tab to see them."
          );
        }
      } catch {
        // keep trying quietly
      }
    }, 15000);
    return () => window.clearInterval(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [share, analysisId]);

  const url = share ? `${window.location.origin}/share/${share.token}` : "";
  const nothingTicked = selectedCount === 0;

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
    <div>
      <h4 className="text-xs font-semibold text-slate-900">Or let the client answer online</h4>
      <p className="mt-0.5 text-xs text-slate-600">
        They open a link, see your {selectedCount} ticked question{selectedCount === 1 ? "" : "s"} and type their
        answers. Their answers come back to the Replies tab, with no copy-pasting.
      </p>

      <div className="mt-2 flex flex-wrap items-center gap-2">
        {(!share || share.submitted_at) && (
          <button
            type="button"
            disabled={busy || nothingTicked}
            className={BTN}
            onClick={() => run(async () => setShare(await createShare(analysisId)))}
          >
            <Link2 className="h-3.5 w-3.5" aria-hidden="true" />
            {share ? "Create a new client link" : "Create client link"}
          </button>
        )}
        {share && (
          <>
            <input
              readOnly
              aria-label="Client link"
              value={url}
              onFocus={(e) => e.target.select()}
              className="h-8 w-full min-w-0 rounded-lg border border-slate-300 bg-slate-50 px-2 text-xs sm:w-auto sm:flex-1"
            />
            <button type="button" className={BTN} onClick={() => void copy(url)}>
              <Copy className="h-3.5 w-3.5" aria-hidden="true" /> Copy link
            </button>
            <button
              type="button"
              disabled={busy}
              className={BTN}
              onClick={() =>
                run(async () => {
                  const fresh = await getShare(analysisId);
                  setShare(fresh);
                  await onRefresh();
                  onNotify(
                    fresh?.submitted_at
                      ? fresh.pending_count
                        ? "The client's answers are in. Open Replies to read and analyse them."
                        : "The client's answers are in. Open the Replies tab to see them."
                      : "No answers yet."
                  );
                })
              }
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" /> Check for answers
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

      {nothingTicked && !share && (
        <p className="mt-2 text-xs text-slate-600">Tick at least one question below to create a link.</p>
      )}
      {share && share.submitted_at && (
        <div
          role="status"
          className="mt-2 flex flex-wrap items-center gap-2 rounded-lg border border-emerald-300 bg-emerald-50 px-3 py-2 text-xs font-medium text-emerald-900 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-200"
        >
          <span>The client has sent their answers.</span>
          {(share.pending_count ?? 0) > 0 && (
            <span className="rounded-full bg-[#fef3d2] px-2 py-0.5 text-[11px] font-medium text-[#7c5206] dark:bg-amber-950/60 dark:text-amber-200">
              {share.pending_count} waiting to analyse
            </span>
          )}
          {onOpenReplies && (
            <button
              type="button"
              onClick={onOpenReplies}
              className="ml-auto rounded-md bg-emerald-700 px-2.5 py-1 font-semibold text-white hover:bg-emerald-800"
            >
              View replies
            </button>
          )}
        </div>
      )}
      {share && !share.submitted_at && (
        <p className="mt-2 text-xs text-slate-600">
          One link, one submission. This page checks for the answer by itself every few seconds.
        </p>
      )}
      {error && (
        <p role="alert" className="mt-2 text-xs text-rose-600">
          {error}
        </p>
      )}
    </div>
  );
}