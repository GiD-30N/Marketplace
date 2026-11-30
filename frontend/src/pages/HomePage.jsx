// "/" — search box, filter menu, and the product grid.
//
// The search and filters live in the page address, e.g.
//   /?category=fresh-produce&in_stock=1&sort=price_low
// so ← Back undoes a filter, and a filtered page can be shared as a link.
// The buyer's location is NOT in the address (it's private); it comes
// from BuyerLocation.jsx.
import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { getCategories, getProducts } from "../api.js";
import { useBuyerLocation } from "../BuyerLocation.jsx";
import FilterBar, { DEFAULT_SORT, SORT_OPTIONS } from "../components/FilterBar.jsx";
import ProductCard from "../components/ProductCard.jsx";
import { useStores } from "../StoresContext.jsx";

export default function HomePage() {
  const { position } = useBuyerLocation();
  const [params, setParams] = useSearchParams();
  const search = params.get("search") ?? "";
  const category = params.get("category") ?? "";
  const inStock = params.get("in_stock") === "1";
  // Use the sort in the address if it's valid right now, else the default.
  // ("Nearest first" isn't valid until we know where the buyer is.)
  const sortParam = params.get("sort");
  const sortOption = SORT_OPTIONS.find((o) => o.value === sortParam);
  const sort = sortOption && (position || !sortOption.needsLocation) ? sortParam : DEFAULT_SORT;

  const [categories, setCategories] = useState([]);
  const { visitsParam } = useStores();
  const [products, setProducts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    getCategories().then(setCategories).catch(() => setCategories([]));
  }, []);

  // Runs when the page loads, and again whenever a filter or the location changes.
  const lat = position?.lat;
  const lng = position?.lng;
  useEffect(() => {
    // If the filters change again before this answer arrives, ignore it,
    // so a slow old answer can't replace a newer one.
    let outdated = false;
    setLoading(true);
    setError(null);
    const where = lat != null ? { lat, lng } : null;
    getProducts(
      {
        search,
        category,
        in_stock: inStock ? "1" : "",
        sort: sort === DEFAULT_SORT ? "" : sort,
        // Stores this buyer visits often rank higher in "Recommended"
        visits: sort === "recommended" ? visitsParam : "",
      },
      where
    )
      .then((data) => !outdated && setProducts(data))
      .catch(() => !outdated && setError("Could not load products. Is the backend running?"))
      .finally(() => !outdated && setLoading(false));
    return () => {
      outdated = true; // React runs this when the filters change
    };
  }, [search, category, inStock, sort, lat, lng, visitsParam]);

  // Change one value in the address and keep the others.
  // `replace` is for typing: it doesn't add a history step per letter.
  const setParam = (key, value, replace = false) => {
    setParams(
      (current) => {
        const next = new URLSearchParams(current);
        if (value) next.set(key, value);
        else next.delete(key);
        return next;
      },
      { replace }
    );
  };

  const categoryName = categories.find((c) => c.slug === category)?.name;
  const anyFilter = search || category || inStock || sortParam;

  // What the list is sorted by, in words, for the line above the grid.
  const orderText = {
    recommended: position
      ? "best rated sellers near you first"
      : "best rated sellers first. Set your location to see sellers near you",
    nearest: "nearest first",
    top_rated: "best rated sellers first",
    price_low: "cheapest first",
    price_high: "most expensive first",
    newest: "newest first",
  }[sort];

  return (
    <>
      <section className="hero">
        <h1>Shop from local sellers</h1>
        <p className="hero-sub">Cakes, fabrics, gadgets and fresh food from people near you.</p>
        <div className="search-box">
          <span className="search-icon" aria-hidden="true">⌕</span>
          <input
            className="search"
            type="search"
            placeholder="Search products..."
            aria-label="Search products"
            value={search}
            onChange={(e) => setParam("search", e.target.value, true)}
          />
        </div>
      </section>

      <FilterBar
        categories={categories}
        filters={{ category, inStock, sort }}
        hasLocation={Boolean(position)}
        onChange={setParam}
      />

      {error && <p className="error">{error}</p>}
      {!error && !loading && (
        <div className="result-row">
          <p className="result-count muted">
            {products.length} {products.length === 1 ? "product" : "products"}
            {categoryName && ` in ${categoryName}`}
            {search && ` matching “${search}”`}
            {inStock && ", in stock"}
            {products.length > 1 && ` · ${orderText}`}
          </p>
          {anyFilter && (
            <button type="button" className="link-button" onClick={() => setParams({})}>
              Clear filters
            </button>
          )}
        </div>
      )}
      {loading && <p className="muted">Loading...</p>}
      {!loading && !error && products.length === 0 && (
        <p className="empty-state">No products found. Try another category or search.</p>
      )}

      <div className="product-grid">
        {products.map((p) => (
          <ProductCard key={p.id} product={p} />
        ))}
      </div>
    </>
  );
}
