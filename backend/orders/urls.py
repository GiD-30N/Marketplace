from django.urls import path

from . import views

urlpatterns = [
    path("checkout/", views.StartCheckout.as_view()),
    path("checkout/<str:reference>/verify/", views.VerifyCheckout.as_view()),
    path("paystack/webhook/", views.PaystackWebhook.as_view()),
    path("orders/", views.BuyerOrders.as_view()),
    path("orders/<int:pk>/received/", views.OrderReceived.as_view()),
    path("orders/<int:pk>/rating/", views.OrderRating.as_view()),
    path("orders/<int:pk>/problem/", views.ReportProblem.as_view()),
    path("my-store/orders/", views.SellerOrders.as_view()),
    path("my-store/orders/<int:pk>/", views.SellerOrderUpdate.as_view()),
    path("my-store/orders/<int:pk>/confirm-delivery/", views.SellerConfirmDelivery.as_view()),
    path("banks/", views.Banks.as_view()),
    path("my-store/income/", views.MyIncome.as_view()),
    path("my-store/payout-account/", views.MyPayoutAccount.as_view()),
    path("my-store/payout-account/check/", views.CheckPayoutAccount.as_view()),
    path("cron/release-payouts/", views.ReleasePayoutsCron.as_view()),  # Vercel's daily job
]
