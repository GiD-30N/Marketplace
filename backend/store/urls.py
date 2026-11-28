from django.urls import path

from . import views

urlpatterns = [
    path("products/", views.ProductList.as_view()),
    path("products/<int:pk>/", views.ProductDetail.as_view()),
    path("categories/", views.CategoryList.as_view()),
    path("areas/", views.AreaList.as_view()),
    path("my-store/", views.MyStore.as_view()),
    path("my-store/standing/", views.MyStanding.as_view()),
    path("my-store/photos/", views.MyPhotos.as_view()),
    path("my-store/products/", views.MyProducts.as_view()),
    path("my-store/products/<int:pk>/", views.MyProduct.as_view()),
    path("stores/", views.StoreList.as_view()),
    path("stores/<slug:slug>/", views.StoreDetail.as_view()),
    path("stores/<slug:slug>/products/", views.StoreProducts.as_view()),
    path("stores/<slug:slug>/ratings/", views.StoreRatings.as_view()),
]
