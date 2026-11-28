"""Checking and cleaning product photos that sellers upload.

The browser already shrinks each photo and saves it as a JPEG before
uploading (see frontend/src/photos.js). Here we make sure that what
arrived really is a JPEG, and remove hidden data from it.

Why remove hidden data? Phone photos carry "EXIF" data: the phone model,
the date, and often the GPS position where the photo was taken, which
for a home seller is their home. Buyers should see the cake, not where
the baker lives.

How: a JPEG is a list of "segments", each starting with a 0xFF byte and
a marker byte. We copy the ones that make up the picture and drop the
ones that only carry extra information (APP1-APP15 and comments).

This is plain Python on purpose: image libraries like Pillow use compiled
files that Windows can't load from this project's very long folder path.
"""

SOI = b"\xff\xd8"  # every JPEG starts with this
EOI = b"\xff\xd9"  # ...and ends with this

APP0 = 0xE0  # JFIF header: basic info, safe to keep
APP2 = 0xE2  # may hold the colour profile (ICC), worth keeping
SOS = 0xDA  # "start of scan": the picture data follows
COM = 0xFE  # a text comment
# "Start of frame" markers hold the picture's size. Every real JPEG has one.
SOF_MARKERS = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}
# Markers that are just the marker, with no length after them
STANDALONE = {0x01} | set(range(0xD0, 0xD8))

MAX_SIDE = 6000  # pixels; the browser sends at most 1600


def clean_jpeg(data):
    """Return the photo without its hidden data.
    Raise ValueError if it isn't a whole, sensible JPEG."""
    if not data.startswith(SOI):
        raise ValueError("Not a JPEG photo.")

    out = bytearray(SOI)
    i = 2
    saw_frame = False
    while i < len(data):
        if data[i] != 0xFF:
            raise ValueError("The photo file is damaged.")
        # Any number of 0xFF "fill" bytes may come before a marker.
        while i < len(data) and data[i] == 0xFF:
            i += 1
        if i >= len(data):
            raise ValueError("The photo file is damaged.")
        marker = data[i]
        i += 1

        if marker in STANDALONE:
            out += bytes([0xFF, marker])
            continue
        if marker == 0xD9:  # end of image before any picture data
            raise ValueError("The photo has no picture in it.")

        if i + 2 > len(data):
            raise ValueError("The photo file is damaged.")
        length = int.from_bytes(data[i:i + 2], "big")  # includes these 2 bytes
        if length < 2 or i + length > len(data):
            raise ValueError("The photo file is damaged.")
        segment = data[i:i + length]
        i += length

        if marker in SOF_MARKERS:
            if length < 8:
                raise ValueError("The photo file is damaged.")
            height = int.from_bytes(segment[3:5], "big")
            width = int.from_bytes(segment[5:7], "big")
            if not (0 < width <= MAX_SIDE and 0 < height <= MAX_SIDE):
                raise ValueError("The photo is too big. Use one under 6000 × 6000 pixels.")
            saw_frame = True

        keep = (
            marker == APP0
            or (marker == APP2 and segment[2:14] == b"ICC_PROFILE\x00")
            or not (0xE1 <= marker <= 0xEF or marker == COM)
        )
        if keep:
            out += bytes([0xFF, marker]) + segment

        if marker == SOS:
            if not saw_frame:
                raise ValueError("The photo file is damaged.")
            # The rest is the picture itself, up to the end marker.
            rest = data[i:]
            end = rest.rfind(EOI)
            if end == -1:
                raise ValueError("The photo file is incomplete. Try uploading it again.")
            # Copy the picture. (Anything after the end marker, which is
            # sometimes extra hidden data, is dropped.)
            out += rest[:end + 2]
            return bytes(out)

    raise ValueError("The photo has no picture in it.")
