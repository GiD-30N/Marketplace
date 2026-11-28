// The map-pin marker (the rounded, pointed shape) used next to locations.
// It takes the colour of the text around it (currentColor), so it matches
// the theme instead of the red 📍 emoji, and looks the same on every phone.
export default function PinIcon({ className = "pin-icon" }) {
  return (
    <svg
      className={className}
      viewBox="0 0 24 24"
      width="1em"
      height="1em"
      aria-hidden="true"
      focusable="false"
    >
      {/* Outer shape: a circle that narrows to a point at the bottom,
          with a hole in the middle (evenodd cuts it out). */}
      <path
        fill="currentColor"
        fillRule="evenodd"
        d="M12 2a7.5 7.5 0 0 0-7.5 7.5c0 5.4 6.4 11.6 6.9 12.1a.9.9 0 0 0 1.2 0c.5-.5 6.9-6.7 6.9-12.1A7.5 7.5 0 0 0 12 2Zm0 4.6a2.9 2.9 0 1 0 0 5.8 2.9 2.9 0 0 0 0-5.8Z"
      />
    </svg>
  );
}
