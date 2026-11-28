"""How stores and products are ranked: ratings, distance, and the mix of both.

Kept in one file so the rules are easy to find and change.
"""

from math import asin, cos, radians, sin, sqrt

from django.db.models import Avg, Count

from .sales import store_sold_count

# ---- Ratings ----
# Sorting by plain average is unfair: a new store with one 5-star rating
# would beat a store with 4.8 from 200 buyers. So every store starts with
# PRIOR_COUNT pretend ratings of PRIOR_STARS. Real ratings slowly outweigh
# them: a few ratings move the score a little, many ratings move it a lot.
PRIOR_STARS = 3.0
PRIOR_COUNT = 5


def with_ratings(stores):
    """Add each store's rating averages and count, and how many packs it has
    sold (so buyers can judge "4.8★ from 3 sales" vs "4.6★ from 500"),
    all worked out by the database."""
    return stores.annotate(
        avg_service=Avg("ratings__service"),
        avg_product=Avg("ratings__product"),
        rating_count=Count("ratings"),
        sold_count=store_sold_count(),
    )


def rating_score(avg_service, avg_product, count):
    """A store's weighted rating, 1 to 5 (see PRIOR_STARS above)."""
    if not count:
        return PRIOR_STARS
    average = (avg_service + avg_product) / 2
    return (PRIOR_STARS * PRIOR_COUNT + average * count) / (PRIOR_COUNT + count)


def store_score(store):
    """rating_score() for a store that went through with_ratings()."""
    return rating_score(store.avg_service, store.avg_product, store.rating_count)


# ---- Distance ----

def distance_km(lat1, lng1, lat2, lng2):
    """Straight-line distance between two points on Earth, in kilometres
    (the "haversine" formula). Road distance is usually a bit longer."""
    lat1, lng1, lat2, lng2 = map(radians, (lat1, lng1, lat2, lng2))
    a = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lng2 - lng1) / 2) ** 2
    return 2 * 6371 * asin(sqrt(a))  # 6371 km = Earth's radius


def buyer_position(params):
    """Read ?lat=..&lng=.. from a request. Returns (lat, lng), or None if
    they're missing or not real coordinates."""
    try:
        lat, lng = float(params["lat"]), float(params["lng"])
    except (KeyError, TypeError, ValueError):
        return None
    if -90 <= lat <= 90 and -180 <= lng <= 180:
        return lat, lng
    return None


def store_distance(store, position):
    """Distance from the buyer to a store, or None if either is unknown."""
    if position is None or store.latitude is None or store.longitude is None:
        return None
    return distance_km(*position, store.latitude, store.longitude)


# ---- Recommended = well rated AND close ----
# A store's rating score is divided by (1 + distance / DISTANCE_HALVING_KM).
# So at 10 km a store counts for half; at 30 km, a quarter. Examples:
#   4.8 stars at 3 km  -> 4.8 / 1.3 = 3.7    (wins)
#   4.9 stars at 25 km -> 4.9 / 3.5 = 1.4
#   2.0 stars at 0.5 km-> 2.0 / 1.05 = 1.9   (loses to 4.7 at 5 km = 3.1)
DISTANCE_HALVING_KM = 10


def recommended_score(rating, distance):
    if distance is None:
        return rating  # no location: just the rating
    return rating / (1 + distance / DISTANCE_HALVING_KM)
