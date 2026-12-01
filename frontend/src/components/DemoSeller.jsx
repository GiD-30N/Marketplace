// "Try the seller side": a sandbox seller account, no sign-up needed
// (backend: store/demo.py). Only that visitor sees the demo store, nobody can
// buy from it, and it's deleted after 24 hours.
//
//   <TryDemoButton />  starts a sandbox and opens the seller dashboard
//   <DemoBanner />     the strip on every page while in the sandbox:
//     [DEMO] You're trying the seller side. Only you can see ...   [Leave demo]
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../AuthContext.jsx";

export const inDemo = (user) => Boolean(user?.store?.is_demo);

export function TryDemoButton({ className = "button secondary", children = "Try the seller side" }) {
  const { startDemoSeller } = useAuth();
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function start() {
    setBusy(true);
    setError("");
    try {
      await startDemoSeller();
      navigate("/dashboard", { replace: true });
    } catch (e) {
      setError(
        e.status === 429
          ? "Too many demo stores from this network. Try again in an hour."
          : "Couldn't open a demo store. Please try again."
      );
      setBusy(false);
    }
  }

  return (
    <>
      <button type="button" className={className} onClick={start} disabled={busy}>
        {busy ? "Opening your demo store..." : children}
      </button>
      {error && <p className="field-error" role="alert">{error}</p>}
    </>
  );
}

export function DemoBanner() {
  const { user, logOut } = useAuth();
  const navigate = useNavigate();
  if (!inDemo(user)) return null;

  async function leave() {
    await logOut();
    navigate("/", { replace: true });
  }

  return (
    <div className="demo-banner" role="status">
      <span className="demo-pill">Demo</span>
      <p>
        You're trying the seller side. Only you can see this store, nobody can buy from it, and
        it's deleted after 24 hours.
      </p>
      <button type="button" className="demo-leave" onClick={leave}>Leave demo</button>
    </div>
  );
}
