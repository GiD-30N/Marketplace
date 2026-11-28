// "/cart" — everything the buyer has added, grouped by store.
//
// Items are grouped by store because each store packs and delivers its own
// order. At checkout, each group becomes one order for that seller.
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { formatPrice, getProductsByIds } from "../api.js";
import { useCart } from "../CartContext.jsx";
import QuantityPicker from "../components/QuantityPicker.jsx";

export default function CartPage() {
  const { items, count, total, setQuantity, removeItem, clearCart, refreshItems } = useCart();
  const [notices, setNotices] = useState([]);
  const [checking, setChecking] = useState(true);

  // When the page opens, check prices and stock with the backend.
  // (Runs once; the empty [] below means "only on open".)
  useEffect(() => {
    if (items.length === 0) {
      setChecking(false);
      return;
    }
    getProductsByIds(items.map((item) => item.product.id))
      .then((fresh) => setNotices(refreshItems(fresh)))
      .catch(() => setNotices(["Couldn't check the latest prices. Is the backend running?"]))
      .finally(() => setChecking(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (items.length === 0) {
    return (
      <div className="cart-empty">
        <p className="cart-empty-icon" aria-hidden="true">🛒</p>
        <h1>Your cart is empty</h1>
        <p className="muted">Find something you like and add it here.</p>
        <Link to="/" className="button">Start shopping</Link>
        {notices.length > 0 && <Notices notices={notices} />}
      </div>
    );
  }

  // { "ada-cakes": { name: "Ada's Cakes", items: [...] }, ... }
  const groups = {};
  for (const item of items) {
    const { store_slug, store_name } = item.product;
    (groups[store_slug] ??= { name: store_name, items: [] }).items.push(item);
  }
  const storeCount = Object.keys(groups).length;

  return (
    <>
      <div className="cart-title">
        <h1>Your cart</h1>
        <button type="button" className="link-button" onClick={clearCart}>
          Empty cart
        </button>
      </div>
      {checking && <p className="muted">Checking prices and stock...</p>}
      {notices.length > 0 && <Notices notices={notices} />}

      <div className="cart-layout">
        <div className="cart-groups">
          {Object.entries(groups).map(([slug, group]) => {
            const subtotal = group.items.reduce((s, i) => s + i.product.price * i.quantity, 0);
            return (
              <section key={slug} className="cart-group">
                <h2>
                  <Link to={`/stores/${slug}`}>{group.name}</Link>
                </h2>
                <ul>
                  {group.items.map(({ product, quantity }) => (
                    <li key={product.id} className="cart-item">
                      <Link to={`/products/${product.id}`} className="cart-thumb">
                        {product.image_url && <img src={product.image_url} alt="" />}
                      </Link>
                      <div className="cart-item-info">
                        <Link to={`/products/${product.id}`} className="cart-item-name">
                          {product.name}
                        </Link>
                        <p className="muted">
                          {formatPrice(product.price)} each
                          {product.pack_size > 1 &&
                            ` · ${quantity * product.pack_size} ${product.pack_unit} in total`}
                        </p>
                        <button
                          type="button"
                          className="link-button remove"
                          onClick={() => removeItem(product.id)}
                        >
                          Remove
                        </button>
                      </div>
                      <QuantityPicker
                        value={quantity}
                        onChange={(q) => setQuantity(product.id, q)}
                        max={product.stock}
                      />
                      <p className="cart-line-total">{formatPrice(product.price * quantity)}</p>
                    </li>
                  ))}
                </ul>
                <p className="cart-subtotal">
                  Subtotal from {group.name}: <strong>{formatPrice(subtotal)}</strong>
                </p>
              </section>
            );
          })}
        </div>

        <aside className="cart-summary">
          <h2>Order summary</h2>
          <p className="summary-row">
            <span>
              {count} {count === 1 ? "item" : "items"}
              {storeCount > 1 && ` from ${storeCount} sellers`}
            </span>
            <span>{formatPrice(total)}</span>
          </p>
          <p className="summary-row muted">
            <span>Delivery</span>
            <span>Arranged by each seller</span>
          </p>
          <p className="summary-row total">
            <span>Total</span>
            <span>{formatPrice(total)}</span>
          </p>
          <Link to="/checkout" className="button full checkout-button">
            Checkout
          </Link>
          <p className="muted summary-note">
            You pay once with Paystack (card, bank transfer or USSD).
            {storeCount > 1 && ` Each of the ${storeCount} sellers then sends their own items.`}
          </p>
        </aside>
      </div>
    </>
  );
}

function Notices({ notices }) {
  return (
    <ul className="cart-notices" role="status">
      {notices.map((text) => (
        <li key={text}>{text}</li>
      ))}
    </ul>
  );
}
