"""HTTP transport: prefer curl_cffi (TLS impersonation, as upstream), fall back to requests.

curl_cffi ships manylinux wheels, so Vercel's Python builder (uv) can install it
from requirements.txt. If it ever fails to import in the deployed environment,
the API still runs on plain requests instead of crashing at import time.
"""
import os

try:
    from curl_cffi import requests  # noqa: F401
    TRANSPORT = "curl_cffi"
except Exception:  # pragma: no cover - exercised only when wheel unavailable
    import requests as _rq

    class _Session(_rq.Session):
        def __init__(self, *args, impersonate=None, timeout=None, proxies=None, **kwargs):
            super().__init__(*args, **kwargs)
            self._timeout = timeout
            if proxies:
                self.proxies.update({k: v for k, v in proxies.items() if v})

        def request(self, method, url, **kwargs):
            kwargs.setdefault("timeout", self._timeout or 10)
            return super().request(method, url, **kwargs)

    class _RequestsShim:
        Session = _Session
        get = staticmethod(_rq.get)
        post = staticmethod(_rq.post)

    requests = _RequestsShim()  # noqa: F401
    TRANSPORT = "requests-fallback"


def enabled():
    return os.environ.get("ANI_HEALTH_BROWSER") == "1"


def denial(response):
    headers = getattr(response, "headers", {}) or {}
    if headers.get("cf-mitigated", "").lower() == "challenge":
        return "Cloudflare challenge"
    if getattr(response, "status_code", None) in (401, 403, 429):
        return f"HTTP {response.status_code}"
    return None


class BrowserSession(requests.Session):  # type: ignore[misc]
    def __init__(self, **kwargs):
        proxy = os.environ.get("ANI_HEALTH_PROXY")
        if proxy:
            kwargs["proxy"] = proxy
        try:
            super().__init__(impersonate="chrome", **kwargs)
        except TypeError:
            super().__init__(**kwargs)
