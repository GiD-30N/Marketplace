// The account section at the top of the phone drawer (the header's account
// button is hidden on phones, see styles.css). Desktop keeps AccountMenu.
//   Logged out: [Log in] [Create account]
//   Logged in:  Ada / ada@example.com, My orders, seller links, Log out
import { NavLink, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../AuthContext.jsx";

const tabClass = ({ isActive }) => (isActive ? "side-tab active" : "side-tab");

export default function SidebarAccount() {
  const { user, ready, logOut } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();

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
      </div>
    );
  }

  return (
    <div className="side-account">
      <p className="side-account-name">
        <span aria-hidden="true">👤</span> {user.name}
      </p>
      <p className="side-account-email">{user.email}</p>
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
  );
}
