from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path

from accounts.views import SupportCases

def health(request):
    """GET /api/health/ -> {"ok": true}. Render checks this to know the
    backend is up (render.yaml)."""
    return JsonResponse({"ok": True})


urlpatterns = [
    path("api/health/", health),
    path("admin/", admin.site.urls),      # Django's built-in admin panel
    path("api/auth/", include("accounts.urls")),  # sign up, log in, log out, settings
    path("api/support/cases/", SupportCases.as_view()),  # Help & support -> Report a case
    path("api/", include("store.urls")),  # our JSON API for React
    path("api/", include("orders.urls")),  # checkout, Paystack, orders
    path("api/", include("sellers.urls")),  # applying to become a seller
]

# Serve uploaded photos (/media/...) while developing. static() does
# nothing when DEBUG is off; the live site will use Cloudinary.
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
