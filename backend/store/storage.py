"""Saving uploaded files to Cloudinary (the live site).

Free hosting (Render) wipes the server's disk on every restart, so uploads
can't live in backend/media/ there. When CLOUDINARY_URL is set (see
README, "Deploying"), files go to Cloudinary instead:

    CloudinaryStorage()              product photos: public https links
    CloudinaryStorage(private=True)  seller ID photos and selfies: stored as
                                     "authenticated" files with no public
                                     link; the admin panel fetches them
                                     with a short-lived signed address

Without CLOUDINARY_URL (your computer, the tests) nothing changes: files
stay in backend/media/ and backend/private_uploads/.

Names look like "products/3/9f2c....jpg". Cloudinary's own ID is the same
without ".jpg" (it adds the format itself).
"""

import io
import os

import cloudinary
import cloudinary.uploader
import cloudinary.utils
import requests
from django.core.files.base import File
from django.core.files.storage import Storage
from django.utils.deconstruct import deconstructible


def _public_id(name):
    return os.path.splitext(name)[0].replace("\\", "/")


@deconstructible
class CloudinaryStorage(Storage):
    def __init__(self, private=False):
        self.private = private
        # "authenticated" files need a signature to view; "upload" is public.
        self.delivery_type = "authenticated" if private else "upload"
        # (Re)reads CLOUDINARY_URL from the environment (backend/.env or the host).
        cloudinary.reset_config()
        cloudinary.config(secure=True)

    def _save(self, name, content):
        content.seek(0)
        cloudinary.uploader.upload(
            content.read(),
            public_id=_public_id(name),
            type=self.delivery_type,
            resource_type="image",
            overwrite=False,
        )
        return name

    def _open(self, name, mode="rb"):
        address, _ = cloudinary.utils.cloudinary_url(
            _public_id(name),
            type=self.delivery_type,
            resource_type="image",
            format="jpg",
            sign_url=self.private,
        )
        response = requests.get(address, timeout=20)
        response.raise_for_status()
        return File(io.BytesIO(response.content), name=name)

    def delete(self, name):
        cloudinary.uploader.destroy(_public_id(name), type=self.delivery_type, resource_type="image")

    def exists(self, name):
        # Every upload gets a random name, so there's nothing to clash with.
        return False

    def url(self, name):
        if self.private:
            raise ValueError("Private files have no public URL. Open them through the admin panel.")
        address, _ = cloudinary.utils.cloudinary_url(
            _public_id(name), type="upload", resource_type="image", format="jpg"
        )
        return address

    def size(self, name):
        raise NotImplementedError("Cloudinary file sizes aren't looked up.")
