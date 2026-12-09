"""How Patrol scores an ad. Anything with .check(text) -> the /check contract works."""
import json
import sys
import urllib.request

from . import settings


class ApiChecker:
    def __init__(self, url):
        self.url = url.rstrip("/")

    def check(self, text):
        req = urllib.request.Request(self.url + "/check", data=json.dumps({"text": text}).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)


def get_checker():
    """MULECHECK_API_URL if set, else the same MuleCheckService the Telegram bot and API use."""
    url = settings.get("MULECHECK_API_URL")
    if url:
        return ApiChecker(url)
    if settings.ROOT not in sys.path:
        sys.path.insert(0, settings.ROOT)
    try:
        from backend.service import MuleCheckService      # needs pandas + scikit-learn
    except ImportError as e:
        raise SystemExit(f"Could not load the checker ({e}). Run: pip install -r backend/requirements.txt "
                         "or set MULECHECK_API_URL to a running backend.")
    return MuleCheckService()
