from django.urls import path

from . import views

urlpatterns = [
    path("seller-terms/", views.SellerTerms.as_view()),
    path("seller-application/", views.MyApplication.as_view()),
]
