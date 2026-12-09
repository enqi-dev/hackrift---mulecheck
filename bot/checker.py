"""Pick how the bots score an ad. Both return the /check contract in frontend/api_client.py."""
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


class EngineChecker:
    def __init__(self):
        if settings.ROOT not in sys.path:
            sys.path.insert(0, settings.ROOT)
        from backend.engine import MuleCheckEngine      # needs pandas + scikit-learn
        self.engine = MuleCheckEngine()

    def check(self, text):
        return self.engine.check(text)


def get_checker():
    url = settings.get("MULECHECK_API_URL")
    if url:
        return ApiChecker(url)
    try:
        return EngineChecker()
    except ImportError as e:
        raise SystemExit(f"Could not load the engine ({e}). Run: pip install -r backend/requirements.txt "
                         "or set MULECHECK_API_URL to a running backend.")
