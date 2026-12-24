import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { loginUser } from "../api/auth";
import { clearCachedUser } from "../api/user";
import { extractApiError } from "../utils/formatters";
import { AlertCircleIcon, BrandMarkIcon } from "../components/Icons";

function Login() {
  const navigate = useNavigate();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (loading) return;

    setError("");
    setLoading(true);

    try {
      const data = await loginUser(email.trim(), password);
      clearCachedUser();
      localStorage.setItem("access_token", data.access_token);
      navigate("/dashboard", { replace: true });
    } catch (err) {
      setError(extractApiError(err, "Unable to log in. Please try again."));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="auth-page">
      <div className="auth-shell">
        <div className="auth-brand">
          <span className="brand-logo">
            <BrandMarkIcon size={20} />
          </span>
          <span className="brand-wordmark" style={{ fontSize: 22 }}>
            InterviewIQ
          </span>
        </div>

        <div className="auth-card">
          <div className="auth-heading">
            <h1>Sign in to your workspace</h1>
            <p>
              Evidence-based resume analysis, job matching, and personalized
              interview preparation.
            </p>
          </div>

          {error && (
            <div className="alert alert-error" role="alert">
              <AlertCircleIcon size={17} />
              <div className="alert-content">{error}</div>
            </div>
          )}

          <form onSubmit={handleSubmit} className="stack-md">
            <div className="field">
              <label htmlFor="login-email">Email address</label>
              <input
                id="login-email"
                className="input"
                type="email"
                placeholder="you@example.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                autoComplete="email"
                required
              />
            </div>

            <div className="field">
              <label htmlFor="login-password">Password</label>
              <input
                id="login-password"
                className="input"
                type="password"
                placeholder="Enter your password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoComplete="current-password"
                required
              />
            </div>

            <button
              type="submit"
              className="btn btn-primary btn-lg btn-block"
              disabled={loading}
            >
              {loading ? (
                <>
                  <span className="spinner spinner-sm" aria-hidden="true" />
                  Signing in...
                </>
              ) : (
                "Sign in"
              )}
            </button>
          </form>

          <p className="auth-footer">
            Don&apos;t have an account? <Link to="/register">Create one</Link>
          </p>
        </div>

        <p className="auth-trust-note">
          AI evaluation runs locally against your own resumes and job descriptions.
        </p>
      </div>
    </div>
  );
}

export default Login;
