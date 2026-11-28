"""Checking a "Continue with Google" sign-in.

Google's button gives the frontend a "credential" (an ID token): a string
signed by Google that says "this person is ada@gmail.com". Anyone could
send us a made-up one, so we ask Google to check it before trusting it.

We use Google's tokeninfo service, which checks the signature and expiry
for us. Then we check it was made for OUR Client ID (otherwise a sign-in
from some other website could be replayed here) and came from Google.

Why not Google's Python library? It needs the `cryptography` package,
whose compiled files Windows can't load from very long folder paths.
tokeninfo only needs `requests`. Google suggests the library once traffic
is high; switching later only means changing verify_google_credential().
"""

import time

import requests

TOKENINFO_URL = "https://oauth2.googleapis.com/tokeninfo"
GOOGLE_ISSUERS = {"accounts.google.com", "https://accounts.google.com"}


class GoogleUnavailable(Exception):
    """We couldn't reach Google (no internet, Google down)."""


def verify_google_credential(credential, client_id):
    """Return the sign-in's details ({"email", "email_verified", "given_name", ...})
    if it's genuine and meant for us. Raise ValueError if it isn't."""
    try:
        res = requests.get(TOKENINFO_URL, params={"id_token": credential}, timeout=10)
    except requests.RequestException as error:
        raise GoogleUnavailable() from error

    if res.status_code >= 500:  # a problem on Google's side, not the credential
        raise GoogleUnavailable()
    if res.status_code != 200:  # Google says it's fake, broken or expired
        raise ValueError("Google rejected the credential")

    info = res.json()
    if info.get("aud") != client_id:
        raise ValueError("Credential was made for a different app")
    if info.get("iss") not in GOOGLE_ISSUERS:
        raise ValueError("Credential wasn't issued by Google")
    if int(info.get("exp", 0)) < time.time():
        raise ValueError("Credential has expired")

    # tokeninfo sends true/false as the strings "true"/"false"
    info["email_verified"] = str(info.get("email_verified")).lower() == "true"
    return info
