// A  [ − ]  2  [ + ]  control for choosing how many of a product to buy.
// The number can also be typed. It always stays between 1 and `max`.

export default function QuantityPicker({ value, onChange, max }) {
  const clamp = (n) => Math.min(Math.max(n, 1), max);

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
        value={value}
        aria-label="Quantity"
        onChange={(e) => {
          const n = parseInt(e.target.value, 10);
          onChange(Number.isNaN(n) ? 1 : clamp(n)); // empty or junk -> 1
        }}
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
