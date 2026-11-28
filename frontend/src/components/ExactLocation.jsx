// "Use my exact location" for sellers applying: the device's GPS position,
// with how accurate it is, and a map link to check it's right.
//
// Unlike the buyer's location (rounded to ~1 km, see BuyerLocation.jsx),
// this is exact, because reviewers use it to check the business is real.
// It's kept private: buyers only ever see the store's area and a distance
// rounded to about 1 km.
import { useState } from "react";
import PinIcon from "./PinIcon.jsx";

const GOOD_ENOUGH_M = 100; // a reading within 100 m is good for a shop

export default function ExactLocation({ value, onChange }) {
  const [status, setStatus] = useState("idle"); // idle | locating | denied | unavailable
  const [note, setNote] = useState(null);

  function locate() {
    if (!navigator.geolocation) return setStatus("unavailable");
    setStatus("locating");
    setNote(null);
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        onChange({
          latitude: Number(coords.latitude.toFixed(6)),
          longitude: Number(coords.longitude.toFixed(6)),
          accuracy: Math.round(coords.accuracy),
        });
        setStatus("idle");
        if (coords.accuracy > GOOD_ENOUGH_M) {
          setNote("That reading isn't very precise. Go outside or turn on GPS/Wi-Fi and try again.");
        }
      },
      (error) => setStatus(error.code === 1 ? "denied" : "unavailable"),
      { enableHighAccuracy: true, timeout: 20000, maximumAge: 0 }
    );
  }

  return (
    <div className="exact-location">
      <button type="button" className="button small secondary" onClick={locate} disabled={status === "locating"}>
        <PinIcon /> {status === "locating" ? "Finding you..." : value ? "Update my location" : "Use my exact location"}
      </button>

      {value && (
        <p className="exact-location-result">
          Found you, within about {value.accuracy} m.{" "}
          <a
            href={`https://www.google.com/maps?q=${value.latitude},${value.longitude}`}
            target="_blank"
            rel="noopener noreferrer"
          >
            Check on the map
          </a>
          {" · "}
          <button type="button" className="link-button remove" onClick={() => onChange(null)}>
            Don't use it
          </button>
        </p>
      )}
      {note && <p className="field-hint">{note}</p>}
      {status === "denied" && (
        <p className="field-error">Location is blocked for this site. You can still apply with your area and address.</p>
      )}
      {status === "unavailable" && (
        <p className="field-error">Your device couldn't find your location. You can still apply with your area and address.</p>
      )}
      <p className="field-hint">
        Optional, but it helps us approve you faster. Only our reviewers see it. Buyers see your area,
        not your exact spot.
      </p>
    </div>
  );
}
