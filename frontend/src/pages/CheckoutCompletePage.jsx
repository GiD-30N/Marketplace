// /checkout/complete?reference=mkt_...  Paystack sends the buyer back here.
//
// Coming back here doesn't prove they paid (anyone can type this address),
// so we ask the backend, which asks Paystack directly.
import { useCallback, useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { formatPrice, verifyCheckout } from "../api.js";
import { useCart } from "../CartContext.jsx";
import { useStores } from "../StoresContext.jsx";

export default function CheckoutCompletePage() {
  const [params] = useSearchParams();
  const reference = params.get("reference") || params.get("trxref");
  const { removeItem } = useCart();
  const { refreshStores } = useStores();
  const [checkout, setCheckout] = useState(null);
  const [error, setError] = useState(null);
  const [checking, setChecking] = useState(true);

  const check = useCallback(async () => {
    if (!reference) {
      setError("No payment to check.");
      setChecking(false);
      return;
    }
    setChecking(true);
    setError(null);
    try {
      const result = await verifyCheckout(reference);
      setCheckout(result);
      if (result.status === "paid") {
        // Take what was bought out of the cart (anything added since stays).
        for (const order of result.orders) {
          for (const item of order.items) removeItem(item.product);
        }
        refreshStores(); // stock changed
      }
    } catch (err) {
      setError(
        err.status === 404
          ? "We couldn't find that payment on your account."
          : "We couldn't check your payment just now. Your money is safe; try again in a moment."
      );
    } finally {
      setChecking(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [reference]);

  useEffect(() => {
    check();
  }, [check]);

  if (checking && !checkout) {
    return <div className="complete-card"><p className="muted">Checking your payment with Paystack...</p></div>;
  }

  if (error) {
    return (
      <div className="complete-card">
        <h1>Hmm, something went wrong</h1>
        <p className="error">{error}</p>
        {reference && <button className="button" onClick={check}>Check again</button>}
        <p className="muted">Payment reference: {reference ?? "none"}</p>
      </div>
    );
  }

  if (checkout.status === "failed") {
    return (
      <div className="complete-card">
        <h1>Your payment didn't go through</h1>
        <p className="muted">No money was taken for this order. Your cart is still saved.</p>
        <Link to="/cart" className="button">Back to cart</Link>
      </div>
    );
  }

  if (checkout.status !== "paid") {
    return (
      <div className="complete-card">
        <h1>Waiting for your payment</h1>
        <p className="muted">
          Paystack hasn't confirmed it yet. Bank transfers can take a few minutes.
        </p>
        <button className="button" onClick={check} disabled={checking}>
          {checking ? "Checking..." : "Check again"}
        </button>
        <p className="muted">Payment reference: {checkout.reference}</p>
      </div>
    );
  }

  return (
    <div className="complete-card">
      <p className="complete-icon" aria-hidden="true">✓</p>
      <h1>Thank you! Your order is paid</h1>
      <p className="muted">
        {formatPrice(checkout.total)} paid.{" "}
        {checkout.orders.length > 1
          ? `Your order is now with your ${checkout.orders.length} sellers. Each will contact you about delivery.`
          : "Your order is now with the seller, who will contact you about delivery."}
      </p>
      <ul className="complete-orders">
        {checkout.orders.map((order) => (
          <li key={order.id}>
            <span>{order.store_name}</span>
            <span>{formatPrice(order.subtotal)}</span>
          </li>
        ))}
      </ul>
      <div className="complete-actions">
        <Link to="/orders" className="button">See my orders</Link>
        <Link to="/" className="button secondary">Keep shopping</Link>
      </div>
      <p className="muted">Payment reference: {checkout.reference}</p>
    </div>
  );
}
