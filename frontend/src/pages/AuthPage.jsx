// /login and /signup. One form that shows a name box only when signing up.
//
// After success, the buyer goes back to where they were heading:
// /login?next=/sell takes them to /sell. Only paths on this site are allowed,
// so a link can't send people off to another website.
import { useState } from "react";
import { Link, Navigate, useNavigate, useSearchParams } from "react-router-dom";
import { formErrors } from "../api.js";
import { useAuth } from "../AuthContext.jsx";
import { TryDemoButton } from "../components/DemoSeller.jsx";
import GoogleButton, { googleEnabled } from "../components/GoogleButton.jsx";

const safeNext = (next) => (next && next.startsWith("/") && !next.startsWith("//") ? next : "/");

export default function AuthPage({ mode }) {
  const signingUp = mode === "signup";
  const { user, signUp, logIn, googleLogIn } = useAuth();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const next = safeNext(params.get("next"));
  // Sent here by "Add to cart" while logged out (see ProductPage).
  const forCart = params.get("reason") === "cart";

  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState({});
  const [sending, setSending] = useState(false);

  // Already logged in (e.g. pressed Back after logging in): carry on.
  if (user && !sending) return <Navigate to={next} replace />;

  async function handleSubmit(e) {
    e.preventDefault();
    setSending(true);
    setErrors({});
    try {
      if (signingUp) await signUp(name, email, password);
      else await logIn(email, password);
      navigate(next, { replace: true });
    } catch (error) {
      setErrors(formErrors(error));
      setSending(false);
    }
  }

  // Google works for both: a new email gets an account, a known one logs in.
  async function handleGoogle(credential) {
    setSending(true);
    setErrors({});
    try {
      await googleLogIn(credential);
      navigate(next, { replace: true });
    } catch (error) {
      setErrors(formErrors(error));
      setSending(false);
    }
  }

  // Keep ?next= (and why they came) when switching between log in and sign up.
  const keep = new URLSearchParams();
  if (next !== "/") keep.set("next", next);
  if (forCart) keep.set("reason", "cart");
  const otherLink = `${signingUp ? "/login" : "/signup"}${keep.size ? `?${keep}` : ""}`;

  return (
    <div className="form-page">
      <form className="form-card" onSubmit={handleSubmit} noValidate>
        <h1>{signingUp ? "Create your account" : "Log in"}</h1>
        {forCart ? (
          <p className="auth-reason" role="status">
            {signingUp ? (
              "Create a free account to add items to your cart. We'll bring you back to the product."
            ) : (
              <>
                Log in to add items to your cart. New here?{" "}
                <Link to={otherLink}>Create an account</Link> instead.
              </>
            )}
          </p>
        ) : (
          <p className="muted">
            {signingUp
              ? "Shop from local sellers, or open your own store."
              : "Welcome back."}
          </p>
        )}

        {googleEnabled && (
          <>
            <GoogleButton mode={mode} onCredential={handleGoogle} />
            <div className="or-divider" aria-hidden="true">
              <span>or {signingUp ? "sign up" : "log in"} with email</span>
            </div>
          </>
        )}

        {signingUp && (
          <Field label="Your name" error={errors.name}>
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              autoComplete="name"
              required
            />
          </Field>
        )}

        <Field label="Email" error={errors.email}>
          <input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            autoComplete="email"
            required
          />
        </Field>

        <Field
          label="Password"
          error={errors.password}
          hint={signingUp ? "At least 8 characters. Not just numbers." : null}
        >
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete={signingUp ? "new-password" : "current-password"}
            required
          />
        </Field>

        {errors.form && (
          <p className="error form-error" role="alert">
            {errors.form}
            {!signingUp && (
              <>
                {" "}No account yet? <Link to={otherLink}>Create one</Link>.
              </>
            )}
          </p>
        )}

        <button className="button" disabled={sending}>
          {sending ? "Please wait..." : signingUp ? "Create account" : "Log in"}
        </button>

        <p className="muted form-switch">
          {signingUp ? "Already have an account? " : "New here? "}
          <Link to={otherLink}>{signingUp ? "Log in" : "Create an account"}</Link>
        </p>
      </form>

      <div className="form-card demo-offer">
        <p>
          <strong>Just looking around?</strong> Try the seller side with a demo store: add a
          product, see it in the shop, mark it sold out. No sign-up, and only you can see it.
        </p>
        <TryDemoButton />
      </div>
    </div>
  );
}

// A labelled input with its hint or error message underneath.
export function Field({ label, error, hint, children }) {
  return (
    <label className="field">
      <span className="field-label">{label}</span>
      {children}
      {error ? (
        <span className="field-error" role="alert">{error}</span>
      ) : (
        hint && <span className="field-hint">{hint}</span>
      )}
    </label>
  );
}
