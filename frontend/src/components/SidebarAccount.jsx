// The account section at the top of the phone drawer (the header's account
// button is hidden on phones, see styles.css). Desktop keeps AccountMenu.
//   Logged out: [Log in] [Create account], Help & support
//   Logged in:  [(photo) Ada  ▾]  <- tap to show or hide:
//               My orders, seller links, Settings, Help & support, Log out
// Folded by default, so the drawer opens on the shopping links.
import { useState } from "react";
import { NavLink, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../AuthContext.jsx";
import Avatar from "./Avatar.jsx";

const tabClass = ({ isActive }) => (isActive ? "side-tab active" : "side-tab");

export default function SidebarAccount() {
  const { user, ready, logOut } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);

  if (!ready) return null;

  if (!user) {
    // Come back to this page afterwards (but not to /login itself).
    const here = location.pathname + location.search;
    const next = ["/login", "/signup"].includes(location.pathname)
      ? ""
      : `?next=${encodeURIComponent(here)}`;
    return (
      <div className="side-account">
        <p className="side-account-hint">Log in to shop and track your orders.</p>
        <div className="side-account-buttons">
          <NavLink to={`/login${next}`} className="button">Log in</NavLink>
          <NavLink to={`/signup${next}`} className="button secondary">Create account</NavLink>
        </div>
        <NavLink to="/help" className={tabClass}>Help & support</NavLink>
      </div>
    );
  }

  return (
    <div className="side-account">
      <button
        type="button"
        className="side-account-toggle"
        aria-expanded={open}
        aria-controls="side-account-links"
        onClick={() => setOpen((o) => !o)}
      >
        <Avatar user={user} size={40} />
        <span className="side-account-who">
          <span className="side-account-name">{user.name}</span>
          <span className="side-account-email">{user.email}</span>
        </span>
        <span className={open ? "chevron open" : "chevron"} aria-hidden="true">▾</span>
      </button>

      <div id="side-account-links" className="side-account-links" hidden={!open}>
        <NavLink to="/orders" className={tabClass}>My orders</NavLink>
        {user.store ? (
          <>
            <NavLink to="/dashboard" end className={tabClass}>Seller dashboard</NavLink>
            <NavLink to="/dashboard/orders" className={tabClass}>Orders to send</NavLink>
            <NavLink to="/dashboard/income" className={tabClass}>Income</NavLink>
          </>
        ) : (
          <NavLink to="/sell" className={tabClass}>
            {user.seller_application === "pending"
              ? "Seller application: in review"
              : user.seller_application === "rejected"
                ? "Seller application: see result"
                : "Become a seller"}
          </NavLink>
        )}
        <NavLink to="/settings" className={tabClass}>Settings</NavLink>
        <NavLink to="/help" className={tabClass}>Help & support</NavLink>
        <button
          type="button"
          className="side-tab side-logout"
          onClick={async () => {
            await logOut();
            navigate("/");
          }}
        >
          Log out
        </button>
      </div>
    </div>
  );
}
