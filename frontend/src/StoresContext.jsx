// Shared store data that several components need at once:
//   - the ranked list of stores (sidebar + store page)
//   - which stores the user has favourited
// A React "context" lets any component read these with useStores(),
// instead of passing them down through every component.
import { createContext, useCallback, useContext, useEffect, useState } from "react";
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

export function StoresProvider({ children }) {
  const [stores, setStores] = useState([]); // best rated first, from the backend
  const [favourites, setFavourites] = useState(loadFavourites); // list of store slugs

  // Reload the ranked list. Called on start and after someone rates a store.
  const refreshStores = useCallback(() => {
    getStores()
      .then(setStores)
      .catch(() => setStores([])); // pages show their own error if the backend is down
  }, []);

  useEffect(refreshStores, [refreshStores]);

  // Save favourites whenever they change.
  useEffect(() => {
    localStorage.setItem(FAVOURITES_KEY, JSON.stringify(favourites));
  }, [favourites]);

  const isFavourite = (slug) => favourites.includes(slug);

  const toggleFavourite = (slug) =>
    setFavourites((current) =>
      current.includes(slug) ? current.filter((s) => s !== slug) : [...current, slug]
    );

  return (
    <StoresContext.Provider
      value={{ stores, refreshStores, isFavourite, toggleFavourite }}
    >
      {children}
    </StoresContext.Provider>
  );
}

export const useStores = () => useContext(StoresContext);
