// Shared store data that several components need at once:
//   - the recommended list of stores (sidebar): best rated first, with a
//     lift for stores this buyer keeps coming back to (the backend does the
//     ranking, see ranking.py; we send it the visit counts)
//   - which stores the user has favourited, and which they visit
// A React "context" lets any component read these with useStores(),
// instead of passing them down through every component.
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { getStores } from "./api.js";

const StoresContext = createContext(null);

// Favourites are saved in the browser (localStorage) for now, so they
// survive a page refresh. Once buyers can log in, they'll be saved to
// their account instead, so they follow them to other devices.
const FAVOURITES_KEY = "favouriteStores";

function loadFavourites() {
  try {
    return JSON.parse(localStorage.getItem(FAVOURITES_KEY)) ?? [];
  } catch {
    return []; // the saved value was broken; start fresh
  }
}

// Visits: { slug: ["2026-11-30", ...] }, the days (not times) each store was
// opened in this browser, so refreshing a page doesn't count twice. Only the
// last VISIT_DAYS days count, so the list follows what the buyer likes now.
const VISITS_KEY = "storeVisits";
const VISIT_DAYS = 60;
const DAY_MS = 24 * 60 * 60 * 1000;

function loadVisits() {
  try {
    return JSON.parse(localStorage.getItem(VISITS_KEY)) ?? {};
  } catch {
    return {};
  }
}

const today = () => new Date().toISOString().slice(0, 10);

export function StoresProvider({ children }) {
  const [stores, setStores] = useState([]); // recommended first, from the backend
  const [favourites, setFavourites] = useState(loadFavourites); // list of store slugs
  const [visits, setVisits] = useState(loadVisits);

  // "ada-cakes:7,tobi-gadgets:1": on how many days each store was visited.
  // Sent with the store list and the home page's products.
  const visitsParam = useMemo(
    () =>
      Object.entries(visits)
        .map(([slug, days]) => `${slug}:${days.length}`)
        .sort()
        .join(","),
    [visits]
  );

  // Reload the ranked list. Called on start, after someone rates a store,
  // and when the visit counts change (at most once per store per day).
  const refreshStores = useCallback(() => {
    getStores(null, visitsParam)
      .then(setStores)
      .catch(() => setStores([])); // pages show their own error if the backend is down
  }, [visitsParam]);

  useEffect(refreshStores, [refreshStores]);

  // Save favourites whenever they change.
  useEffect(() => {
    localStorage.setItem(FAVOURITES_KEY, JSON.stringify(favourites));
  }, [favourites]);

  // Count a visit to a store (its page, or one of its products) once a day.
  const recordVisit = useCallback((slug) => {
    if (!slug) return;
    setVisits((current) => {
      const day = today();
      if (current[slug]?.includes(day)) return current;
      const cutoff = new Date(Date.now() - VISIT_DAYS * DAY_MS).toISOString().slice(0, 10);
      const next = {};
      for (const [s, days] of Object.entries(current)) {
        const recent = days.filter((d) => d >= cutoff);
        if (recent.length) next[s] = recent;
      }
      next[slug] = [...(next[slug] ?? []), day];
      localStorage.setItem(VISITS_KEY, JSON.stringify(next));
      return next;
    });
  }, []);

  const isFavourite = (slug) => favourites.includes(slug);

  const toggleFavourite = (slug) =>
    setFavourites((current) =>
      current.includes(slug) ? current.filter((s) => s !== slug) : [...current, slug]
    );

  return (
    <StoresContext.Provider
      value={{ stores, refreshStores, isFavourite, toggleFavourite, recordVisit, visitsParam }}
    >
      {children}
    </StoresContext.Provider>
  );
}

export const useStores = () => useContext(StoresContext);
