import { FormEvent, useState } from "react";

type Props = { apiBase: string; onLogin: (token: string) => void };

export function LoginForm({ apiBase, onLogin }: Props) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true); setError("");
    const values = new FormData(event.currentTarget);
    try {
      const response = await fetch(`${apiBase}/auth/${mode === "register" ? "register" : "login"}`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: values.get("email"), password: values.get("password") }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail ?? "Could not sign in");
      onLogin(data.access_token);
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Request failed"); }
    finally { setBusy(false); }
  }

  return <section className="auth-card">
    <div className="eyebrow">STUDENT WORKSPACE</div>
    <h1>{mode === "login" ? "Welcome back" : "Create your account"}</h1>
    <p className="muted">A clear next step for the project you want to build.</p>
    <form onSubmit={submit}>
      <label>Email<input name="email" type="email" autoComplete="email" required /></label>
      <label>Password<input name="password" type="password" minLength={12} autoComplete={mode === "login" ? "current-password" : "new-password"} required /></label>
      {error && <p role="alert" className="error">{error}</p>}
      <button className="primary" disabled={busy}>{busy ? "Please wait…" : mode === "login" ? "Log in" : "Register"}</button>
    </form>
    <button className="link-button" onClick={() => setMode(mode === "login" ? "register" : "login")}>
      {mode === "login" ? "New here? Create an account" : "Already registered? Log in"}
    </button>
  </section>;
}
