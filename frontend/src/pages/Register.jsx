import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { registerUser } from "../api/user";
import { extractApiError } from "../utils/formatters";
import {
  AlertCircleIcon,
  BrandMarkIcon,
  CheckCircleIcon,
} from "../components/Icons";

function Register() {
  const navigate = useNavigate();

  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (loading) return;

    setError("");
    setSuccess("");
    setLoading(true);

    try {
      await registerUser({
        name: name.trim(),
        email: email.trim(),
        password,
      });

      setSuccess("Account created successfully. Redirecting to sign in...");
      setTimeout(() => {
        navigate("/login", { replace: true });
      }, 1200);
    } catch (err) {
      setError(extractApiError(err, "Unable to create account."));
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
            <h1>Create your account</h1>
            <p>
              Start preparing with evidence-backed job matching and mock
              interviews.
            </p>
          </div>

          {error && (
            <div className="alert alert-error" role="alert">
              <AlertCircleIcon size={17} />
              <div className="alert-content">{error}</div>
            </div>
          )}

          {success && (
            <div className="alert alert-success" role="status">
              <CheckCircleIcon size={17} />
              <div className="alert-content">{success}</div>
            </div>
          )}

          <form onSubmit={handleSubmit} className="stack-md">
            <div className="field">
              <label htmlFor="register-name">Full name</label>
              <input
                id="register-name"
                className="input"
                type="text"
                placeholder="Alex Chen"
                value={name}
                onChange={(e) => setName(e.target.value)}
                autoComplete="name"
                required
              />
            </div>

            <div className="field">
              <label htmlFor="register-email">Email address</label>
              <input
                id="register-email"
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
              <label htmlFor="register-password">Password</label>
              <input
                id="register-password"
                className="input"
                type="password"
                placeholder="Create a password (min. 6 characters)"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoComplete="new-password"
                minLength={6}
                required
              />
            </div>

            <button
              type="submit"
              className="btn btn-primary btn-lg btn-block"
              disabled={loading || Boolean(success)}
            >
              {loading ? (
                <>
                  <span className="spinner spinner-sm" aria-hidden="true" />
                  Creating account...
                </>
              ) : (
                "Create account"
              )}
            </button>
          </form>

          <p className="auth-footer">
            Already have an account? <Link to="/login">Sign in</Link>
          </p>
        </div>
      </div>
    </div>
  );
}

export default Register;
