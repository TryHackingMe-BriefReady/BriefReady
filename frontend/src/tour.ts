const KEY = "briefready:tourDone";

const stores = [() => window.localStorage, () => window.sessionStorage];

export function tourDone(): boolean {
  return stores.some((s) => {
    try {
      return s().getItem(KEY) === "1";
    } catch {
      return false;
    }
  });
}

export function markTourDone() {
  for (const s of stores) {
    try {
      s().setItem(KEY, "1");
    } catch {
      // the other store still remembers
    }
  }
}

export function resetTour() {
  for (const s of stores) {
    try {
      s().removeItem(KEY);
    } catch {
      // nothing saved
    }
  }
}

export const TOUR_STEPS = [
  {
    target: "legend",
    title: "Colours show how sure we are",
    body: "Green is clear, amber is unclear and red is a contradiction. The ? beside the filters explains every label.",
  },
  {
    target: "quote",
    title: "Every finding shows its proof",
    body: "Quotes come straight from the client’s message. Click one to jump to where they said it.",
  },
  {
    target: "questions-tab",
    title: "Turn gaps into questions",
    body: "The Questions tab writes the message for you to send, or gives your client a link to answer online.",
  },
] as const;