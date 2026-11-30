// /checkout: where to deliver, then pay with Paystack.
//
// Paying happens on Paystack's own page (card, bank transfer, USSD), so
// card details never touch this site. Paystack then sends the buyer back
// to /checkout/complete, which checks the payment (CheckoutCompletePage).
import { useEffect, useState } from "react";
import { Link, Navigate } from "react-router-dom";
import { formErrors, formatPrice, getAreas, startCheckout, updateMe } from "../api.js";
import { useAuth } from "../AuthContext.jsx";
import { useBuyerLocation } from "../BuyerLocation.jsx";
import { useCart } from "../CartContext.jsx";
import { Field } from "./AuthPage.jsx";

// Remember the delivery details on this device for next time. The address
// saved to the account (Settings) comes first when there is one.
const SAVED_KEY = "deliveryDetails";
function loadSaved() {
  try {
    return JSON.parse(localStorage.getItem(SAVED_KEY)) ?? {};
  } catch {
    return {};
  }
}

export default function CheckoutPage() {
  const { user, ready } = useAuth();
  const { items, total } = useCart();
  const { position } = useBuyerLocation();
  const saved = loadSaved();

  const [areas, setAreas] = useState([]);
  const [form, setForm] = useState({
    delivery_name: saved.delivery_name ?? "",
    delivery_phone: saved.delivery_phone ?? "",
    delivery_address: saved.delivery_address ?? "",
    // Start with the area they picked for browsing, if they picked one.
    delivery_area: saved.delivery_area ?? (position?.source === "area" ? position.label.split(",")[0] : ""),
    delivery_note: "",
  });
  const [errors, setErrors] = useState({});
  const [sending, setSending] = useState(false);
  // "Save as my delivery address": on unless this exact address is saved already
  const [saveToAccount, setSaveToAccount] = useState(true);

  useEffect(() => {
    getAreas().then(setAreas).catch(() => {});
  }, []);

  // Once we know who they are, fill in their saved delivery address (from
  // Settings), or at least their name.
  useEffect(() => {
    if (!user) return;
    const d = user.delivery || {};
    if (d.address) {
      setForm((f) => ({
        ...f,
        delivery_name: d.name || user.name,
        delivery_phone: d.phone,
        delivery_area: d.area,
        delivery_address: d.address,
      }));
      setSaveToAccount(false);
    } else {
      setForm((f) => (f.delivery_name ? f : { ...f, delivery_name: user.name }));
    }
  }, [user?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  if (!ready) return <p className="muted">Loading...</p>;
  if (!user) return <Navigate to="/login?next=/checkout" replace />;
  if (items.length === 0) {
    return (
      <div className="cart-empty">
        <h1>Nothing to pay for</h1>
        <p className="muted">Your cart is empty.</p>
        <Link to="/" className="button">Start shopping</Link>
      </div>
    );
  }

  const set = (field) => (e) => setForm((f) => ({ ...f, [field]: e.target.value }));

  // Group by seller for the summary.
  const groups = {};
  for (const item of items) {
    const { store_slug, store_name } = item.product;
    (groups[store_slug] ??= { name: store_name, total: 0, count: 0 });
    groups[store_slug].total += item.product.price * item.quantity;
    groups[store_slug].count += item.quantity;
  }

  const byState = areas.reduce((g, a) => {
    (g[a.state] ??= []).push(a);
    return g;
  }, {});

  async function handlePay(e) {
    e.preventDefault();
    setSending(true);
    setErrors({});
    try {
      const { delivery_note, ...keep } = form;
      localStorage.setItem(SAVED_KEY, JSON.stringify(keep));
      if (saveToAccount) {
        // Best effort: a problem saving it shouldn't stop the payment.
        await updateMe(keep).catch(() => {});
      }
      const { payment_url } = await startCheckout(
        items.map(({ product, quantity }) => ({ product: product.id, quantity })),
        form
      );
      window.location.assign(payment_url); // off to Paystack
    } catch (error) {
      setErrors(formErrors(error));
      setSending(false);
    }
  }

  return (
    <div className="checkout-layout">
      <form className="form-card checkout-form" onSubmit={handlePay} noValidate>
        <Link to="/cart" className="back-link">← Back to cart</Link>
        <h1>Delivery details</h1>
        <p className="muted">Each seller uses these to get your order to you.</p>

        <Field label="Your name" error={errors.delivery_name}>
          <input value={form.delivery_name} onChange={set("delivery_name")} autoComplete="name" required />
        </Field>

        <Field label="Phone number" error={errors.delivery_phone} hint="Sellers call this number to deliver">
          <input
            type="tel"
            inputMode="tel"
            value={form.delivery_phone}
            onChange={set("delivery_phone")}
            autoComplete="tel"
            placeholder="0803 123 4567"
            required
          />
        </Field>

        <Field label="Area" error={errors.delivery_area}>
          <select value={form.delivery_area} onChange={set("delivery_area")} required>
            <option value="">Choose your area...</option>
            {Object.entries(byState).map(([state, list]) => (
              <optgroup key={state} label={state}>
                {list.map((a) => (
                  <option key={a.name} value={a.name}>{a.name}</option>
                ))}
              </optgroup>
            ))}
          </select>
        </Field>

        <Field label="Address" error={errors.delivery_address} hint="House number, street, nearest landmark">
          <textarea
            value={form.delivery_address}
            onChange={set("delivery_address")}
            rows={2}
            autoComplete="street-address"
            required
          />
        </Field>

        <Field label="Note for the sellers (optional)" error={errors.delivery_note}>
          <input
            value={form.delivery_note}
            onChange={set("delivery_note")}
            maxLength={500}
            placeholder="For example: call when you're at the gate"
          />
        </Field>

        <label className="checkbox-row">
          <input
            type="checkbox"
            checked={saveToAccount}
            onChange={(e) => setSaveToAccount(e.target.checked)}
          />
          Save as my delivery address for next time
        </label>

        {errors.form && <p className="error form-error" role="alert">{errors.form}</p>}

        <button className="button" disabled={sending}>
          {sending ? "Opening Paystack..." : `Pay ${formatPrice(total)} with Paystack`}
        </button>
        <p className="muted field-hint secure-note">
          You'll pay on Paystack's secure page. We never see your card details.
        </p>
        <p className="muted field-hint secure-note">
          🛡️ Covered by <Link to="/buyer-protection">Buyer Protection</Link>: we hold your money until you
          confirm you've received your order.
        </p>
      </form>

      <aside className="cart-summary">
        <h2>Your order</h2>
        {Object.entries(groups).map(([slug, g]) => (
          <p key={slug} className="summary-row">
            <span>
              {g.name} <span className="muted">({g.count})</span>
            </span>
            <span>{formatPrice(g.total)}</span>
          </p>
        ))}
        <p className="summary-row muted">
          <span>Delivery</span>
          <span>Arranged by each seller</span>
        </p>
        <p className="summary-row total">
          <span>Total</span>
          <span>{formatPrice(total)}</span>
        </p>
      </aside>
    </div>
  );
}
