import { requestJson } from "./api";
import { resetOwnerKey } from "./ownerKey";
import { clearToken, getToken, setToken } from "./token";

export interface User {
  username: string;
  email: string;
  name: string;
  date_of_birth: string | null;
}

export interface SignUpData {
  username: string;
  email: string;
  name: string;
  date_of_birth: string;
  password: string;
}

const NONCE_KEY = "briefready:oauthNonce";
const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "";

/** Keep the token, move this tab's guest briefs into the account, then reload. */
async function startSession(token: string) {
  setToken(token);
  await requestJson("/api/auth/claim", { method: "POST" }).catch(() => {});
}

async function postAuth(path: string, body: object) {
  const res = await requestJson<{ token: string }>(path, {
    method: "POST",
    body: JSON.stringify(body),
  });
  await startSession(res.token);
  window.location.reload();
}

export const signIn = (login: string, password: string) =>
  postAuth("/api/auth/signin", { login, password });

export const signUp = (data: SignUpData) => postAuth("/api/auth/signup", data);

export const signInDemo = () => postAuth("/api/auth/demo", {});

export const fetchDemoEnabled = () =>
  requestJson<{ enabled: boolean }>("/api/auth/demo").then((r) => r.enabled);

export const fetchProviders = () => requestJson<string[]>("/api/auth/providers");

export const fetchMe = async () =>
  getToken() ? requestJson<User>("/api/auth/me") : null;

export function startOAuth(provider: string) {
  const nonce = window.crypto.randomUUID();
  window.sessionStorage.setItem(NONCE_KEY, nonce);
  window.location.assign(`${API_BASE}/api/auth/${provider}/start?nonce=${nonce}`);
}

/** Finish a Google/GitHub redirect. Returns an error message to show, if any. */
export async function completeOAuth(): Promise<string | null> {
  const params = new URLSearchParams(window.location.hash.slice(1));
  const token = params.get("auth");
  const error = params.get("auth_error");
  if (!token && !error) return null;
  window.history.replaceState(null, "", window.location.pathname);
  // Only accept a token for a sign-in that this tab started.
  if (token && params.get("nonce") === window.sessionStorage.getItem(NONCE_KEY)) {
    window.sessionStorage.removeItem(NONCE_KEY);
    await startSession(token);
    return null;
  }
  if (error === "use_password")
    return "This email already has a password account. Sign in with your password.";
  if (error === "no_verified_email")
    return "That account has no verified email address.";
  return "Sign-in did not complete. Please try again.";
}

export function signOut() {
  clearToken();
  resetOwnerKey();
  window.location.assign("/");
}