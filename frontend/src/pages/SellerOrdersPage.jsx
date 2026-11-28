// /dashboard/orders: paid orders the seller needs to pack and send.
//   [To send]  [On its way]  [Done]
//   Order #12 · Kemi Ade · 0803 123 4567 · 12 Herbert Macaulay Way, Yaba
//   Cake × 1 ...                                   [Mark as sent] [Cancel]
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  confirmDeliveryCode, formErrors, formatPrice, getSellerOrders, updateSellerOrder,
} from "../api.js";

const TABS = [
  { key: "to_send", label: "To send", statuses: ["paid"] },
  { key: "sent", label: "On its way", statuses: ["dispatched"] },
  { key: "done", label: "Done", statuses: ["delivered", "cancelled"] },
];

export default function SellerOrdersPage() {
  const [orders, setOrders] = useState(null);
  const [tab, setTab] = useState("to_send");
  const [error, setError] = useState(null);
  const [busyId, setBusyId] = useState(null);

  useEffect(() => {
    getSellerOrders()
      .then(setOrders)
      .catch(() => setError("Could not load your orders. Is the backend running?"));
  }, []);

  async function move(order, status) {
    if (status === "cancelled" &&
        !window.confirm(
          `Cancel order #${order.id}? The buyer has already paid ${formatPrice(order.subtotal)} and will need a refund.`
        )) {
      return;
    }
    setBusyId(order.id);
    setError(null);
    try {
      const updated = await updateSellerOrder(order.id, status);
      setOrders((list) => list.map((o) => (o.id === updated.id ? updated : o)));
    } catch {
      setError(`Could not update order #${order.id}. Please try again.`);
    } finally {
      setBusyId(null);
    }
  }

  // Delivery codes being typed, per order: { 12: "4829" }
  const [codes, setCodes] = useState({});
  const [codeErrors, setCodeErrors] = useState({});

  async function confirmCode(order) {
    setBusyId(order.id);
    setCodeErrors((e) => ({ ...e, [order.id]: null }));
    try {
      const updated = await confirmDeliveryCode(order.id, codes[order.id] ?? "");
      setOrders((list) => list.map((o) => (o.id === updated.id ? updated : o)));
    } catch (err) {
      const errs = formErrors(err);
      setCodeErrors((e) => ({ ...e, [order.id]: errs.code ?? errs.form }));
    } finally {
      setBusyId(null);
    }
  }

  const current = TABS.find((t) => t.key === tab);
  const shown = orders?.filter((o) => current.statuses.includes(o.status)) ?? [];
  const countFor = (t) => orders?.filter((o) => t.statuses.includes(o.status)).length ?? 0;

  return (
    <div className="dashboard">
      <Link to="/dashboard" className="back-link">← Seller dashboard</Link>
      <h1>Orders</h1>

      <div className="tabs" role="tablist">
        {TABS.map((t) => (
          <button
            key={t.key}
            type="button"
            role="tab"
            aria-selected={tab === t.key}
            className={tab === t.key ? "tab active" : "tab"}
            onClick={() => setTab(t.key)}
          >
            {t.label}
            {countFor(t) > 0 && <span className="tab-count">{countFor(t)}</span>}
          </button>
        ))}
      </div>

      {error && <p className="error" role="alert">{error}</p>}
      {!orders && !error && <p className="muted">Loading...</p>}
      {orders && shown.length === 0 && (
        <div className="empty-state">
          <p>
            {tab === "to_send"
              ? "No orders waiting. New paid orders show up here."
              : "Nothing here yet."}
          </p>
        </div>
      )}

      <ul className="order-list">
        {shown.map((order) => (
          <li key={order.id} className="order-card">
            <div className="order-head">
              <div>
                <p className="order-store">Order #{order.id}</p>
                <p className="muted order-date">
                  Paid {new Date(order.paid_at).toLocaleString("en-NG", { dateStyle: "medium", timeStyle: "short" })}
                </p>
              </div>
              <span className={`status status-${order.status}`}>{order.status_label}</span>
            </div>

            {order.stock_problem && (
              <p className="stock-warning" role="alert">
                You didn't have enough stock for everything in this order when it was paid.
                Call the buyer to agree what to do, or cancel it so they're refunded.
              </p>
            )}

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
            {order.commission > 0 && (
              <p className="order-earning muted">
                <span>Marketplace fee</span>
                <span>−{formatPrice(order.commission)}</span>
              </p>
            )}
            <p className="order-earning">
              <span>
                You get{" "}
                <span className={`payout-pill payout-${order.payout_status}`}>
                  {order.payout_status_label}
                  {order.payout_status === "paid_out" && order.paid_out_at &&
                    ` ${new Date(order.paid_out_at).toLocaleDateString("en-NG")}`}
                </span>
              </span>
              <strong>{formatPrice(order.status === "cancelled" ? 0 : order.seller_amount)}</strong>
            </p>
            {order.payout_status === "held" && !order.problem_reported_at && (
              <p className="muted field-hint">
                {order.status === "dispatched"
                  ? "Paid to you when the buyer confirms they've received it, or automatically 7 days after you marked it sent."
                  : "Mark it as sent once it's on its way. You're paid when the buyer confirms they've received it."}
              </p>
            )}
            {order.payout_status === "needs_account" && (
              <p className="field-hint">
                <Link to="/dashboard/payout">Add your payout account</Link> and we'll send this straight away.
              </p>
            )}
            {order.problem_reported_at && (
              <div className="stock-warning" role="alert">
                <strong>The buyer reported a problem:</strong> "{order.problem_note}"
                <br />
                Your payment is on hold while our team looks into it. Please call the buyer to sort it out.
              </div>
            )}

            <div className="delivery-box">
              <p className="delivery-title">Deliver to</p>
              <p>
                <strong>{order.delivery.name}</strong> ·{" "}
                <a href={`tel:${order.delivery.phone}`}>{order.delivery.phone}</a>
              </p>
              <p>{order.delivery.address}, {order.delivery.area}</p>
              {order.delivery.note && <p className="muted">Note: {order.delivery.note}</p>}
            </div>

            {/* At handover: the buyer checks the item and tells you their code. Entering it
                proves delivery and pays you straight away. */}
            {(order.status === "paid" || order.status === "dispatched") && !order.problem_reported_at && (
              <div className="code-entry">
                <label className="field">
                  <span className="field-label">Delivered? Enter the buyer's delivery code</span>
                  <div className="inline-row">
                    <input
                      value={codes[order.id] ?? ""}
                      onChange={(e) =>
                        setCodes((c) => ({ ...c, [order.id]: e.target.value.replace(/\D/g, "").slice(0, 6) }))
                      }
                      inputMode="numeric"
                      autoComplete="off"
                      placeholder="6-digit code"
                      className="code-input"
                    />
                    <button
                      type="button"
                      className="button small"
                      onClick={() => confirmCode(order)}
                      disabled={busyId === order.id || (codes[order.id] ?? "").length !== 6}
                    >
                      Confirm delivery
                    </button>
                  </div>
                  <span className="field-hint">
                    Ask for it only when you hand the item over. It's your proof of delivery, and you're
                    paid as soon as it's entered.
                  </span>
                  {codeErrors[order.id] && <span className="field-error" role="alert">{codeErrors[order.id]}</span>}
                </label>
              </div>
            )}
            {order.delivered_with_code && (
              <p className="muted order-note">✓ Delivery confirmed with the buyer's code.</p>
            )}

            {(order.status === "paid" || order.status === "dispatched") && (
              <div className="order-actions">
                {order.status === "paid" && (
                  <button
                    type="button"
                    className="button small"
                    onClick={() => move(order, "dispatched")}
                    disabled={busyId === order.id}
                  >
                    Mark as sent
                  </button>
                )}
                {order.status === "dispatched" && (
                  <p className="muted">Waiting for the buyer to confirm they've received it.</p>
                )}
                <button
                  type="button"
                  className="link-button danger"
                  onClick={() => move(order, "cancelled")}
                  disabled={busyId === order.id}
                >
                  Cancel order
                </button>
              </div>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
