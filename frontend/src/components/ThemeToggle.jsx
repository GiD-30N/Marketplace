// The ☀/☾ button in the header that switches between light and dark.
//
// index.html already set data-theme on <html> before the page drew (so
// there's no white flash). This button reads that, flips it, and saves the
// choice. Until someone presses it, the site follows the device setting,
// including if the device switches at sunset.
import { useEffect, useState } from "react";

const THEME_KEY = "theme";
const darkQuery = window.matchMedia("(prefers-color-scheme: dark)");

function setThemeNow(theme) {
  document.documentElement.dataset.theme = theme;
  document
    .querySelector('meta[name="theme-color"]')
    ?.setAttribute("content", theme === "dark" ? "#0b1611" : "#123d2b");
}

// Cross-fade the whole page in one go: the browser takes a picture of the old
// colours and fades it into the new ones (one image, so it stays smooth however
// many products are on screen). Browsers without View Transitions, and people
// who asked their device for less motion, just switch instantly.
function applyTheme(theme) {
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (!document.startViewTransition || reduceMotion) {
    setThemeNow(theme);
    return;
  }
  document.startViewTransition(() => setThemeNow(theme));
}

export default function ThemeToggle() {
  const [theme, setTheme] = useState(() => document.documentElement.dataset.theme || "light");

  // Follow the device setting while the person hasn't picked one.
  useEffect(() => {
    function onDeviceChange(e) {
      if (localStorage.getItem(THEME_KEY)) return;
      const next = e.matches ? "dark" : "light";
      applyTheme(next);
      setTheme(next);
    }
    darkQuery.addEventListener("change", onDeviceChange);
    return () => darkQuery.removeEventListener("change", onDeviceChange);
  }, []);

  function toggle() {
    const next = theme === "dark" ? "light" : "dark";
    localStorage.setItem(THEME_KEY, next);
    applyTheme(next);
    setTheme(next);
  }

  const label = theme === "dark" ? "Switch to light mode" : "Switch to dark mode";
  return (
    <button type="button" className="theme-toggle" onClick={toggle} aria-label={label} title={label}>
      {/* key makes the icon re-mount, so its little spin plays each time */}
      <span key={theme} className="theme-toggle-icon" aria-hidden="true">
        {theme === "dark" ? "☀" : "☾"}
      </span>
    </button>
  );
}
