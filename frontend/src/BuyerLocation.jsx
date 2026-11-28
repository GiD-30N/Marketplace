// Where the buyer is, so the site can recommend nearby, well rated sellers.
//
// Two ways to know it:
//   1. "gps":  the browser shares the device's location (the buyer is asked first).
//   2. "area": the buyer picks their area from a list, e.g. Yaba, Lagos.
//
// Privacy: the position is rounded to about 1 km before it's saved or sent,
// and it's only kept in this browser. The backend never stores it.
//
// Use it in any component with:  const { position, ... } = useBuyerLocation();
import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { getAreas } from "./api.js";

const BuyerLocationContext = createContext(null);
const STORAGE_KEY = "buyerLocation";
// Set when the buyer taps "Don't use my location", so we stop asking.
const OFF_KEY = "buyerLocationOff";

// 2 decimal places of latitude/longitude is about 1.1 km.
const roughly = (n) => Math.round(n * 100) / 100;

// A reading less precise than this is probably a guess from the internet
// connection (which often says "Lagos" for anyone in Nigeria), so we don't
// trust it and ask the buyer to pick their area instead.
const MAX_ERROR_METRES = 5000;
// Name the nearest area in the label only if it's this close.
const NAME_AREA_WITHIN_KM = 25;

// Straight-line distance between two points on Earth, in km.
function distanceKm(lat1, lng1, lat2, lng2) {
  const rad = Math.PI / 180;
  const dLat = (lat2 - lat1) * rad;
  const dLng = (lng2 - lng1) * rad;
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(lat1 * rad) * Math.cos(lat2 * rad) * Math.sin(dLng / 2) ** 2;
  return 2 * 6371 * Math.asin(Math.sqrt(a));
}

// "Near Yaba, Lagos" if a known area is close by, else "Near you".
// This lets the buyer see at a glance if their device got it wrong.
async function nearLabel(lat, lng) {
  try {
    const areas = await getAreas();
    let best = null;
    for (const area of areas) {
      const km = distanceKm(lat, lng, area.lat, area.lng);
      if (!best || km < best.km) best = { area, km };
    }
    if (best && best.km <= NAME_AREA_WITHIN_KM) {
      return `Near ${best.area.name}, ${best.area.state}`;
    }
  } catch {
    // No area list (backend down?): the plain label is fine.
  }
  return "Near you";
}

function loadSaved() {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY));
  } catch {
    return null;
  }
}

export function BuyerLocationProvider({ children }) {
  // { lat, lng, label, source: "gps" | "area" } or null
  const [position, setPosition] = useState(loadSaved);
  // idle | locating | denied | unavailable | imprecise
  const [status, setStatus] = useState("idle");

  // Save it (or forget it) whenever it changes.
  useEffect(() => {
    if (position) {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(position));
      localStorage.removeItem(OFF_KEY);
    } else {
      localStorage.removeItem(STORAGE_KEY);
    }
  }, [position]);

  // Ask the browser for the device's location.
  const detectLocation = useCallback(() => {
    if (!navigator.geolocation) {
      setStatus("unavailable");
      return;
    }
    setStatus("locating");
    navigator.geolocation.getCurrentPosition(
      async (result) => {
        const { latitude, longitude, accuracy } = result.coords;
        // Too rough to trust: keep whatever we had and ask for an area.
        if (accuracy > MAX_ERROR_METRES) {
          setStatus("imprecise");
          return;
        }
        const lat = roughly(latitude);
        const lng = roughly(longitude);
        setPosition({ lat, lng, label: await nearLabel(lat, lng), source: "gps" });
        setStatus("idle");
      },
      (error) => {
        // code 1 = the buyer said no; anything else = the device couldn't tell
        setStatus(error.code === 1 ? "denied" : "unavailable");
      },
      // High accuracy lets phones use GPS instead of a rough guess from
      // phone masts or the internet connection. It can take a few seconds.
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 10 * 60 * 1000 }
    );
  }, []);

  // The buyer picked an area from the list instead.
  const chooseArea = (area) => {
    setPosition({
      lat: area.lat,
      lng: area.lng,
      label: `${area.name}, ${area.state}`,
      source: "area",
    });
    setStatus("idle");
  };

  const forgetLocation = () => {
    setPosition(null);
    setStatus("idle");
    localStorage.setItem(OFF_KEY, "1");
  };

  // First visit: ask automatically, once. If the buyer already said yes or
  // no before, the browser remembers and answers without asking again.
  // Skipped if the buyer turned location off.
  useEffect(() => {
    if (!loadSaved() && !localStorage.getItem(OFF_KEY)) detectLocation();
  }, [detectLocation]);

  return (
    <BuyerLocationContext.Provider
      value={{ position, status, detectLocation, chooseArea, forgetLocation }}
    >
      {children}
    </BuyerLocationContext.Provider>
  );
}

export const useBuyerLocation = () => useContext(BuyerLocationContext);
