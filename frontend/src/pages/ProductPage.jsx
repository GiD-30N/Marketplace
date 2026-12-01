// "/products/:id" — one product's details, quantity picker and Add to cart.
import { useEffect, useState } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import { formatCount, formatDistance, formatPrice, getProduct } from "../api.js";
import { useAuth } from "../AuthContext.jsx";
import { useBuyerLocation } from "../BuyerLocation.jsx";
import { useCart } from "../CartContext.jsx";
import { useStores } from "../StoresContext.jsx";
import { StoreLabel } from "../components/NewSellerBadge.jsx";
import PinIcon from "../components/PinIcon.jsx";
import QuantityPicker from "../components/QuantityPicker.jsx";

// Sellers further than this get a "far from you" note.
const FAR_KM = 50;

// Only logged-in buyers can fill a cart. A logged-out "Add to cart" is
// remembered here, the buyer logs in (or signs up), comes back to this page,
// and the item is added then.
const PENDING_ADD_KEY = "pendingAdd";

export default function ProductPage() {
  const { id } = useParams(); // the :id part of the URL
  const { position } = useBuyerLocation();
  const { addItem, quantityOf } = useCart();
  const { user, ready } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [product, setProduct] = useState(null);
  const [quantity, setQuantity] = useState(1);
  const [justAdded, setJustAdded] = useState(0); // how many were just added, for the message
  const [error, setError] = useState(null);

  useEffect(() => {
    let outdated = false; // see HomePage.jsx: ignore answers to old requests
    setQuantity(1); // start at 1 for each product
    setJustAdded(0);
    setError(null);
    getProduct(id, position)
      .then((data) => !outdated && setProduct(data))
      .catch(() => !outdated && setError("Product not found."));
    return () => {
      outdated = true;
    };
  }, [id, position]);

  // Looking at a store's products counts as visiting it (recommended list).
  const { recordVisit } = useStores();
  useEffect(() => {
    if (product) recordVisit(product.store_slug);
  }, [product, recordVisit]);

  // Back from logging in: add what they tried to add before.
  useEffect(() => {
    if (!ready || !user || !product) return;
    let pending = null;
    try {
      pending = JSON.parse(sessionStorage.getItem(PENDING_ADD_KEY));
    } catch {
      // nothing usable saved
    }
    if (!pending || pending.productId !== product.id) return;
    sessionStorage.removeItem(PENDING_ADD_KEY);
    setJustAdded(addItem(product, pending.quantity));
  }, [ready, user, product]); // eslint-disable-line react-hooks/exhaustive-deps

  if (error) return <p className="error">{error}</p>;
  if (!product) return <p className="muted">Loading...</p>;

  const inCart = quantityOf(product.id);
  const sample = product.store_is_sample; // made-up example store: shown, never sold
  // Can't put more in the cart than the stock (or anything, from a sample store)
  const canAdd = sample ? 0 : product.stock - inCart;
  const soldOut = !sample && product.stock === 0;
  const total = product.price * quantity;
  // e.g. 2 sets of 3 yam tubers -> 6 yam tubers
  const isPack = product.pack_size > 1;
  const itemsTotal = product.pack_size * quantity;

  const handleAdd = () => {
    if (!user) {
      sessionStorage.setItem(PENDING_ADD_KEY, JSON.stringify({ productId: product.id, quantity }));
      const here = encodeURIComponent(location.pathname + location.search);
      navigate(`/login?next=${here}&reason=cart`);
      return;
    }
    const added = addItem(product, quantity);
    setJustAdded(added);
    setQuantity(1);
  };

  return (
    <div className="product-detail">
      <div className="product-image large">
        {product.image_url ? (
          <img src={product.image_url} alt={product.name} />
        ) : (
          <span>No photo</span>
        )}
      </div>
      <div>
        {product.category_name && <p className="card-category">{product.category_name}</p>}
        <h1>{product.name}</h1>
        <p className="price big">
          {formatPrice(product.price)}
          {isPack && (
            <span className="muted per-pack">
              {" "}for {product.pack_size} {product.pack_unit}
            </span>
          )}
        </p>
        {/* Hidden at 0, like everywhere else */}
        {product.sold_count > 0 && (
          <p className="product-sold">
            <strong>{formatCount(product.sold_count)}</strong> sold
          </p>
        )}
        <p>{product.description}</p>

        <div className="seller-line">
          <span>
            Sold by <Link to={`/stores/${product.store_slug}`}>{product.store_name}</Link>
          </span>
          <StoreLabel store={product} />
          {product.store_rating != null && (
            <span>
              <span className="star-on" aria-hidden="true">★</span> {product.store_rating.toFixed(1)}
            </span>
          )}
          <span className="muted">
            <PinIcon /> {product.store_location}
            {product.distance_km != null && ` · ${formatDistance(product.distance_km)} away`}
          </span>
        </div>

        {product.distance_km > FAR_KM && (
          <p className="far-note">
            This seller is far from you, so delivery may cost more or take longer.
          </p>
        )}

        {sample ? (
          <p className="sample-note">A sample store, showing how the shop works before real sellers join. It doesn't sell.</p>
        ) : (
          <p className={soldOut ? "stock-line out" : "stock-line"}>
            {soldOut ? "Out of stock" : `${product.stock} in stock`}
          </p>
        )}

        {canAdd > 0 && (
          <div className="buy-box">
            <p className="buy-label">Quantity</p>
            <QuantityPicker value={Math.min(quantity, canAdd)} onChange={setQuantity} max={canAdd} />

            {/* aria-live: screen readers announce the new total when it changes */}
            <div className="order-summary" aria-live="polite">
              <p>
                {quantity} × {product.name}
              </p>
              {isPack && (
                <p className="muted">
                  {quantity} × {product.pack_size} = {itemsTotal} {product.pack_unit}
                </p>
              )}
              <p className="price big">Total: {formatPrice(total)}</p>
            </div>
          </div>
        )}

        {canAdd > 0 && (
          <button className="button" onClick={handleAdd}>
            Add to cart
          </button>
        )}
        {soldOut && (
          <button className="button" disabled>
            Out of stock
          </button>
        )}

        {/* role="status": screen readers read this out when it appears */}
        <div role="status">
          {justAdded > 0 && (
            <p className="added-note">
              ✓ Added {justAdded} to your cart. <Link to="/cart">View cart →</Link>
            </p>
          )}
          {!soldOut && inCart > 0 && canAdd === 0 && (
            <p className="added-note">
              All {product.stock} in stock are in your cart. <Link to="/cart">View cart →</Link>
            </p>
          )}
          {inCart > 0 && canAdd > 0 && justAdded === 0 && (
            <p className="muted">You already have {inCart} in your cart.</p>
          )}
        </div>
      </div>
    </div>
  );
}
