// Shared store data that several components need at once:
//   - the recommended list of stores (sidebar): best rated first, with a
//     lift for stores this buyer keeps coming back to (see visitBoost)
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

// Ratings come first; visits nudge. A store's score is its weighted rating
// (1 to 5, from the backend) plus up to 1 extra star for visits, growing
// more slowly the more often: 1 day of visits +0.25, 3 days +0.5,
// 7 days +0.75, 15+ days +1. So a 4.2 store visited on 7 days (4.95)
// passes a 4.8 store never opened, but one visit doesn't beat a far better
// store.
function visitBoost(days) {
  return Math.min(1, Math.log2(1 + days) / 4);
}

export function StoresProvider({ children }) {
  const [rated, setRated] = useState([]); // best rated first, from the backend
  const [favourites, setFavourites] = useState(loadFavourites); // list of store slugs
  const [visits, setVisits] = useState(loadVisits);

  // Reload the ranked list. Called on start and after someone rates a store.
  const refreshStores = useCallback(() => {
    getStores()
      .then(setRated)
      .catch(() => setRated([])); // pages show their own error if the backend is down
  }, []);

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

  // The recommended order. Ties keep the backend's order (rating, then A-Z).
  const stores = useMemo(() => {
    const score = (store) =>
      (store.rating_score ?? 0) + visitBoost(visits[store.slug]?.length ?? 0);
    return rated
      .map((store, i) => ({ store, i, s: score(store) }))
      .sort((a, b) => b.s - a.s || a.i - b.i)
      .map(({ store }) => store);
  }, [rated, visits]);

  const isFavourite = (slug) => favourites.includes(slug);

  const toggleFavourite = (slug) =>
    setFavourites((current) =>
      current.includes(slug) ? current.filter((s) => s !== slug) : [...current, slug]
    );

  return (
    <StoresContext.Provider
      value={{ stores, refreshStores, isFavourite, toggleFavourite, recordVisit }}
    >
      {children}
    </StoresContext.Provider>
  );
}

export const useStores = () => useContext(StoresContext);
