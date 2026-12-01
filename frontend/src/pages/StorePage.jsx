// "/stores/:slug" — a seller's storefront: info, ratings, products.
import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { formatCount, formatDistance, getStore, getStoreProducts, getStoreRatings } from "../api.js";
import { useAuth } from "../AuthContext.jsx";
import { useBuyerLocation } from "../BuyerLocation.jsx";
import FavouriteButton from "../components/FavouriteButton.jsx";
import { StoreLabel } from "../components/NewSellerBadge.jsx";
import PinIcon from "../components/PinIcon.jsx";
import ProductCard from "../components/ProductCard.jsx";
import Stars from "../components/Stars.jsx";
import { useStores } from "../StoresContext.jsx";

export default function StorePage() {
  const { slug } = useParams();
  const { user } = useAuth();
  const { position } = useBuyerLocation();
  const [store, setStore] = useState(null);
  const [products, setProducts] = useState([]);
  const [ratings, setRatings] = useState([]);
  const [error, setError] = useState(null);

  // Load the store info, its products and its ratings at the same time.
  // Returns a function that marks this request as outdated (see HomePage.jsx),
  // which useEffect calls when the store or location changes.
  const load = useCallback(() => {
    let outdated = false;
    setError(null);
    Promise.all([getStore(slug, position), getStoreProducts(slug), getStoreRatings(slug)])
      .then(([storeData, productData, ratingData]) => {
        if (outdated) return;
        setStore(storeData);
        setProducts(productData);
        setRatings(ratingData);
      })
      .catch(() => !outdated && setError("Store not found."));
    return () => {
      outdated = true;
    };
  }, [slug, position]);

  useEffect(load, [load]);

  // Stores a buyer keeps opening move up their recommended list.
  const { recordVisit } = useStores();
  useEffect(() => recordVisit(slug), [slug, recordVisit]);

  const isOwner = user?.store?.slug === slug;

  if (error) return <p className="error">{error}</p>;
  if (!store) return <p className="muted">Loading...</p>;

  return (
    <>
      <div className="store-header">
        <div className="store-title">
          <h1>{store.name}</h1>
          <StoreLabel store={{ store_is_demo: store.is_demo, store_is_sample: store.is_sample, store_is_new: store.is_new_seller }} />
          <FavouriteButton slug={store.slug} name={store.name} withLabel />
        </div>
        <p className="store-place muted">
          <PinIcon /> {store.location}
          {store.distance_km != null && ` · ${formatDistance(store.distance_km)} from you`}
          {store.latitude != null && (
            <>
              {" · "}
              {/* Opens Google Maps with directions to the store (a new tab) */}
              <a
                href={`https://www.google.com/maps/dir/?api=1&destination=${store.latitude},${store.longitude}`}
                target="_blank"
                rel="noopener noreferrer"
              >
                Directions
              </a>
            </>
          )}
        </p>
        <p>{store.description}</p>
        {store.is_sample && <p className="sample-note">A sample store, showing how the shop works before real sellers join. It doesn't sell.</p>}

        <div className="rating-summary">
          <Stars value={store.avg_overall} count={store.rating_count} />
          {/* Sales give the rating context: 4.8★ from 3 sales vs from 500.
              Hidden at 0, like on the product cards. */}
          {store.sold_count > 0 && (
            <p className="sold-total">
              <strong>{formatCount(store.sold_count)}</strong> sold
            </p>
          )}
          {store.rating_count > 0 && (
            <p className="muted">
              Service {store.avg_service.toFixed(1)} · Products {store.avg_product.toFixed(1)}
            </p>
          )}
        </div>
      </div>

      {isOwner && (
        <p className="owner-note">
          This is your store, as buyers see it. Hidden products aren't shown here.{" "}
          <Link to="/dashboard">Manage your products</Link>
        </p>
      )}

      {products.length === 0 && !isOwner && (
        <p className="muted">This store hasn't added any products yet.</p>
      )}

      <div className="product-grid">
        {products.map((p) => (
          <ProductCard key={p.id} product={p} />
        ))}
      </div>
      {/* Each card shows its own "N sold"; these plus any unlisted ones = the total above */}
      {store.unlisted_sold_count > 0 && (
        <p className="muted unlisted-sold">
          Plus {formatCount(store.unlisted_sold_count)} sold of items no longer listed.
        </p>
      )}

      <section className="reviews">
        <h2>What buyers say</h2>
        {ratings.length === 0 && <p className="muted">No ratings yet.</p>}
        <ul className="review-list">
          {ratings.map((r) => (
            <li key={r.id} className="review">
              <p className="muted">
                Service {r.service}★ · Products {r.product}★ ·{" "}
                {new Date(r.created_at).toLocaleDateString("en-NG")}
              </p>
              {r.comment && <p>{r.comment}</p>}
            </li>
          ))}
        </ul>

        <p className="muted rating-who">
          Ratings come only from buyers who received an order from this store.
        </p>
      </section>
    </>
  );
}
