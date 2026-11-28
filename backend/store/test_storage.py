"""Cloudinary storage (store/storage.py), with Cloudinary itself faked:
these tests never contact the real service."""

from unittest import mock

from django.core.files.base import ContentFile
from django.test import SimpleTestCase

from store.storage import CloudinaryStorage

FAKE_ENV = {"CLOUDINARY_URL": "cloudinary://key:secret@demo-cloud"}


@mock.patch.dict("os.environ", FAKE_ENV)
class CloudinaryStorageTests(SimpleTestCase):
    def test_public_photo_is_uploaded_and_gets_an_https_link(self):
        storage = CloudinaryStorage()
        with mock.patch("cloudinary.uploader.upload") as upload:
            name = storage.save("products/3/abc123.jpg", ContentFile(b"jpeg bytes"))

        self.assertEqual(name, "products/3/abc123.jpg")
        args, kwargs = upload.call_args
        self.assertEqual(args[0], b"jpeg bytes")
        self.assertEqual(kwargs["public_id"], "products/3/abc123")  # no ".jpg": Cloudinary adds it
        self.assertEqual(kwargs["type"], "upload")
        # Cloudinary adds a version ("v1/") to links for files in folders.
        self.assertRegex(
            storage.url(name),
            r"^https://res\.cloudinary\.com/demo-cloud/image/upload/(v\d+/)?products/3/abc123\.jpg$",
        )

    def test_private_documents_have_no_public_link(self):
        storage = CloudinaryStorage(private=True)
        with mock.patch("cloudinary.uploader.upload") as upload:
            storage.save("seller-applications/7/xyz.jpg", ContentFile(b"id photo"))

        self.assertEqual(upload.call_args.kwargs["type"], "authenticated")
        with self.assertRaises(ValueError):
            storage.url("seller-applications/7/xyz.jpg")

    def test_private_documents_are_fetched_with_a_signed_address(self):
        storage = CloudinaryStorage(private=True)
        reply = mock.Mock(content=b"id photo")
        with mock.patch("store.storage.requests.get", return_value=reply) as get:
            file = storage.open("seller-applications/7/xyz.jpg")

        address = get.call_args.args[0]
        self.assertIn("/image/authenticated/s--", address)  # "s--...--" is the signature
        self.assertTrue(address.endswith("/seller-applications/7/xyz.jpg"))
        self.assertEqual(file.read(), b"id photo")
