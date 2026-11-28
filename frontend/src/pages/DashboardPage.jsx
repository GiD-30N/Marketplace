// /dashboard: the seller's products, with Add, Edit and Hide/Show.
//
//   Ada's Cakes                       [View my store]  [+ Add product]
//   [photo] Chocolate Cake    ₦15,000    8 left     [Hide]  [Edit]
//   [photo] Meat Pie (4)      ₦4,000     Sold out   [Hide]  [Edit]
//   [photo] Old Cake  HIDDEN  ₦9,000     3 left     [Show]  [Edit]
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  formErrors, formatPrice, getMyProducts, getPayoutAccount, getSellerOrders, updateProduct,
} from "../api.js";
import SellerStanding from "../components/SellerStanding.jsx";
import { useAuth } from "../AuthContext.jsx";

export default function DashboardPage() {
  const { user } = useAuth();
  const [products, setProducts] = useState(null); // null = still loading
  const [error, setError] = useState(null);
  const [busyId, setBusyId] = useState(null); // the product being hidden/shown

  const [toSend, setToSend] = useState(0); // paid orders waiting to be sent
  const [hasPayout, setHasPayout] = useState(true); // assume yes until we know (no flash)

  useEffect(() => {
    getPayoutAccount()
      .then(() => setHasPayout(true))
      .catch((err) => setHasPayout(err.status !== 404));
    getMyProducts()
      .then(setProducts)
      .catch(() => setError("Could not load your products. Is the backend running?"));
    getSellerOrders()
      .then((orders) => setToSend(orders.filter((o) => o.status === "paid").length))
      .catch(() => {});
  }, []);

  async function toggleHidden(product) {
    setBusyId(product.id);
    try {
      const saved = await updateProduct(product.id, { is_active: !product.is_active });
      setProducts((list) => list.map((p) => (p.id === saved.id ? saved : p)));
    } catch (err) {
      // e.g. the new-seller limit on products showing at once
      setError(formErrors(err).is_active ?? `Could not update "${product.name}". Please try again.`);
    } finally {
      setBusyId(null);
    }
  }

  const visible = products?.filter((p) => p.is_active).length ?? 0;

  return (
    <div className="dashboard">
      <div className="dashboard-head">
        <div>
          <p className="muted dashboard-kicker">Seller dashboard</p>
          <h1>{user.store.name}</h1>
          {products && (
            <p className="muted">
              {products.length} {products.length === 1 ? "product" : "products"}
              {products.length > visible && ` · ${products.length - visible} hidden from buyers`}
            </p>
          )}
        </div>
        <div className="dashboard-actions">
          <Link className="button small secondary" to="/dashboard/orders">
            Orders
          </Link>
          <Link className="button small secondary" to="/dashboard/income">
            Income
          </Link>
          <Link className="button small secondary" to="/dashboard/payout">
            Payouts
          </Link>
          <Link className="button small secondary" to={`/stores/${user.store.slug}`}>
            View my store
          </Link>
          <Link className="button small" to="/dashboard/products/new">
            + Add product
          </Link>
        </div>
      </div>

      {toSend > 0 && (
        <Link to="/dashboard/orders" className="orders-banner">
          <strong>
            {toSend} paid {toSend === 1 ? "order" : "orders"} to send
          </strong>
          <span>View orders →</span>
        </Link>
      )}

      {!hasPayout && (
        <Link to="/dashboard/payout" className="orders-banner">
          <strong>Add your bank account to get paid automatically</strong>
          <span>Set up payouts →</span>
        </Link>
      )}

      {/* Limits for new sellers, and how to lift them. Reloads when products are shown/hidden. */}
      <SellerStanding refreshKey={visible} />

      {error && <p className="error" role="alert">{error}</p>}
      {!products && !error && <p className="muted">Loading...</p>}

      {products?.length === 0 && (
        <div className="empty-state">
          <p>You haven't added any products yet.</p>
          <Link className="button" to="/dashboard/products/new">
            Add your first product
          </Link>
        </div>
      )}

      {products?.length > 0 && (
        <ul className="seller-list">
          {products.map((p) => (
            <li key={p.id} className={p.is_active ? "seller-row" : "seller-row hidden-product"}>
              <div className="seller-thumb">
                {p.image_url ? <img src={p.image_url} alt="" loading="lazy" /> : <span>No photo</span>}
              </div>
              <div className="seller-main">
                <p className="seller-name">
                  {p.name}
                  {!p.is_active && <span className="tag">Hidden</span>}
                </p>
                <p className="muted seller-meta">
                  {p.category_name ?? "No category"}
                  {p.pack_size > 1 && ` · pack of ${p.pack_size} ${p.pack_unit}`}
                </p>
              </div>
              <p className="seller-price">{formatPrice(p.price)}</p>
              <p className={p.stock === 0 ? "seller-stock out" : "seller-stock"}>
                {p.stock === 0 ? "Sold out" : `${p.stock} left`}
              </p>
              <div className="seller-buttons">
                <button
                  type="button"
                  className="button small secondary"
                  onClick={() => toggleHidden(p)}
                  disabled={busyId === p.id}
                  title={p.is_active ? "Stop showing this to buyers" : "Show this to buyers again"}
                >
                  {p.is_active ? "Hide" : "Show"}
                </button>
                <Link className="button small secondary" to={`/dashboard/products/${p.id}`}>
                  Edit
                </Link>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
