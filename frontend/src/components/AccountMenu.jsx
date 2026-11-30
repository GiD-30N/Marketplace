// The account button in the header (on phones it's in the drawer instead,
// see SidebarAccount).
//   Logged out: [(placeholder) Log in]
//   Logged in:  [(photo) Ada ▾] -> My orders, seller links (or Become a
//               seller), Settings, Help & support, Log out
import { useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../AuthContext.jsx";
import Avatar from "./Avatar.jsx";

export default function AccountMenu() {
  const { user, ready, logOut } = useAuth();
  const [open, setOpen] = useState(false);
  const menuRef = useRef(null);
  const location = useLocation();
  const navigate = useNavigate();

  // Close when clicking outside, pressing Escape, or changing page.
  useEffect(() => {
    if (!open) return;
    const onClick = (e) => menuRef.current && !menuRef.current.contains(e.target) && setOpen(false);
    const onKey = (e) => e.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", onClick);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onClick);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);
  useEffect(() => setOpen(false), [location.pathname]);

  if (!ready) return null; // don't flash "Log in" while checking

  if (!user) {
    // Come back to this page after logging in (but not to /login itself).
    const here = location.pathname + location.search;
    const next = ["/login", "/signup"].includes(location.pathname) ? "" : `?next=${encodeURIComponent(here)}`;
    return (
      <Link to={`/login${next}`} className="header-pill login-pill">
        <Avatar size={26} />
        <span className="header-pill-text">Log in</span>
      </Link>
    );
  }

  return (
    <div className="account-menu" ref={menuRef}>
      <button
        type="button"
        className="header-pill"
        aria-expanded={open}
        aria-haspopup="menu"
        aria-label={`Account: ${user.name}`}
        onClick={() => setOpen((o) => !o)}
      >
        <Avatar user={user} size={26} />
        <span className="header-pill-text">{user.name}</span>
        <span aria-hidden="true">▾</span>
      </button>

      {open && (
        <div className="account-panel" role="menu">
          <div className="account-who">
            <Avatar user={user} size={40} />
            <div>
              <p className="account-name">{user.name}</p>
              <p className="account-email">{user.email}</p>
            </div>
          </div>
          <Link role="menuitem" to="/orders">
            My orders
          </Link>
          {user.store ? (
            <>
              <Link role="menuitem" to="/dashboard">
                Seller dashboard
              </Link>
              <Link role="menuitem" to="/dashboard/orders">
                Orders to send
              </Link>
              <Link role="menuitem" to="/dashboard/income">
                Income
              </Link>
              <Link role="menuitem" to={`/stores/${user.store.slug}`}>
                My store: {user.store.name}
              </Link>
            </>
          ) : (
            <Link role="menuitem" to="/sell">
              {user.seller_application === "pending"
                ? "Seller application: in review"
                : user.seller_application === "rejected"
                  ? "Seller application: see result"
                  : "Become a seller"}
            </Link>
          )}
          <Link role="menuitem" to="/settings">
            Settings
          </Link>
          <Link role="menuitem" to="/help">
            Help & support
          </Link>
          <button
            type="button"
            role="menuitem"
            onClick={async () => {
              setOpen(false);
              await logOut();
              navigate("/");
            }}
          >
            Log out
          </button>
        </div>
      )}
    </div>
  );
}
