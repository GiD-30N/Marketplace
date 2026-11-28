// Shows a star rating, e.g. ★★★★☆ 4.2 (12 ratings).
// `value` is the average (or null if the store has no ratings yet).

export default function Stars({ value, count, compact = false }) {
  if (value == null) {
    return <span className="stars muted">{compact ? "New" : "No ratings yet"}</span>;
  }

  const filled = Math.round(value); // 4.2 -> 4 full stars
  const label = `${value} out of 5 stars`;

  if (compact) {
    // Short version for the sidebar: ★ 4.2
    return (
      <span className="stars" title={`${label}, ${count} ratings`}>
        <span className="star-on" aria-hidden="true">★</span> {value.toFixed(1)}
      </span>
    );
  }

  return (
    <span className="stars" title={label}>
      <span aria-hidden="true">
        <span className="star-on">{"★".repeat(filled)}</span>
        <span className="star-off">{"★".repeat(5 - filled)}</span>
      </span>{" "}
      {value.toFixed(1)}
      {count != null && (
        <span className="muted"> ({count} {count === 1 ? "rating" : "ratings"})</span>
      )}
    </span>
  );
}
