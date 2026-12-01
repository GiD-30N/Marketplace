// One product tile, used in grids on the home page and store pages.
//   [photo]
//   FOOD & BAKING
//   Chocolate Cake (8 inch)
//   ₦15,000                12 sold
//   Ada's Cakes · ★ 4.6 · 2.4 km
import { Link } from "react-router-dom";
import { formatCount, formatDistance, formatPrice } from "../api.js";
import { useCart } from "../CartContext.jsx";

export default function ProductCard({ product }) {
  const { quantityOf } = useCart();
  const soldOut = product.stock === 0;
  const inCart = quantityOf(product.id);

  return (
    <Link to={`/products/${product.id}`} className="product-card">
      <div className="product-image">
        {product.image_url ? (
          <img src={product.image_url} alt={product.name} loading="lazy" />
        ) : (
          <span>No photo</span>
        )}
        {soldOut && <span className="badge sold-out">Sold out</span>}
        {inCart > 0 && <span className="badge in-cart">{inCart} in cart</span>}
        {product.store_is_demo && <span className="badge demo">Demo</span>}
        {product.store_is_sample && <span className="badge sample">Sample store</span>}
      </div>
      <div className="product-info">
        {product.category_name && <p className="card-category">{product.category_name}</p>}
        <h3>{product.name}</h3>
        <p className="price-row">
          <span className="price">{formatPrice(product.price)}</span>
          {/* Hidden at 0 ("0 sold" looks off-putting on new products). Cards
              still add up to the store's total, since zeros add nothing. */}
          {product.sold_count > 0 && (
            <span className="card-sold">{formatCount(product.sold_count)} sold</span>
          )}
        </p>
        <p className="card-store">
          <span className="card-store-name">{product.store_name}</span>
          {product.store_rating != null && (
            <span>
              {" · "}
              <span className="star-on" aria-hidden="true">★</span>{" "}
              <span className="visually-hidden">Rated </span>
              {product.store_rating.toFixed(1)}
            </span>
          )}
          {product.distance_km != null && <span> · {formatDistance(product.distance_km)}</span>}
        </p>
      </div>
    </Link>
  );
}
