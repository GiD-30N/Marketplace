// Decides which page to show for each URL, and holds the site header:
//   [☰]  [M] Marketplace                  [☾]  [👤 Ada ▾]  [🛒 Cart 3]
import { useEffect, useRef, useState } from "react";
import { Link, NavLink, Route, Routes, useLocation } from "react-router-dom";
import { useCart } from "./CartContext.jsx";
import AccountMenu from "./components/AccountMenu.jsx";
import { DemoBanner } from "./components/DemoSeller.jsx";
import NavButtons from "./components/NavButtons.jsx";
import RequireSeller from "./components/RequireSeller.jsx";
import Sidebar from "./components/Sidebar.jsx";
import ThemeToggle from "./components/ThemeToggle.jsx";
import AuthPage from "./pages/AuthPage.jsx";
import BuyerProtectionPage from "./pages/BuyerProtectionPage.jsx";
import CartPage from "./pages/CartPage.jsx";
import CheckoutCompletePage from "./pages/CheckoutCompletePage.jsx";
import CheckoutPage from "./pages/CheckoutPage.jsx";
import DashboardPage from "./pages/DashboardPage.jsx";
import HelpPage from "./pages/HelpPage.jsx";
import HomePage from "./pages/HomePage.jsx";
import IncomePage from "./pages/IncomePage.jsx";
import OrdersPage from "./pages/OrdersPage.jsx";
import PayoutPage from "./pages/PayoutPage.jsx";
import ProductFormPage from "./pages/ProductFormPage.jsx";
import ProductPage from "./pages/ProductPage.jsx";
import SellerOrdersPage from "./pages/SellerOrdersPage.jsx";
import SellPage from "./pages/SellPage.jsx";
import SettingsPage from "./pages/SettingsPage.jsx";
import StorePage from "./pages/StorePage.jsx";

// Remember whether the sidebar was open, so it stays that way after a refresh.
const SIDEBAR_KEY = "sidebarOpen";

// On phones the sidebar is a drawer that slides over the page (see styles.css,
// same width as the max-width: 700px rules there). It starts closed and
// closes again after choosing a page.
const phoneQuery = window.matchMedia("(max-width: 700px)");

function useIsPhone() {
  const [isPhone, setIsPhone] = useState(phoneQuery.matches);
  useEffect(() => {
    const onChange = (e) => setIsPhone(e.matches);
    phoneQuery.addEventListener("change", onChange);
    return () => phoneQuery.removeEventListener("change", onChange);
  }, []);
  return isPhone;
}

export default function App() {
  const { count } = useCart();
  const [sidebarOpen, setSidebarOpen] = useState(
    () => localStorage.getItem(SIDEBAR_KEY) !== "false" // open unless closed before
  );

  useEffect(() => {
    localStorage.setItem(SIDEBAR_KEY, String(sidebarOpen));
  }, [sidebarOpen]);

  const isPhone = useIsPhone();
  const [drawerOpen, setDrawerOpen] = useState(false);
  const menuOpen = isPhone ? drawerOpen : sidebarOpen;
  const toggleMenu = () =>
    isPhone ? setDrawerOpen((open) => !open) : setSidebarOpen((open) => !open);

  // Make the cart number pop when it goes up (not on first load, not when
  // something is removed). Changing `bump` re-mounts the badge, which
  // replays its CSS animation.
  const [bump, setBump] = useState(0);
  const lastCount = useRef(count);
  useEffect(() => {
    if (count > lastCount.current) setBump((b) => b + 1);
    lastCount.current = count;
  }, [count]);

  // Each page fades in when the address changes (see .page-fade).
  const { pathname, search } = useLocation();

  // Close the drawer after choosing a page, and on Escape. While it's open
  // the page behind it doesn't scroll.
  useEffect(() => setDrawerOpen(false), [pathname, search]);
  useEffect(() => {
    if (!isPhone || !drawerOpen) return;
    const onKey = (e) => e.key === "Escape" && setDrawerOpen(false);
    document.addEventListener("keydown", onKey);
    document.body.classList.add("drawer-open");
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.classList.remove("drawer-open");
    };
  }, [isPhone, drawerOpen]);

  return (
    <>
      <header className="site-header">
        <button
          type="button"
          className="menu-button"
          onClick={toggleMenu}
          aria-expanded={menuOpen}
          aria-controls="sidebar"
          aria-label={menuOpen ? "Hide menu" : "Show menu"}
          title={menuOpen ? "Hide menu" : "Show menu"}
        >
          ☰
        </button>
        <Link to="/" className="logo">
          <span className="logo-mark" aria-hidden="true">M</span>
          Marketplace
        </Link>
        <div className="header-actions">
          <ThemeToggle />
          <AccountMenu />
          <NavLink to="/cart" className="cart-link" aria-label={`Cart, ${count} items`}>
            <span aria-hidden="true">🛒</span>
            <span className="cart-link-text">Cart</span>
            {count > 0 && (
              <span key={bump} className={bump ? "cart-count bump" : "cart-count"}>
                {count > 99 ? "99+" : count}
              </span>
            )}
          </NavLink>
        </div>
      </header>

      <div className={menuOpen ? "layout" : "layout sidebar-hidden"}>
        <Sidebar open={menuOpen} />
        {/* Phones: tapping the dimmed page closes the drawer */}
        {isPhone && (
          <div
            className={drawerOpen ? "drawer-backdrop visible" : "drawer-backdrop"}
            onClick={() => setDrawerOpen(false)}
            aria-hidden="true"
          />
        )}
        <main className="content">
          <DemoBanner />
          <NavButtons />
          <div key={pathname} className="page-fade">
            <Routes>
              <Route path="/" element={<HomePage />} />
              <Route path="/products/:id" element={<ProductPage />} />
              <Route path="/stores/:slug" element={<StorePage />} />
              <Route path="/cart" element={<CartPage />} />
              <Route path="/checkout" element={<CheckoutPage />} />
              {/* Paystack sends buyers back here after paying */}
              <Route path="/checkout/complete" element={<CheckoutCompletePage />} />
              <Route path="/orders" element={<OrdersPage />} />
              <Route path="/buyer-protection" element={<BuyerProtectionPage />} />
              <Route path="/settings" element={<SettingsPage />} />
              <Route path="/help" element={<HelpPage />} />
              <Route path="/login" element={<AuthPage key="login" mode="login" />} />
              {/* key: a fresh form when switching between the two */}
              <Route path="/signup" element={<AuthPage key="signup" mode="signup" />} />
              <Route path="/sell" element={<SellPage />} />
              {/* Seller dashboard: only for logged-in users with a store */}
              <Route path="/dashboard" element={<RequireSeller><DashboardPage /></RequireSeller>} />
              <Route
                path="/dashboard/products/new"
                element={<RequireSeller><ProductFormPage key="new" /></RequireSeller>}
              />
              <Route
                path="/dashboard/products/:id"
                element={<RequireSeller><ProductFormPage /></RequireSeller>}
              />
              <Route
                path="/dashboard/orders"
                element={<RequireSeller><SellerOrdersPage /></RequireSeller>}
              />
              <Route
                path="/dashboard/payout"
                element={<RequireSeller><PayoutPage /></RequireSeller>}
              />
              <Route
                path="/dashboard/income"
                element={<RequireSeller><IncomePage /></RequireSeller>}
              />
              <Route
                path="*"
                element={
                  <div className="cart-empty">
                    <p className="cart-empty-icon" aria-hidden="true">🧭</p>
                    <h1>Page not found</h1>
                    <p className="muted">This link may be old, or the page has moved.</p>
                    <Link to="/" className="button">Back to the shop</Link>
                  </div>
                }
              />
            </Routes>
          </div>
        </main>
      </div>
    </>
  );
}
