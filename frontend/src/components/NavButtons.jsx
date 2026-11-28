// "← Back" and "Next →" buttons at the top of every page, for computers.
// (Phones already have back gestures, so styles.css hides these on small screens.)
//
// They do the same as the browser's own back/forward buttons, and only
// appear when they can be used. To know that, we use the position number
// React Router stores for each page in the browser history (history.state.idx):
//   - Back is hidden on the home page and on the first page you opened.
//   - Next is hidden when you're on the newest page you've been to.
import { useEffect, useState } from "react";
import { useLocation, useNavigate, useNavigationType } from "react-router-dom";

// Saved per browser tab, so a page refresh doesn't forget it.
const FURTHEST_KEY = "furthestHistoryIdx";

export default function NavButtons() {
  const navigate = useNavigate();
  const location = useLocation();
  const navigationType = useNavigationType(); // "PUSH" = clicked a link, "POP" = back/next
  const [position, setPosition] = useState({ current: 0, furthest: 0 });

  useEffect(() => {
    const current = window.history.state?.idx ?? 0;
    const saved = Number(sessionStorage.getItem(FURTHEST_KEY) ?? 0);
    // Clicking a link wipes out any "forward" pages, like in any browser.
    const furthest = navigationType === "PUSH" ? current : Math.max(saved, current);
    sessionStorage.setItem(FURTHEST_KEY, String(furthest));
    setPosition({ current, furthest });
  }, [location, navigationType]);

  // The home page is the starting point, so it never shows Back.
  const isHome = location.pathname === "/";
  const showBack = !isHome && position.current > 0;
  const showNext = position.current < position.furthest;

  // Buttons only appear when they can be used; with neither, show nothing.
  if (!showBack && !showNext) return null;

  return (
    <div className="nav-buttons">
      {showBack && (
        <button type="button" className="nav-button" onClick={() => navigate(-1)}>
          ← Back
        </button>
      )}
      {showNext && (
        <button type="button" className="nav-button next" onClick={() => navigate(1)}>
          Next →
        </button>
      )}
    </div>
  );
}
