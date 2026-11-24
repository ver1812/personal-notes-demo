let csrfToken = "";

export class ApiError extends Error {
  constructor(message: string, public status: number, public code: string) {
    super(message);
  }
}

export async function api<T>(path: string, method = "GET", data?: unknown): Promise<T> {
  if (method !== "GET" && !csrfToken) await refreshCsrf();
  const response = await fetch(`/api/auth/${path}/`, {
    method,
    credentials: "same-origin",
    cache: "no-store",
    headers: method === "GET" ? {} : {
      "Content-Type": "application/json", "X-CSRFToken": csrfToken,
    },
    body: data === undefined ? undefined : JSON.stringify(data),
  });
  const result = await response.json();
  if (!response.ok) {
    if (result.code === "csrf_failed") csrfToken = "";
    const fields = Object.entries(result.fields ?? {}).map(([field, errors]) =>
      `${field}: ${(errors as string[]).join(" ")}`).join(" ");
    const retry = response.headers.get("Retry-After");
    const retryMessage = retry ? ` Retry in ${retry} seconds.` : "";
    const message = fields || (result.detail ?? "Request failed.") + retryMessage;
    throw new ApiError(message,
      response.status, result.code ?? "request_failed");
  }
  if (["signup", "login", "logout", "change-password", "account", "demo", "demo/end"].includes(path) && method !== "GET") csrfToken = "";
  return result as T;
}

export async function refreshCsrf() {
  const result = await api<{ csrf_token: string }>("csrf");
  csrfToken = result.csrf_token;
}

export async function mutationHeaders() {
  if (!csrfToken) await refreshCsrf();
  return { "Content-Type": "application/json", "X-CSRFToken": csrfToken };
}

export function resetCsrf() { csrfToken = ""; }

export type Session = {
  authenticated: boolean;
  user?: { username: string; account_type: string; expires_at: string };
  session_expires_at?: string;
};
