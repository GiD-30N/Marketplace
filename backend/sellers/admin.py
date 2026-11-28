"""Reviewing seller applications in the admin panel (/admin/).

Open an application to see everything they sent, with the ID photo and
the selfie side by side. Check:
  - the selfie shows a real person following the instruction (e.g. 3 fingers),
  - it's the same face as on the ID,
  - the legal name and ID number match the ID photo,
  - the business sounds genuine.
Then choose Approve (creates their store) or Reject (write the reason;
they'll see it and can apply again), and Save.

ID photos and selfies are private: they open only through this panel,
for logged-in staff.
"""

from django import forms
from django.contrib import admin, messages
from django.http import FileResponse, Http404
from django.urls import path, reverse
from django.utils.html import format_html

from . import services
from .models import SellerApplication

KEEP, APPROVE, REJECT = "", "approve", "reject"


class ReviewForm(forms.ModelForm):
    decision = forms.ChoiceField(
        choices=[(KEEP, "No decision yet"), (APPROVE, "Approve: open their store"),
                 (REJECT, "Reject: tell them why below")],
        required=False,
    )

    class Meta:
        model = SellerApplication
        fields = ["review_note"]

    def clean(self):
        data = super().clean()
        if data.get("decision") == REJECT and not data.get("review_note", "").strip():
            self.add_error("review_note", "Say why you're rejecting, so they know what to fix.")
        return data


@admin.register(SellerApplication)
class SellerApplicationAdmin(admin.ModelAdmin):
    form = ReviewForm
    list_display = ["store_name", "legal_name", "area", "id_type", "status", "created_at"]
    list_filter = ["status", "business_type", "id_type"]
    search_fields = ["store_name", "legal_name", "phone", "user__email"]
    readonly_fields = [
        "documents", "status", "user", "store_name", "description", "main_category",
        "business_type", "cac_number", "area", "street_address", "map_link",
        "legal_name", "phone", "id_type", "id_number", "selfie_challenge",
        "terms_version", "signature", "agreed_at", "agreed_from_ip",
        "reviewed_by", "reviewed_at", "store",
    ]
    fieldsets = [
        ("Decision", {"fields": ["status", "decision", "review_note", "reviewed_by", "reviewed_at", "store"]}),
        ("Identity", {"fields": ["documents", "legal_name", "id_type", "id_number", "phone", "user"]}),
        ("Business", {"fields": ["store_name", "description", "main_category", "business_type", "cac_number"]}),
        ("Location (private)", {"fields": ["area", "street_address", "map_link"]}),
        ("Agreement", {"fields": ["terms_version", "signature", "agreed_at", "agreed_from_ip"]}),
    ]

    def has_add_permission(self, request):
        return False  # applications come from the website

    # ---- showing the private photos ----

    def get_urls(self):
        view = self.admin_site.admin_view(self.document_view)
        return [path("<int:pk>/document/<str:kind>/", view, name="seller_document")] + super().get_urls()

    def document_view(self, request, pk, kind):
        """Streams an ID photo or selfie to logged-in staff only."""
        if kind not in ("id_photo", "selfie"):
            raise Http404
        application = self.get_object(request, pk)
        if application is None or not self.has_view_permission(request, application):
            raise Http404
        response = FileResponse(getattr(application, kind).open("rb"), content_type="image/jpeg")
        response["Cache-Control"] = "private, no-store"  # don't keep copies in browser caches
        return response

    @admin.display(description="ID photo and selfie")
    def documents(self, obj):
        def img(kind, label):
            url = reverse("admin:seller_document", args=[obj.pk, kind])
            return format_html(
                '<figure style="margin:0 16px 0 0;display:inline-block;vertical-align:top">'
                '<a href="{0}" target="_blank"><img src="{0}" style="max-width:320px;max-height:320px;'
                'border-radius:8px;border:1px solid #ccc"></a><figcaption>{1}</figcaption></figure>',
                url, label,
            )
        return format_html(
            "{}{}<p><strong>Selfie instruction:</strong> {}</p>",
            img("id_photo", "ID photo"), img("selfie", "Selfie"), obj.selfie_challenge,
        )

    @admin.display(description="On the map")
    def map_link(self, obj):
        accuracy = f" (GPS, within {obj.location_accuracy_m} m)" if obj.location_accuracy_m else " (area centre)"
        return format_html(
            '<a href="https://www.google.com/maps?q={},{}" target="_blank">Open in Google Maps</a>{}',
            obj.latitude, obj.longitude, accuracy,
        )

    # ---- acting on the decision ----

    def save_model(self, request, obj, form, change):
        decision = form.cleaned_data.get("decision")
        note = form.cleaned_data.get("review_note", "")
        try:
            if decision == APPROVE:
                services.approve(obj, request.user, note)
                messages.success(request, f"Approved. {obj.store_name} is now open.")
                return
            if decision == REJECT:
                services.reject(obj, request.user, note)
                messages.warning(request, "Rejected. The applicant will see your note.")
                return
        except ValueError as error:
            messages.error(request, str(error))
            return
        super().save_model(request, obj, form, change)
