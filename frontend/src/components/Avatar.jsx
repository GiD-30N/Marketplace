// A user's picture: their Google profile photo if they signed in with
// Google, otherwise a plain placeholder figure. Also used logged out.
import { useState } from "react";

function Picture({ url, size }) {
  const [broken, setBroken] = useState(false); // e.g. the photo was removed from Google
  const style = { width: size, height: size };

  if (url && !broken) {
    return (
      <img
        className="avatar"
        src={url}
        alt=""
        style={style}
        // Google's photo links refuse requests that say which site they came from
        referrerPolicy="no-referrer"
        onError={() => setBroken(true)}
      />
    );
  }
  return (
    <span className="avatar avatar-placeholder" style={style} aria-hidden="true">
      <svg viewBox="0 0 24 24" focusable="false">
        <circle cx="12" cy="9" r="4" />
        <path d="M4.5 20.5c1.4-3.9 4.3-6 7.5-6s6.1 2.1 7.5 6" />
      </svg>
    </span>
  );
}

export default function Avatar({ user = null, size = 28 }) {
  const url = user?.avatar_url || "";
  // key: a new photo gets a fresh try even if the old one failed
  return <Picture key={url} url={url} size={size} />;
}
