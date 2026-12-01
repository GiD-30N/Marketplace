"""API views. Each one answers a request from the React app with JSON.

Browsing needs no login. A logged-in user can open their own store
(MyStore) and manage its products (MyProducts, MyProduct).

Any list or page that shows distances accepts the buyer's position as
?lat=6.51&lng=3.37. The frontend rounds it to about 1 km before sending,
and the backend never saves it.

The ranking rules (ratings, distance, "recommended") are in ranking.py.
"""

import uuid

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db.models import Avg, Count, ProtectedError
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from . import sales, trust
from .areas import AREAS
from .models import Category, Product, Store, visible_stores
from .photos import clean_jpeg
from .ranking import (
    boost_for, buyer_position, buyer_visits, rating_score, recommended_score,
    store_distance, store_score, with_ratings,
)
from .serializers import (
    CategorySerializer, ProductSerializer, RatingSerializer,
    SellerProductSerializer, StoreSerializer,
)


def with_store_info(products):
    """Add each product's store rating averages (for the ★ on product cards)
    and how many of it have sold."""
    return products.select_related("store", "category").annotate(
        store_avg_service=Avg("store__ratings__service"),
        store_avg_product=Avg("store__ratings__product"),
        store_rating_count=Count("store__ratings"),
        sold_count=sales.product_sold_count(),
    )


def add_distances(items, position, get_store=lambda item: item):
    """Set .distance_km on each store or product (None if unknown)."""
    for item in items:
        item.distance_km = store_distance(get_store(item), position)
    return items


def shop_products(request):
    """Active products this visitor may see (sandbox stores only to their owner)."""
    return Product.objects.filter(is_active=True, store__in=visible_stores(request.user))


def product_rating(product):
    return rating_score(
        product.store_avg_service, product.store_avg_product, product.store_rating_count
    )


# The ways the product list can be sorted: ?sort=<key>. Each is a function
# that gives a product its sort key; smaller keys come first.
FAR_AWAY = float("inf")  # products from stores with no map location go last
PRODUCT_SORTS = {
    # Well rated AND close, lifted for stores the buyer visits often
    # (p.visit_boost, set in ProductList). Sold-out products go to the end.
    "recommended": lambda p: (
        p.stock == 0,
        -recommended_score(product_rating(p) + p.visit_boost, p.distance_km),
    ),
    "nearest": lambda p: (p.distance_km if p.distance_km is not None else FAR_AWAY,),
    "top_rated": lambda p: (-product_rating(p),),
    "price_low": lambda p: (p.price,),
    "price_high": lambda p: (-p.price,),
    "newest": lambda p: (-p.created_at.timestamp(),),
}


class ProductList(generics.ListAPIView):
    """GET /api/products/  -> active products, "recommended" order by default.
    Optional, and they can be combined:
      ?search=cake          name contains "cake"
      ?category=fashion     only that category (its slug)
      ?in_stock=1           hide sold-out products
      ?ids=3,7,12           only these products (the cart uses this)
      ?lat=6.51&lng=3.37    the buyer's position, for distances
      ?sort=recommended     recommended | nearest | top_rated |
                            price_low | price_high | newest
      ?visits=slug:days,..  stores the buyer visits often rank higher in
                            "recommended" (see ranking.py)
    """

    serializer_class = ProductSerializer

    def get_queryset(self):
        params = self.request.query_params
        products = with_store_info(shop_products(self.request))

        search = params.get("search")
        if search:
            products = products.filter(name__icontains=search)

        category = params.get("category")
        if category:
            products = products.filter(category__slug=category)

        if params.get("in_stock") == "1":
            products = products.filter(stock__gt=0)

        ids = params.get("ids")
        if ids is not None:
            wanted = [int(i) for i in ids.split(",") if i.strip().isdigit()]
            products = products.filter(id__in=wanted)

        # Sorting happens in Python because it mixes ratings and distance.
        # That's fine for thousands of products; with far more, it would move
        # into the database (PostGIS can do distance there).
        position = buyer_position(params)
        products = add_distances(list(products), position, lambda p: p.store)
        visits = buyer_visits(params)
        for product in products:
            product.visit_boost = boost_for(product.store.slug, visits)

        sort = params.get("sort")
        if sort not in PRODUCT_SORTS:
            sort = "recommended"
        # Ties: newest first. Python's sort is "stable", so sorting by
        # newest first and then by the chosen key keeps that tie order.
        products.sort(key=PRODUCT_SORTS["newest"])
        products.sort(key=PRODUCT_SORTS[sort])
        if sort == "recommended":  # real sellers before the sample stores
            products.sort(key=lambda p: p.store.is_sample)
        return products


class ProductDetail(generics.RetrieveAPIView):
    """GET /api/products/<id>/  -> one product (?lat=&lng= for its distance)."""

    serializer_class = ProductSerializer

    def get_queryset(self):
        return with_store_info(shop_products(self.request))

    def get_object(self):
        product = super().get_object()
        add_distances([product], buyer_position(self.request.query_params), lambda p: p.store)
        product.store_is_new = trust.is_new_seller(product.store)  # the "New seller" badge
        return product


class CategoryList(generics.ListAPIView):
    """GET /api/categories/  -> all categories, A to Z (the category menu)."""

    queryset = Category.objects.all()
    serializer_class = CategorySerializer


class AreaList(APIView):
    """GET /api/areas/  -> areas a buyer can pick when the browser can't share
    their location: [{"name": "Yaba", "state": "Lagos", "lat": .., "lng": ..}, ...]
    """

    def get(self, request):
        return Response(AREAS)


class StoreList(generics.ListAPIView):
    """GET /api/stores/  -> all stores, recommended first (the sidebar):
    best rated, lifted for stores the buyer visits often (?visits=, see
    ranking.py). With ?lat=&lng=, each store also gets its distance."""

    serializer_class = StoreSerializer

    def get_queryset(self):
        params = self.request.query_params
        stores = list(with_ratings(visible_stores(self.request.user)))
        add_distances(stores, buyer_position(params))
        visits = buyer_visits(params)
        # Highest score first; stores with equal scores go A to Z.
        # Sample stores (seed data) after every real one.
        return sorted(
            stores,
            key=lambda s: (s.is_sample, -(store_score(s) + boost_for(s.slug, visits)), s.name),
        )


class StoreDetail(generics.RetrieveAPIView):
    """GET /api/stores/<slug>/  -> one store's info, ratings and distance."""

    serializer_class = StoreSerializer
    lookup_field = "slug"

    def get_queryset(self):
        return with_ratings(visible_stores(self.request.user))

    def get_object(self):
        store = super().get_object()
        add_distances([store], buyer_position(self.request.query_params))
        store.is_new_seller = trust.is_new_seller(store)  # the "New seller" badge
        # Sales of products no longer listed, so the page's numbers add up
        store.unlisted_sold_count = sales.unlisted_sold_count(store)
        return store


class MyStore(APIView):
    """GET /api/my-store/  -> the logged-in user's store, or 404 if they have none.

    Stores aren't opened here: people apply to sell, and a reviewer's
    approval creates the store (see the sellers app)."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        store = get_object_or_404(with_ratings(Store.objects.filter(owner=request.user)))
        return Response(StoreSerializer(store).data)


def check_product_limit(store):
    """Turn a new-seller limit into a 400 the product form can show."""
    try:
        trust.check_can_show_another_product(store)
    except trust.LimitReached as error:
        raise ValidationError({"is_active": [str(error)]})


class MyStanding(APIView):
    """GET /api/my-store/standing/  -> new-seller limits and progress, for the dashboard:
    {"trusted", "reason", "limits": {...} or {}, "usage": {...}, "progress": [...]}"""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        s = trust.standing(own_store(request))
        progress = [
            {"label": "Orders buyers received", "have": s.delivered_orders,
             "need": trust.EARN["delivered_orders"]},
            {"label": "Ratings from buyers", "have": s.ratings, "need": trust.EARN["ratings"]},
            {"label": "Average rating", "have": s.average, "need": trust.EARN["average"], "stars": True},
        ]
        return Response({
            "trusted": s.trusted,
            "reason": s.reason,
            "limits": s.limits,
            "usage": {"active_products": s.active_products, "open_orders": s.open_orders},
            "cancel_rate": round(s.cancel_rate, 2),
            "max_cancel_rate": trust.EARN["max_cancel_rate"],
            "progress": progress,
        })


def own_store(request):
    """The logged-in user's store, or a 404 if they haven't opened one."""
    return get_object_or_404(Store, owner=request.user)


class MyProducts(generics.ListCreateAPIView):
    """Seller dashboard: the logged-in seller's products.
    GET  /api/my-store/products/  -> all of them, hidden ones too, newest first
    POST /api/my-store/products/  -> add one: {"name", "price", "stock", ...}
    """

    permission_classes = [IsAuthenticated]
    serializer_class = SellerProductSerializer

    def get_queryset(self):
        return own_store(self.request).products.select_related("category")

    def perform_create(self, serializer):
        # Always the seller's own store, whatever the browser sends.
        store = own_store(self.request)
        if serializer.validated_data.get("is_active", True):
            check_product_limit(store)  # new sellers: max products showing at once
        serializer.save(store=store)


class MyProduct(generics.RetrieveUpdateDestroyAPIView):
    """One of the logged-in seller's products.
    GET    /api/my-store/products/<id>/  -> the product
    PATCH  /api/my-store/products/<id>/  -> change some fields, e.g. {"stock": 12}
    DELETE /api/my-store/products/<id>/  -> delete it for good

    Another seller's product gives 404, as if it didn't exist, because the
    lookup only searches this seller's own products.
    A product that has been ordered can't be deleted (sellers hide it
    instead), so old orders still show what was bought.
    """

    permission_classes = [IsAuthenticated]
    serializer_class = SellerProductSerializer
    http_method_names = ["get", "patch", "delete"]  # no PUT: PATCH is enough

    def get_queryset(self):
        return own_store(self.request).products.select_related("category")

    def perform_update(self, serializer):
        product = serializer.instance
        if serializer.validated_data.get("is_active") and not product.is_active:
            check_product_limit(product.store)  # showing a hidden product again
        serializer.save()

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:  # OrderItem.product is PROTECT
            return Response(
                {"detail": "This product has been ordered, so it can't be deleted. Hide it instead."},
                status=status.HTTP_400_BAD_REQUEST,
            )


# 4 MB: Vercel refuses requests over 4.5 MB. The browser shrinks photos to
# 1600 px first (frontend/src/photos.js), so they're usually 200-500 KB.
MAX_PHOTO_BYTES = 4 * 1024 * 1024


class MyPhotos(APIView):
    """POST /api/my-store/photos/  (a form upload with one file, "photo")
    -> {"url": "http://.../media/products/3/9f2c....jpg"}

    The seller's product form uploads the photo as soon as it's picked,
    then saves this URL as the product's image_url. That way it works the
    same for new products and for changing an existing product's photo.

    Files are kept in backend/media/ for now. Moving to Cloudinary later
    only changes where they're stored; image_url stays a plain link.
    """

    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser]
    throttle_scope = "uploads"

    def post(self, request):
        store = own_store(request)
        photo = request.FILES.get("photo")
        if photo is None:
            return Response({"photo": ["Choose a photo to upload."]}, status=status.HTTP_400_BAD_REQUEST)
        if photo.size > MAX_PHOTO_BYTES:
            return Response(
                {"photo": ["That photo is too large (over 4 MB)."]}, status=status.HTTP_400_BAD_REQUEST
            )
        try:
            cleaned = clean_jpeg(photo.read())
        except ValueError as error:
            return Response({"photo": [str(error)]}, status=status.HTTP_400_BAD_REQUEST)

        # A random name: nobody can guess other photos' addresses, and two
        # uploads never overwrite each other.
        name = default_storage.save(f"products/{store.id}/{uuid.uuid4().hex}.jpg", ContentFile(cleaned))
        url = request.build_absolute_uri(default_storage.url(name))
        return Response({"url": url}, status=status.HTTP_201_CREATED)


class StoreProducts(generics.ListAPIView):
    """GET /api/stores/<slug>/products/  -> that store's products, newest first."""

    serializer_class = ProductSerializer

    def get_queryset(self):
        return with_store_info(shop_products(self.request).filter(store__slug=self.kwargs["slug"]))


class StoreRatings(generics.ListAPIView):
    """GET /api/stores/<slug>/ratings/  -> that store's ratings, newest first.
    Adding a rating happens on an order: POST /api/orders/<id>/rating/,
    so only real buyers can rate."""

    serializer_class = RatingSerializer

    def get_queryset(self):
        store = get_object_or_404(visible_stores(self.request.user), slug=self.kwargs["slug"])
        return store.ratings.all()[:20]
