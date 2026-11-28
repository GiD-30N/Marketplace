// "Continue with Google" / "Sign up with Google".
//
// Google draws this button itself (their rules for how it looks), using
// their script from accounts.google.com. When someone picks their Google
// account, Google calls onCredential with a signed "credential", which we
// send to the backend to check (see backend/accounts/google.py).
//
// Needs VITE_GOOGLE_CLIENT_ID in frontend/.env.local (see README).
// Without it, the button doesn't show and the email form still works.
import { useEffect, useRef, useState } from "react";

const CLIENT_ID = import.meta.env.VITE_GOOGLE_CLIENT_ID;
const SCRIPT_URL = "https://accounts.google.com/gsi/client";

export const googleEnabled = Boolean(CLIENT_ID);

// Load Google's script once, however many buttons ask for it.
let scriptPromise = null;
function loadGoogleScript() {
  scriptPromise ??= new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = SCRIPT_URL;
    script.async = true;
    script.onload = resolve;
    script.onerror = () => {
      scriptPromise = null; // let a later visit try again
      reject(new Error("Could not load Google sign-in"));
    };
    document.head.appendChild(script);
  });
  return scriptPromise;
}

// The current light/dark theme (set on <html> by ThemeToggle), kept up to
// date so Google's button can be redrawn to match when it changes.
function useTheme() {
  const [theme, setTheme] = useState(() => document.documentElement.dataset.theme);
  useEffect(() => {
    const observer = new MutationObserver(() => setTheme(document.documentElement.dataset.theme));
    observer.observe(document.documentElement, { attributeFilter: ["data-theme"] });
    return () => observer.disconnect();
  }, []);
  return theme;
}

export default function GoogleButton({ mode, onCredential }) {
  const boxRef = useRef(null);
  const [failed, setFailed] = useState(false);
  const theme = useTheme();
  // Keep the latest callback without re-drawing the button each render.
  const callbackRef = useRef(onCredential);
  callbackRef.current = onCredential;

  useEffect(() => {
    if (!CLIENT_ID) return;
    let cancelled = false;
    loadGoogleScript()
      .then(() => {
        if (cancelled || !boxRef.current) return;
        window.google.accounts.id.initialize({
          client_id: CLIENT_ID,
          callback: (response) => callbackRef.current(response.credential),
        });
        boxRef.current.replaceChildren(); // clear the old button before redrawing
        window.google.accounts.id.renderButton(boxRef.current, {
          // Google's own dark style on our dark theme, white otherwise
          theme: theme === "dark" ? "filled_black" : "outline",
          size: "large",
          shape: "pill",
          text: mode === "signup" ? "signup_with" : "continue_with",
          width: Math.min(boxRef.current.offsetWidth || 360, 400),
        });
      })
      .catch(() => !cancelled && setFailed(true));
    return () => {
      cancelled = true;
    };
  }, [mode, theme]);

  if (!CLIENT_ID) return null;
  if (failed) {
    return <p className="muted field-hint">Google sign-in couldn't load. Use your email below.</p>;
  }
  return <div className="google-button" ref={boxRef} />;
}
