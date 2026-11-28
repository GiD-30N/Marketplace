// A star button that adds a store to (or removes it from) the user's favourites.
import { useStores } from "../StoresContext.jsx";

export default function FavouriteButton({ slug, name, withLabel = false }) {
  const { isFavourite, toggleFavourite } = useStores();
  const on = isFavourite(slug);
  const action = on ? `Remove ${name} from favourites` : `Add ${name} to favourites`;

  return (
    <button
      type="button"
      className={on ? "fav-button on" : "fav-button"}
      onClick={() => toggleFavourite(slug)}
      aria-pressed={on}
      aria-label={action}
      title={action}
    >
      <span aria-hidden="true">{on ? "★" : "☆"}</span>
      {withLabel && (on ? " Favourited" : " Add to favourites")}
    </button>
  );
}
