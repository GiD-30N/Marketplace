// Wrap a seller-only page in this. It sends people where they need to go:
//   not logged in -> /login (and back here afterwards)
//   no store yet  -> /sell (open one first)
import { Navigate, useLocation } from "react-router-dom";
import { useAuth } from "../AuthContext.jsx";

export default function RequireSeller({ children }) {
  const { user, ready } = useAuth();
  const location = useLocation();

  if (!ready) return <p className="muted">Loading...</p>;
  if (!user) {
    const here = encodeURIComponent(location.pathname + location.search);
    return <Navigate to={`/login?next=${here}`} replace />;
  }
  if (!user.store) return <Navigate to="/sell" replace />;
  return children;
}
