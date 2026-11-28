// The "rate your purchase" form: one 1-5 star score for the seller's
// service and one for the products, plus an optional comment.
//
// It shows on the buyer's orders page, once they've received an order,
// so only real buyers rate (once per order).
import { useState } from "react";
import { rateOrder } from "../api.js";

// `group` must be unique on the page: several forms can show at once.
function StarPicker({ label, group, value, onChange }) {
  // Real radio buttons underneath (good for keyboards and screen readers),
  // styled to look like stars.
  return (
    <fieldset className="star-picker">
      <legend>{label}</legend>
      {[1, 2, 3, 4, 5].map((n) => (
        <label key={n} className={n <= value ? "on" : ""} title={`${n} of 5`}>
          <input
            type="radio"
            name={group}
            value={n}
            checked={value === n}
            onChange={() => onChange(n)}
          />
          <span aria-hidden="true">★</span>
          <span className="visually-hidden">{n} stars</span>
        </label>
      ))}
    </fieldset>
  );
}

export default function RatingForm({ orderId, storeName, onRated }) {
  const [service, setService] = useState(0);
  const [product, setProduct] = useState(0);
  const [comment, setComment] = useState("");
  const [status, setStatus] = useState("idle"); // idle | sending | done | error

  const ready = service > 0 && product > 0;

  async function handleSubmit(e) {
    e.preventDefault(); // stop the browser reloading the page
    setStatus("sending");
    try {
      await rateOrder(orderId, { service, product, comment });
      setStatus("done");
      onRated(); // tell the page (it reloads the orders and the store ranking)
    } catch {
      setStatus("error");
    }
  }

  if (status === "done") {
    return <p className="rating-thanks">Thanks! Your rating helps other buyers.</p>;
  }

  return (
    <form className="rating-form" onSubmit={handleSubmit}>
      <h2>Rate {storeName}</h2>
      <StarPicker
        label="Seller's service"
        group={`service-${orderId}`}
        value={service}
        onChange={setService}
      />
      <StarPicker
        label="Product quality"
        group={`product-${orderId}`}
        value={product}
        onChange={setProduct}
      />
      <textarea
        placeholder="Tell other buyers how it went (optional)"
        value={comment}
        onChange={(e) => setComment(e.target.value)}
        maxLength={1000}
        rows={3}
      />
      {status === "error" && (
        <p className="error">Could not send your rating. Please try again.</p>
      )}
      <button className="button" disabled={!ready || status === "sending"}>
        {status === "sending" ? "Sending..." : "Submit rating"}
      </button>
    </form>
  );
}
