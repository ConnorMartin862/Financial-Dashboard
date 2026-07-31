import { useState, type FormEvent } from "react";
import { login, ApiError } from "../api/client";
import { setToken } from "../api/tokenstore";
import "./loginScreen.css";

interface LoginScreenProps {
  onSuccess: () => void;
}

export default function LoginScreen({ onSuccess }: LoginScreenProps) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setIsSubmitting(true);

    try {
      const { token } = await login(username, password);
      setToken(token);
      onSuccess();
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
            // Deliberately generic — don't reveal whether it was the username
            // or password that was wrong, matching the backend's own 401 shape.
            setError("Incorrect username or password.");
        } else {
            // Covers network failures, CORS blocks, and unexpected server
            // errors — genuinely different problems from a wrong password,
            // and worth telling the person that distinction honestly.
            setError("Couldn't reach the server. Check your connection and try again.");
        }
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div className="login-screen">
      <div className="login-card">
        <div className="login-mark" aria-hidden="true">
          <svg viewBox="0 0 120 40" className="login-sparkline">
            <polyline points="0,32 15,26 30,29 45,18 60,22 75,10 90,14 105,4 120,8" />
          </svg>
        </div>

        <h1 className="login-title">Personal Finance Dashboard</h1>
        <p className="login-subtitle">Sign in to view your spending.</p>

        <form onSubmit={handleSubmit} noValidate>
          <label className="login-label" htmlFor="username">
            Username
          </label>
          <input
            id="username"
            name="username"
            type="text"
            autoComplete="username"
            className="login-input"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            disabled={isSubmitting}
            required
          />

          <label className="login-label" htmlFor="password">
            Password
          </label>
          <input
            id="password"
            name="password"
            type="password"
            autoComplete="current-password"
            className="login-input"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            disabled={isSubmitting}
            required
          />

          {error && (
            <p className="login-error" role="alert">
              {error}
            </p>
          )}

          <button type="submit" className="login-button" disabled={isSubmitting}>
            {isSubmitting ? "Signing in…" : "Sign in"}
          </button>
        </form>
      </div>
    </div>
  );
}