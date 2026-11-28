// /orders: the buyer's paid orders.
//   Paid / On its way  -> [I've received it]
//   Delivered          -> rate the seller (once)
import { useEffect, useState } from "react";
import { Link, Navigate } from "react-router-dom";
import { confirmReceived, formErrors, formatPrice, getMyOrders, reportProblem } from "../api.js";
import { useAuth } from "../AuthContext.jsx";
import { useStores } from "../StoresContext.jsx";
import RatingForm from "../components/RatingForm.jsx";

export default function OrdersPage() {
  const { user, ready } = useAuth();
  const { refreshStores } = useStores();
  const [orders, setOrders] = useState(null);
  const [error, setError] = useState(null);
  const [busyId, setBusyId] = useState(null);
  const [problemFor, setProblemFor] = useState(null); // order id with the "what went wrong" box open
  const [problemNote, setProblemNote] = useState("");

  const load = () =>
    getMyOrders()
      .then(setOrders)
      .catch(() => setError("Could not load your orders. Is the backend running?"));

  useEffect(() => {
    if (user) load();
  }, [user]);

  if (!ready) return <p className="muted">Loading...</p>;
  if (!user) return <Navigate to="/login?next=/orders" replace />;

  async function sendProblem(order) {
    setBusyId(order.id);
    setError(null);
    try {
      const updated = await reportProblem(order.id, problemNote);
      setOrders((list) => list.map((o) => (o.id === updated.id ? updated : o)));
      setProblemFor(null);
      setProblemNote("");
    } catch (err) {
      const errs = formErrors(err);
      setError(errs.note ?? errs.form);
    } finally {
      setBusyId(null);
    }
  }

  async function received(order) {
    if (!window.confirm(
      `Confirm you've received your order from ${order.store_name}, and it's as described? ` +
      "This releases the seller's payment."
    )) return;
    setBusyId(order.id);
    try {
      const updated = await confirmReceived(order.id);
      setOrders((list) => list.map((o) => (o.id === updated.id ? updated : o)));
    } catch {
      setError("Could not update the order. Please try again.");
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="orders-page">
      <h1>My orders</h1>
      <p className="muted orders-protection">
        Your payments are held until you confirm delivery.{" "}
        <Link to="/buyer-protection">How Buyer Protection works</Link>
      </p>
      {error && <p className="error" role="alert">{error}</p>}
      {!orders && !error && <p className="muted">Loading...</p>}
      {orders?.length === 0 && (
        <div className="empty-state">
          <p>You haven't ordered anything yet.</p>
          <Link to="/" className="button">Start shopping</Link>
        </div>
      )}

      <ul className="order-list">
        {orders?.map((order) => (
          <li key={order.id} className="order-card">
            <div className="order-head">
              <div>
                <Link to={`/stores/${order.store_slug}`} className="order-store">
                  {order.store_name}
                </Link>
                <p className="muted order-date">
                  {new Date(order.created_at).toLocaleDateString("en-NG", { dateStyle: "medium" })}
                  {" · "}Order #{order.id}
                </p>
              </div>
              <span className={`status status-${order.status}`}>{order.status_label}</span>
            </div>

            <ul className="order-items">
              {order.items.map((item) => (
                <li key={item.product}>
                  <span>
                    {item.name} × {item.quantity}
                    {item.pack_size > 1 && (
                      <span className="muted"> ({item.quantity * item.pack_size} {item.pack_unit})</span>
                    )}
                  </span>
                  <span>{formatPrice(item.line_total)}</span>
                </li>
              ))}
            </ul>
            <p className="order-total">
              <span>Total</span>
              <strong>{formatPrice(order.subtotal)}</strong>
            </p>

            {(order.status === "paid" || order.status === "dispatched") && (
              <div className="order-actions">
                <p className="muted">
                  {order.status === "paid"
                    ? "The seller is getting your order ready."
                    : "The seller has sent your order."}
                </p>
                {!order.problem_reported_at && (
                  <button
                    type="button"
                    className="button small"
                    onClick={() => received(order)}
                    disabled={busyId === order.id}
                  >
                    I've received it
                  </button>
                )}
              </div>
            )}

            {/* Proof of delivery: the buyer gives this code at handover, after checking the item */}
            {order.delivery_code && !order.problem_reported_at && (
              <div className="delivery-code">
                <div>
                  <p className="delivery-title">Your delivery code</p>
                  <p className="code-digits">{order.delivery_code}</p>
                </div>
                <p className="muted">
                  Give it to the seller or rider <strong>only once you have the item and it's as
                  described</strong>. Giving the code confirms delivery: the seller is paid, and you can't
                  report it as missing afterwards. Never share it by phone before it arrives.
                </p>
              </div>
            )}

            {/* A problem pauses the seller's payment until our team has looked at it */}
            {order.problem_reported_at ? (
              <p className="order-note problem-note">
                You reported a problem with this order. The seller hasn't been paid, and our team is
                looking into it.
              </p>
            ) : order.can_report_problem && problemFor !== order.id ? (
              <button type="button" className="link-button remove" onClick={() => setProblemFor(order.id)}>
                Report a problem
              </button>
            ) : null}
            {problemFor === order.id && (
              <div className="problem-form">
                <label className="field">
                  <span className="field-label">What went wrong?</span>
                  <textarea
                    value={problemNote}
                    onChange={(e) => setProblemNote(e.target.value)}
                    rows={3}
                    maxLength={1000}
                    placeholder="For example: it never arrived, or it's not what was described"
                  />
                  <span className="field-hint">
                    We'll hold the seller's payment while we sort it out with you both.
                  </span>
                </label>
                <div className="order-actions">
                  <button type="button" className="link-button" onClick={() => setProblemFor(null)}>
                    Never mind
                  </button>
                  <button
                    type="button"
                    className="button small"
                    onClick={() => sendProblem(order)}
                    disabled={busyId === order.id || problemNote.trim().length < 5}
                  >
                    Report problem
                  </button>
                </div>
              </div>
            )}

            {order.status === "cancelled" && (
              <p className="muted order-note">
                The seller cancelled this order. You'll be refunded; contact us if you haven't been.
              </p>
            )}
            {order.status === "delivered" &&
              (order.rated ? (
                <p className="muted order-note">Thanks for rating this order.</p>
              ) : (
                <RatingForm
                  orderId={order.id}
                  storeName={order.store_name}
                  onRated={() => {
                    setOrders((list) => list.map((o) => (o.id === order.id ? { ...o, rated: true } : o)));
                    refreshStores(); // the sidebar ranking uses ratings
                  }}
                />
              ))}
          </li>
        ))}
      </ul>
    </div>
  );
}
