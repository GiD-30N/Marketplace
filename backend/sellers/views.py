"""Applying to sell.

  GET  /api/seller-terms/        the seller agreement (version + sections)
  GET  /api/seller-application/  my latest application's status (404 if none)
  POST /api/seller-application/  apply (a form upload: fields + id_photo + selfie)
"""

from django.utils import timezone
from rest_framework import status
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from store.models import Store

from .models import SellerApplication
from .serializers import ApplicationStatusSerializer, ApplySerializer
from .terms import TERMS, TERMS_VERSION


class SellerTerms(APIView):
    def get(self, request):
        return Response({
            "version": TERMS_VERSION,
            "sections": [{"heading": h, "text": t} for h, t in TERMS],
        })


class MyApplication(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser]
    throttle_scope = "applications"

    def get_throttles(self):
        # Only limit sending applications, not checking their status.
        return super().get_throttles() if self.request.method == "POST" else []

    def get(self, request):
        application = SellerApplication.objects.filter(user=request.user).first()  # newest
        if application is None:
            return Response({"detail": "No application yet."}, status=status.HTTP_404_NOT_FOUND)
        return Response(ApplicationStatusSerializer(application).data)

    def post(self, request):
        if Store.objects.filter(owner=request.user).exists():
            return Response({"detail": "You already have a store."}, status=status.HTTP_400_BAD_REQUEST)
        if SellerApplication.objects.filter(user=request.user, status=SellerApplication.PENDING).exists():
            return Response(
                {"detail": "Your application is already being reviewed."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        data = ApplySerializer(data=request.data, context={"request": request})
        data.is_valid(raise_exception=True)
        application = data.save(
            user=request.user,
            agreed_at=timezone.now(),
            agreed_from_ip=request.META.get("REMOTE_ADDR"),
        )
        return Response(ApplicationStatusSerializer(application).data, status=status.HTTP_201_CREATED)
