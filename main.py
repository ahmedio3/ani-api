"""ani-api — JSON API wrapping ani-cli-arabic providers for the ARIA app.

WSGI entrypoint (Vercel Python runtime loads `app` from main.py).
Endpoints (all GET, JSON envelope {ok, data, error}):
  /api/health
  /api/search?q=...&provider=anime3rb
  /api/details?id=...&provider=anime3rb
  /api/episodes?id=...&provider=anime3rb
  /api/streams?id=...&episode=1&provider=anime3rb   (episode_id=<id>:<ep> also accepted)
  /api/latest?provider=anime3rb&limit=20
  /api/rules/anime3rb.json  (declarative in-app extraction rules, raw JSON)
"""
import dataclasses
import json
import os
import time
from urllib.parse import parse_qs

from app.providers import available_providers, get_provider
from app.transport import TRANSPORT

VERSION = "0.2.0"
CACHE = {
    "/api/health": "public, max-age=60",
    "/api/search": "public, s-maxage=300, stale-while-revalidate=600",
    "/api/details": "public, s-maxage=3600, stale-while-revalidate=86400",
    "/api/episodes": "public, s-maxage=1800, stale-while-revalidate=3600",
    "/api/latest": "public, s-maxage=300, stale-while-revalidate=600",
    "/api/streams": "private, max-age=60",
    "/api/rules/anime3rb.json": "public, max-age=300, stale-while-revalidate=3600",
}


def _serialize(obj):
    if dataclasses.is_dataclass(obj):
        return dataclasses.asdict(obj)
    if isinstance(obj, dict):
        return {k: _serialize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_serialize(v) for v in obj]
    return obj


def _respond(start_response, status, payload, cache=None):
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = [
        ("Content-Type", "application/json; charset=utf-8"),
        ("Content-Length", str(len(body))),
        ("Access-Control-Allow-Origin", "*"),
    ]
    if cache:
        headers.append(("Cache-Control", cache))
    start_response(status, headers)
    return [body]


def _ok(start_response, data, path):
    return _respond(start_response, "200 OK",
                    {"ok": True, "data": _serialize(data), "error": None},
                    CACHE.get(path))


def _err(start_response, status, message):
    return _respond(start_response, status,
                    {"ok": False, "data": None, "error": message})


def _rules_response(start_response, filename):
    """Serve one declarative source-rules file as raw JSON.

    The app validates the schema strictly and only interprets selectors,
    paths, patterns and headers; this is data, never executable code.
    """
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "rules", filename)
    try:
        with open(path, "rb") as handle:
            body = handle.read(64 * 1024 + 1)
        if len(body) > 64 * 1024:
            raise ValueError("rules file too large")
        json.loads(body.decode("utf-8"))
    except Exception:
        return _err(start_response, "500 Internal Server Error",
                    "source rules unavailable")
    start_response("200 OK", [
        ("Content-Type", "application/json; charset=utf-8"),
        ("Content-Length", str(len(body))),
        ("Access-Control-Allow-Origin", "*"),
        ("Cache-Control", CACHE["/api/rules/anime3rb.json"]),
    ])
    return [body]


def app(environ, start_response):
    path = environ.get("PATH_INFO", "/").rstrip("/") or "/"
    params = {k: v[0] for k, v in parse_qs(environ.get("QUERY_STRING", "")).items()}

    if environ.get("REQUEST_METHOD") not in ("GET", "HEAD"):
        return _err(start_response, "405 Method Not Allowed", "GET only")

    if path in ("/", "/api"):
        return _ok(start_response, {
            "service": "ani-api", "version": VERSION,
            "endpoints": sorted(CACHE.keys()),
            "providers": available_providers(),
        }, "/api/health")

    if path == "/api/health":
        return _ok(start_response, {
            "status": "up", "version": VERSION, "transport": TRANSPORT,
            "providers": available_providers(), "time": int(time.time()),
        }, path)

    if path == "/api/rules/anime3rb.json":
        return _rules_response(start_response, "anime3rb.json")

    if path == "/api/proxy":
        # Anime Slayer CDN tokens are bound to the IP that resolved them
        # (this server), so the phone gets 403 on the direct link. Relay
        # the bytes from here instead. Host allowlist only: this must
        # never become an open proxy.
        from urllib.parse import urlparse
        target = params.get("url", "")
        host = (urlparse(target).hostname or "").lower()
        # Mediafire (Animeify) download links are bound to the resolving
        # IP too: from the phone they 302 to download_repair.php, an HTML
        # page ExoPlayer reports as PARSING_CONTAINER_UNSUPPORTED.
        # Relay them from here, where they were resolved.
        if not (host == "ab-hunter.com" or host.endswith(".ab-hunter.com")
                or host == "mediafire.com" or host.endswith(".mediafire.com")):
            return _err(start_response, "403 Forbidden", "host not allowed")
        from app.transport import requests as _rq
        headers = {}
        if environ.get("HTTP_RANGE"):
            headers["Range"] = environ["HTTP_RANGE"]
        try:
            r = _rq.get(target, headers=headers, timeout=30, stream=True,
                        allow_redirects=True)
        except Exception as exc:
            return _err(start_response, "502 Bad Gateway",
                        f"proxy failure: {type(exc).__name__}")
        # A repair/login HTML page is not a video: answer 502 so the app
        # retries with a fresh resolve instead of feeding HTML to the
        # player (PARSING_CONTAINER_UNSUPPORTED on the phone).
        final_url = str(getattr(r, "url", "") or "")
        ctype = (r.headers.get("Content-Type") or "").lower()
        if "download_repair" in final_url or ctype.startswith("text/html"):
            r.close()
            return _err(start_response, "502 Bad Gateway",
                        "upstream returned an HTML page, not a video")
        out_headers = [
            ("Content-Type", r.headers.get("Content-Type", "video/mp4")),
            ("Access-Control-Allow-Origin", "*"),
            ("Accept-Ranges", "bytes"),
        ]
        for key in ("Content-Length", "Content-Range"):
            if r.headers.get(key):
                out_headers.append((key, r.headers[key]))
        start_response(f"{r.status_code} {'Partial Content' if r.status_code == 206 else 'OK' if r.status_code == 200 else 'Error'}",
                       out_headers)
        def _chunks():
            try:
                for chunk in r.iter_content(chunk_size=65536):
                    if chunk:
                        yield chunk
            finally:
                r.close()
        return _chunks()

    if path == "/api/diag":
        # Diagnostic: what does the provider site actually answer from THIS
        # deployment's network? Returns status + Cloudflare headers only.
        from app.anime3rb_engine import BASE_URL, DEFAULT_HEADERS, DEFAULT_IMPERSONATE
        from app.transport import requests as _rq
        imp = params.get("imp", DEFAULT_IMPERSONATE)
        out = {"target": BASE_URL, "impersonate": imp,
               "transport": TRANSPORT}
        try:
            r = _rq.get(BASE_URL, impersonate=imp,
                        headers=DEFAULT_HEADERS, timeout=12)
            out["status"] = r.status_code
            out["cf_mitigated"] = r.headers.get("cf-mitigated")
            out["server"] = r.headers.get("server")
            out["cf_ray"] = r.headers.get("cf-ray")
            out["title"] = (r.text[r.text.find("<title>")+7:r.text.find("</title>")]
                            if "<title>" in r.text else None)
            out["body_len"] = len(r.content)
        except Exception as exc:
            out["error"] = f"{type(exc).__name__}: {exc}"[:300]
        return _ok(start_response, out, "/api/health")

    if path not in CACHE:
        return _err(start_response, "404 Not Found", f"unknown endpoint: {path}")

    provider = get_provider(params.get("provider", "anime3rb"))
    if provider is None:
        return _err(start_response, "400 Bad Request",
                    f"unknown provider: {params.get('provider')}")

    try:
        if path == "/api/search":
            q = params.get("q", "").strip()
            if not q:
                return _err(start_response, "400 Bad Request", "missing q")
            results = provider.search_anime(q)
            if not results:
                detail = getattr(provider, "search_error", None) or getattr(getattr(provider, "api", None), "search_error", None)
                if detail:
                    return _err(start_response, "502 Bad Gateway",
                                f"provider error: {detail}")
            return _ok(start_response, {"query": q, "results": results}, path)

        if path == "/api/details":
            anime_id = params.get("id", "").strip()
            if not anime_id:
                return _err(start_response, "400 Bad Request", "missing id")
            details = provider.get_anime_details(anime_id)
            if details is None:
                return _err(start_response, "404 Not Found", "anime not found")
            if not getattr(details, "thumbnail", "") and getattr(details, "episodes", "N/A") == "N/A":
                return _err(start_response, "502 Bad Gateway",
                            "provider unreachable or empty response")
            return _ok(start_response, details, path)

        if path == "/api/episodes":
            anime_id = params.get("id", "").strip()
            if not anime_id:
                return _err(start_response, "400 Bad Request", "missing id")
            episodes = provider.get_episodes(anime_id)
            if not episodes:
                return _err(start_response, "502 Bad Gateway",
                            "provider unreachable or no episodes found")
            return _ok(start_response,
                       {"id": anime_id, "episodes": episodes}, path)

        if path == "/api/streams":
            anime_id = params.get("id", "").strip()
            episode = params.get("episode", "").strip()
            episode_id = params.get("episode_id", "").strip()
            if episode_id and ":" in episode_id and not anime_id:
                anime_id, episode = episode_id.rsplit(":", 1)
            if not anime_id or not episode:
                return _err(start_response, "400 Bad Request",
                            "missing id/episode (or episode_id=<id>:<episode>)")
            servers = provider.get_streaming_servers(anime_id, episode)
            if isinstance(servers, dict) and not servers.get("Qualities"):
                servers = None
            if not servers:
                return _err(start_response, "502 Bad Gateway",
                            "no streams resolved for this episode")
            return _ok(start_response,
                       {"id": anime_id, "episode": episode, "streams": servers},
                       path)

        if path == "/api/latest":
            limit = max(1, min(50, int(params.get("limit", "20"))))
            latest = provider.get_latest_episodes(limit)
            if not latest:
                return _err(start_response, "502 Bad Gateway",
                            "provider unreachable or empty response")
            return _ok(start_response, {"episodes": latest}, path)

    except Exception as exc:  # provider/network failure -> fast, clear error
        return _err(start_response, "502 Bad Gateway",
                    f"provider failure: {type(exc).__name__}: {exc}")

    return _err(start_response, "404 Not Found", f"unknown endpoint: {path}")


if __name__ == "__main__":
    from wsgiref.simple_server import make_server
    print("ani-api dev server on http://127.0.0.1:8000")
    make_server("127.0.0.1", 8000, app).serve_forever()
