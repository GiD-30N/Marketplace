// The shopping cart, shared by every page.
//
// It's saved in this browser (localStorage), so it survives a refresh.
// Once buyers can log in, it can be saved to their account too.
//
// Each item keeps a copy of the product details it needs to show
// (name, price, photo...). The cart page re-checks them with the backend,
// because prices and stock can change after something was added.
//
// Use it in any component with:  const { items, addItem, ... } = useCart();
import { createContext, useContext, useEffect, useState } from "react";

const CartContext = createContext(null);
const STORAGE_KEY = "cart";

function loadCart() {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY));
    return Array.isArray(saved) ? saved : [];
  } catch {
    return [];
  }
}

// Only the product fields the cart needs.
function snapshot(product) {
  const { id, name, price, image_url, stock, pack_size, pack_unit, store_name, store_slug } =
    product;
  return { id, name, price, image_url, stock, pack_size, pack_unit, store_name, store_slug };
}

export function CartProvider({ children }) {
  // [{ product: {...snapshot}, quantity: 2 }, ...]
  const [items, setItems] = useState(loadCart);

  useEffect(() => {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(items));
  }, [items]);

  const quantityOf = (productId) =>
    items.find((item) => item.product.id === productId)?.quantity ?? 0;

  // Add some of a product. If it's already in the cart, the amounts add up,
  // but never past what's in stock. Returns how many were actually added.
  const addItem = (product, quantity) => {
    const already = quantityOf(product.id);
    const added = Math.max(0, Math.min(quantity, product.stock - already));
    if (added === 0) return 0;
    setItems((current) => {
      const exists = current.some((item) => item.product.id === product.id);
      if (!exists) return [...current, { product: snapshot(product), quantity: added }];
      return current.map((item) =>
        item.product.id === product.id
          ? { product: snapshot(product), quantity: item.quantity + added }
          : item
      );
    });
    return added;
  };

  const setQuantity = (productId, quantity) =>
    setItems((current) =>
      current.map((item) => (item.product.id === productId ? { ...item, quantity } : item))
    );

  const removeItem = (productId) =>
    setItems((current) => current.filter((item) => item.product.id !== productId));

  const clearCart = () => setItems([]);

  // The cart page calls this with fresh details from the backend.
  // Products that no longer exist are removed; quantities are cut to the stock left.
  // Returns a list of what changed, to tell the buyer.
  const refreshItems = (freshProducts) => {
    const fresh = new Map(freshProducts.map((p) => [p.id, p]));
    const changes = [];
    const next = [];
    for (const item of items) {
      const latest = fresh.get(item.product.id);
      if (!latest || latest.stock === 0) {
        changes.push(`${item.product.name} is no longer available and was removed.`);
        continue;
      }
      if (latest.price !== item.product.price) {
        changes.push(`The price of ${latest.name} changed.`);
      }
      let quantity = item.quantity;
      if (quantity > latest.stock) {
        quantity = latest.stock;
        changes.push(`Only ${latest.stock} of ${latest.name} left, so your amount was reduced.`);
      }
      next.push({ product: snapshot(latest), quantity });
    }
    setItems(next);
    return changes;
  };

  // Total number of packs, e.g. 2 cakes + 3 yam sets = 5. Shown on the cart icon.
  const count = items.reduce((sum, item) => sum + item.quantity, 0);
  const total = items.reduce((sum, item) => sum + item.product.price * item.quantity, 0);

  return (
    <CartContext.Provider
      value={{
        items, count, total, quantityOf,
        addItem, setQuantity, removeItem, clearCart, refreshItems,
      }}
    >
      {children}
    </CartContext.Provider>
  );
}

export const useCart = () => useContext(CartContext);
