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
