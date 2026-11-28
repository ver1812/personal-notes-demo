import { useCallback, useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { Link, useNavigate } from "react-router";
import { ApiError, api, refreshCsrf, type Session } from "./api";

const channel = typeof BroadcastChannel === "undefined" ? null : new BroadcastChannel("account-state");

export function announceAccountChange() {
  channel?.postMessage("refresh");
}

export function useSession() {
  const [session, setSession] = useState<Session | null>(null);
  const [error, setError] = useState("");
  const revision = useRef(0);
  const updateSession = useCallback((value: Session) => {
    revision.current += 1;
    setSession(value);
    setError("");
  }, []);
  useEffect(() => {
    let active = true;
    const refresh = () => {
      const current = ++revision.current;
      return api<Session>("session").then((value) => {
        if (active && current === revision.current) { setSession(value); setError(""); }
      }).catch(() => {
        if (active && current === revision.current) setError("Unable to check your session. Check your connection and retry.");
      });
    };
    void refresh();
    window.addEventListener("focus", refresh);
    channel?.addEventListener("message", refresh);
    const interval = window.setInterval(refresh, 60000);
    return () => {
      active = false;
      window.removeEventListener("focus", refresh);
      channel?.removeEventListener("message", refresh);
      window.clearInterval(interval);
    };
  }, []);
  return { session, setSession: updateSession, error };
}

export function AccountFrame({ children }: Readonly<{ children: ReactNode }>) {
  return <div className="account-page"><Link className="brand" to="/">
    <span className="mark">n.</span>Personal Notes</Link>
    <main className="account-card">{children}</main>
    <p className="account-footnote">Sample data only · Portfolio project</p></div>;
}

export function Entry({ onSession }: Readonly<{ onSession: (session: Session) => void }>) {
  const navigate = useNavigate();
  const submitting = useRef(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function startDemo() {
    if (submitting.current) return;
    submitting.current = true;
    setBusy(true);
    setError("");
    try {
      const session = await api<Session>("demo", "POST", {});
      onSession(session);
      announceAccountChange();
      navigate("/workspace/notes", { replace: true });
    } catch (error_) {
      setError(error_ instanceof Error ? error_.message : "Unable to start the demo. Try again.");
    } finally {
      submitting.current = false;
      setBusy(false);
    }
  }

  return <AccountFrame><p className="eyebrow">A SPACE FOR YOUR THOUGHTS</p>
    <h1>Welcome to Personal Notes</h1><p>Try the demo, create an account or return to your workspace.</p>
    <div className="retention"><strong>Use fictional sample data only.</strong>
      <p>Write, format and search private notes. Changes save automatically while you write.</p>
      <p>The demo opens a private sample workspace that expires in 24 hours. End demo
        deletes it immediately. You can close the tab and return before it expires.</p>
      <p>Your account and its workspace expire 30 days after registration or your last successful sign-in.
        Sessions last at most 12 hours. There is no forgotten-password recovery.</p></div>
    {error && <p role="alert" className="form-error">{error}</p>}
    <button type="button" className="primary-button demo-entry" disabled={busy}
      onClick={() => void startDemo()}>{busy ? "Starting demo…" : "Try demo"}</button>
    <Link className="secondary-link" to="/signup" aria-disabled={busy} onClick={event => { if (busy) event.preventDefault(); }}>Create account</Link>
    <Link className="secondary-link" to="/signin" aria-disabled={busy} onClick={event => { if (busy) event.preventDefault(); }}>Sign in</Link>
  </AccountFrame>;
}

export function AuthForm({ signup, onSession }: Readonly<{ signup: boolean; onSession: (session: Session) => void }>) {
  const navigate = useNavigate();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const fields = new FormData(form);
    setBusy(true); setError("");
    try {
      const session = await api<Session>(signup ? "signup" : "login", "POST", {
        username: fields.get("username"), password: fields.get("password"),
      });
      form.reset();
      onSession(session); announceAccountChange();
      navigate("/workspace/notes", { replace: true });
      // A network failure during token refresh must not hide a successful login.
      // Mutations lazily bootstrap again if this request fails.
      void refreshCsrf().catch(() => undefined);
    } catch (error_) { setError(error_ instanceof Error ? error_.message : "Unable to continue."); }
    finally { setBusy(false); }
  }
  const buttonLabel = signup ? "Create account" : "Sign in";
  return <AccountFrame><h1>{signup ? "Create your account" : "Welcome back"}</h1>
    <div className="retention"><strong>Use fictional sample data only.</strong>
      <p>Accounts expire 30 days after registration or your last successful sign-in. Sessions last at most 12 hours.
        There is no forgotten-password recovery.</p></div>
    <form onSubmit={submit} className="account-form">
      <label>Username<input name="username" required minLength={3} maxLength={30}
        pattern="[A-Za-z0-9_]{3,30}" autoComplete="username" autoCapitalize="none" spellCheck={false}
        aria-describedby="username-help" /></label>
      <p id="username-help" className="field-help">3–30 letters, digits or underscores. Case does not matter. The demo_ prefix is reserved.</p>
      <label>Password<input name="password" type="password" required minLength={15} maxLength={128}
        autoComplete={signup ? "new-password" : "current-password"} aria-describedby="password-help" /></label>
      <p id="password-help" className="field-help">15–128 characters, including spaces or Unicode. Avoid common passwords and your username.</p>
      {error && <p role="alert" className="form-error">{error}</p>}
      <button type="submit" className="primary-button" disabled={busy}>{busy ? "Please wait…" : buttonLabel}</button>
    </form>
    <Link className="secondary-link" to={signup ? "/signin" : "/signup"}>{signup ? "Already have an account? Sign in" : "Create an account"}</Link>
  </AccountFrame>;
}

export function Settings({ session, onSignedOut }: Readonly<{ session: Session; onSignedOut: () => void }>) {
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(event: FormEvent<HTMLFormElement>, deleting: boolean) {
    event.preventDefault();
    const form = event.currentTarget;
    const fields = new FormData(form);
    const currentAccount = { username: session.user!.username, current_password: fields.get("current_password") };
    setMessage(""); setBusy(true);
    try {
      await api(deleting ? "account" : "change-password", deleting ? "DELETE" : "POST", deleting ? {
        ...currentAccount, confirm: fields.get("confirm") === "on",
      } : { ...currentAccount, password: fields.get("password") });
      form.reset(); announceAccountChange(); onSignedOut();
    } catch (error_) {
      if (error_ instanceof ApiError && error_.code === "account_changed") form.reset();
      if (error_ instanceof ApiError && error_.status === 401) {
        announceAccountChange(); onSignedOut();
      } else setMessage(error_ instanceof Error ? error_.message : "Unable to continue.");
    }
    finally { setBusy(false); }
  }
  return <div className="settings-grid"><section className="settings-card"><h2>Your account</h2>
    <p>Signed in as <strong>{session.user?.username}</strong>.</p>
    <p>Account expires: {new Date(session.user!.expires_at).toLocaleString()}.</p>
    <p>Session ends: {new Date(session.session_expires_at!).toLocaleString()}.</p>
    <p>Successful sign-in renews your account for 30 days. Ordinary use does not extend this session.</p>
    <p>Sample data only. There is no password recovery.</p></section>
    <section className="settings-card"><h2>Change password</h2>
      <p>This signs you out on every device, including this one.</p>
      <form className="account-form" onSubmit={(event) => void submit(event, false)}>
        <label>Current password<input name="current_password" type="password" required maxLength={128} autoComplete="current-password" /></label>
        <label>New password<input name="password" type="password" required minLength={15} maxLength={128} autoComplete="new-password" /></label>
        <p className="field-help">15–128 characters. Avoid common passwords and your username.</p>
        <button type="submit" className="primary-button" disabled={busy}>Change password and sign out</button>
      </form></section>
    <section className="settings-card"><h2>Delete account</h2><p>This permanently removes your account and its workspace.</p>
      <form className="account-form" onSubmit={(event) => void submit(event, true)}>
        <label>Current password<input name="current_password" type="password" required maxLength={128} autoComplete="current-password" /></label>
        <label className="checkbox-label"><input type="checkbox" name="confirm" required />I confirm permanent deletion of my account.</label>
        <button type="submit" className="danger-button" disabled={busy}>Permanently delete account</button>
      </form></section>
    {message && <p role="alert" className="form-error">{message}</p>}
  </div>;
}
