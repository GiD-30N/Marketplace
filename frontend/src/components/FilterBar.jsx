// The menu under the search box, in two rows:
//   [All] [Fashion & Fabrics] [Food & Baking] ...
//   [pin Near you ▾]   (●) In stock only             Sort: [Recommended ▾]
import LocationButton from "./LocationButton.jsx";

// These keys must match PRODUCT_SORTS in backend/store/views.py.
// `needsLocation` options only make sense once we know where the buyer is.
export const SORT_OPTIONS = [
  { value: "recommended", label: "Recommended" },
  { value: "nearest", label: "Nearest first", needsLocation: true },
  { value: "top_rated", label: "Top rated sellers" },
  { value: "price_low", label: "Price: low to high" },
  { value: "price_high", label: "Price: high to low" },
  { value: "newest", label: "Newest" },
];
export const DEFAULT_SORT = "recommended";

export default function FilterBar({ categories, filters, hasLocation, onChange }) {
  const { category, inStock, sort } = filters;
  const sortOptions = SORT_OPTIONS.filter((o) => hasLocation || !o.needsLocation);

  return (
    <div className="filter-bar">
      <div className="category-chips" role="group" aria-label="Category">
        <button
          type="button"
          className={!category ? "chip active" : "chip"}
          aria-pressed={!category}
          onClick={() => onChange("category", "")}
        >
          All
        </button>
        {categories.map((c) => (
          <button
            key={c.slug}
            type="button"
            className={category === c.slug ? "chip active" : "chip"}
            aria-pressed={category === c.slug}
            onClick={() => onChange("category", c.slug)}
          >
            {c.name}
          </button>
        ))}
      </div>

      <div className="filter-controls">
        <LocationButton />

        {/* A checkbox styled as an on/off switch */}
        <label className="switch">
          <input
            type="checkbox"
            checked={inStock}
            onChange={(e) => onChange("in_stock", e.target.checked ? "1" : "")}
          />
          <span className="switch-track" aria-hidden="true" />
          In stock only
        </label>

        <label className="filter-select sort">
          <span>Sort</span>
          <select
            value={sort}
            onChange={(e) => onChange("sort", e.target.value === DEFAULT_SORT ? "" : e.target.value)}
          >
            {sortOptions.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </select>
        </label>
      </div>
    </div>
  );
}
