// The location button (map-pin icon) in the filter menu. It shows where we think the buyer is
// ("Near you", "Yaba, Lagos", or "Set your location"), and opens a small
// panel to use the device's location or pick an area instead.
import { useEffect, useRef, useState } from "react";
import { getAreas } from "../api.js";
import { useBuyerLocation } from "../BuyerLocation.jsx";
import PinIcon from "./PinIcon.jsx";

const STATUS_MESSAGES = {
  locating: "Finding your location...",
  denied: "Location is blocked for this site. Pick your area below, or allow location in your browser settings.",
  unavailable: "Your device couldn't tell us where you are. Pick your area below.",
  imprecise:
    "Your device could only guess roughly where you are, so we didn't use it. Pick your area below, or try again with GPS or Wi-Fi turned on.",
};

export default function LocationButton() {
  const { position, status, detectLocation, chooseArea, forgetLocation } = useBuyerLocation();
  const [open, setOpen] = useState(false);
  const [areas, setAreas] = useState([]);
  const panelRef = useRef(null);

  // Load the area list the first time the panel opens.
  useEffect(() => {
    if (open && areas.length === 0) getAreas().then(setAreas).catch(() => {});
  }, [open, areas.length]);

  // Close the panel when clicking outside it or pressing Escape.
  useEffect(() => {
    if (!open) return;
    const onClick = (e) => {
      if (panelRef.current && !panelRef.current.contains(e.target)) setOpen(false);
    };
    const onKey = (e) => e.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", onClick);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onClick);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  // Group areas by state for the dropdown: { Lagos: [...], Abuja: [...] }
  const byState = areas.reduce((groups, area) => {
    (groups[area.state] ??= []).push(area);
    return groups;
  }, {});

  const label = status === "locating" ? "Locating..." : position?.label ?? "Set your location";

  return (
    <div className="location-picker" ref={panelRef}>
      <button
        type="button"
        className={position ? "location-button set" : "location-button"}
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
      >
        <PinIcon /> {label} <span aria-hidden="true">▾</span>
      </button>

      {open && (
        <div className="location-panel" role="dialog" aria-label="Your location">
          <p className="panel-title">Where are you shopping from?</p>
          <p className="muted panel-help">
            We use this to recommend well rated sellers near you. It stays on this device.
          </p>

          <button
            type="button"
            className="button small"
            onClick={() => detectLocation()}
            disabled={status === "locating"}
          >
            {status === "locating" ? "Finding you..." : "Use my current location"}
          </button>

          {STATUS_MESSAGES[status] && status !== "locating" && (
            <p className="panel-note">{STATUS_MESSAGES[status]}</p>
          )}

          <label className="panel-label">
            Or pick your area
            <select
              value={position?.source === "area" ? position.label : ""}
              onChange={(e) => {
                const area = areas.find((a) => `${a.name}, ${a.state}` === e.target.value);
                if (area) {
                  chooseArea(area);
                  setOpen(false);
                }
              }}
            >
              <option value="">Choose an area...</option>
              {Object.entries(byState).map(([state, list]) => (
                <optgroup key={state} label={state}>
                  {list.map((a) => (
                    <option key={a.name} value={`${a.name}, ${a.state}`}>
                      {a.name}
                    </option>
                  ))}
                </optgroup>
              ))}
            </select>
          </label>

          {position && (
            <button
              type="button"
              className="link-button"
              onClick={() => {
                forgetLocation();
                setOpen(false);
              }}
            >
              Don't use my location
            </button>
          )}
        </div>
      )}
    </div>
  );
}
