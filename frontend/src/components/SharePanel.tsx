import { useEffect, useState } from "react";
import { Copy, Link2, RefreshCw } from "lucide-react";
import { createShare, getShare, revokeShare, type ShareStatus } from "../shareApi";

interface Props {
  analysisId: string;
  /** How many questions are ticked: the client link shows exactly those. */
  selectedCount: number;
  onRefresh: () => Promise<void>;
  onNotify: (msg: string) => void;
}

const BTN =
  "inline-flex h-8 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-2.5 text-xs font-medium text-slate-700 hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-50";

/** "Let the client answer online": lives inside the Questions tab, in the client view only. */
export function SharePanel({ analysisId, selectedCount, onRefresh, onNotify }: Props) {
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
                      ? "The client’s answers are in. See the Replies tab."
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
      {share && (
        <p className="mt-2 text-xs text-slate-600">
          {share.submitted_at
            ? "The client has sent their answers. Open the Replies tab to see them."
            : "One link, one submission. Turn it off any time."}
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