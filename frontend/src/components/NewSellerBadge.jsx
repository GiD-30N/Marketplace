// "New seller" tag shown to buyers on a store or product page. It means just
// that: the seller is new here (fewer than 5 orders received by buyers so
// far; see is_new_seller in store/trust.py). Hover/long-press explains it.
export default function NewSellerBadge() {
  return (
    <span
      className="new-seller-badge"
      title="This seller is new here: buyers have received fewer than 5 orders from them so far."
    >
      New seller
    </span>
  );
}

// The one label a store gets next to its name, most important first:
//   Demo (the visitor's own sandbox) > Sample store (seed data) > New seller
// store: { store_is_demo, store_is_sample, store_is_new } (a product has these)
export function StoreLabel({ store }) {
  if (store.store_is_demo) return <span className="demo-pill">Demo</span>;
  if (store.store_is_sample) {
    return (
      <span className="sample-pill" title="A made-up example store. It doesn't sell.">
        Sample store
      </span>
    );
  }
  return store.store_is_new ? <NewSellerBadge /> : null;
}
