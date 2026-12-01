// Side navigation shown on every page:
//   Shop       -> All products, Cart
//   Sell       -> "Try the seller side" (logged out only, a sandbox store)
//   Favourites -> stores the user starred
//   Recommended stores -> a search box, then every store: best rated first,
//                 lifted a little for stores this buyer visits often
//                 (StoresContext.jsx)
// NavLink is like Link, but it knows when its page is the one being shown,
// so we can highlight the current tab.
import { useState } from "react";
import { NavLink } from "react-router-dom";
import { formatCount } from "../api.js";
import { useAuth } from "../AuthContext.jsx";
import { useCart } from "../CartContext.jsx";
import { TryDemoButton } from "./DemoSeller.jsx";
import { useStores } from "../StoresContext.jsx";
import FavouriteButton from "./FavouriteButton.jsx";
import SidebarAccount from "./SidebarAccount.jsx";
import Stars from "./Stars.jsx";

const tabClass = ({ isActive }) => (isActive ? "side-tab active" : "side-tab");

// Logged out: a way to see the seller side without signing up (a sandbox store).
function SellSection() {
  const { user, ready } = useAuth();
  if (!ready || user) return null;
  return (
    <>
      <p className="side-heading">Sell</p>
      <TryDemoButton className="side-tab side-tab-button">
        Try the seller side <span className="demo-pill">Demo</span>
      </TryDemoButton>
    </>
  );
}

function StoreTab({ store, rank }) {
  return (
    <div className="store-tab">
      <NavLink to={`/stores/${store.slug}`} className={tabClass}>
        {rank && <span className="rank">{rank}</span>}
        <span className="store-tab-name">{store.name}</span>
        <Stars value={store.avg_overall} count={store.rating_count} compact />
        {/* How much they've sold puts the stars in context. Hidden at 0. */}
        {store.sold_count > 0 && (
          <span className="store-tab-sold" title={`${formatCount(store.sold_count)} sold`}>
            {formatCount(store.sold_count)} sold
          </span>
        )}
      </NavLink>
      <FavouriteButton slug={store.slug} name={store.name} />
    </div>
  );
}

export default function Sidebar({ open }) {
  const { stores, isFavourite } = useStores();
  const { count } = useCart();
  const [query, setQuery] = useState("");
  const favourites = stores.filter((s) => isFavourite(s.slug));

  // Seller search: match the store name or its location, ignoring case.
  // The rank is worked out before filtering, so a store keeps its real
  // position (e.g. #3) even when it's the only match.
  const q = query.trim().toLowerCase();
  const ranked = stores
    .map((store, i) => ({ store, rank: i + 1 }))
    .filter(
      ({ store }) =>
        !q || store.name.toLowerCase().includes(q) || store.location.toLowerCase().includes(q)
    );

  return (
    <nav id="sidebar" className="sidebar" aria-label="Main" inert={!open}>
      {/* Phones only (the header has the account button on bigger screens) */}
      <div className="side-account-wrap">
        <SidebarAccount />
      </div>

      <p className="side-heading">Shop</p>
      {/* `end` means only exactly "/" counts as active, not every URL */}
      <NavLink to="/" end className={tabClass}>
        All products
      </NavLink>
      <NavLink to="/cart" className={tabClass}>
        <span className="store-tab-name">Cart</span>
        {count > 0 && <span className="side-count">{count}</span>}
      </NavLink>
      <NavLink to="/buyer-protection" className={tabClass}>
        Buyer Protection
      </NavLink>

      <SellSection />

      <p className="side-heading">Favourites</p>
      {favourites.length === 0 ? (
        <p className="side-empty">Tap ☆ next to a store to save it here.</p>
      ) : (
        favourites.map((store) => <StoreTab key={store.slug} store={store} />)
      )}

      <p className="side-heading">Recommended stores</p>
      <div className="seller-search">
        <span className="search-icon" aria-hidden="true">⌕</span>
        <input
          type="search"
          placeholder="Search sellers..."
          aria-label="Search sellers by name or location"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
      </div>
      {ranked.map(({ store, rank }) => (
        <StoreTab key={store.slug} store={store} rank={rank} />
      ))}
      {q && ranked.length === 0 && <p className="side-empty">No sellers match “{query}”.</p>}
    </nav>
  );
}
