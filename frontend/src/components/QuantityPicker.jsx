// A  [ − ]  2  [ + ]  control for choosing how many of a product to buy.
// The number can also be typed. It always stays between 1 and `max`.
//
// While typing, the box may be empty for a moment (so "1" can be deleted to
// type "20"); the real quantity only changes on a valid number, and leaving
// the box empty puts the last quantity back.
import { useEffect, useState } from "react";

export default function QuantityPicker({ value, onChange, max }) {
  const clamp = (n) => Math.min(Math.max(n, 1), max);
  const [draft, setDraft] = useState(String(value));

  // Keep the box in step when the quantity changes from outside (− / +, cart).
  useEffect(() => setDraft(String(value)), [value]);

  return (
    <div className="quantity-picker">
      <button
        type="button"
        onClick={() => onChange(clamp(value - 1))}
        disabled={value <= 1}
        aria-label="One less"
      >
        −
      </button>
      <input
        type="number"
        inputMode="numeric"
        min={1}
        max={max}
        value={draft}
        aria-label="Quantity"
        onChange={(e) => {
          const text = e.target.value;
          const n = parseInt(text, 10);
          if (Number.isNaN(n) || n < 1) {
            setDraft(text); // empty or 0 while typing: wait for more
            return;
          }
          const next = clamp(n);
          setDraft(String(next));
          onChange(next);
        }}
        onBlur={() => setDraft(String(value))}
      />
      <button
        type="button"
        onClick={() => onChange(clamp(value + 1))}
        disabled={value >= max}
        aria-label="One more"
      >
        +
      </button>
    </div>
  );
}
