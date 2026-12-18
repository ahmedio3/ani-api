"""ani-api — JSON API wrapping ani-cli-arabic providers for the ARIA app.

WSGI entrypoint (Vercel Python runtime loads `app` from main.py).
Endpoints (all GET, JSON envelope {ok, data, error}):
  /api/health
  /api/search?q=...&provider=anime3rb
  /api/details?id=...&provider=anime3rb
  /api/episodes?id=...&provider=anime3rb
  /api/streams?id=...&episode=1&provider=anime3rb   (episode_id=<id>:<ep> also accepted)
  /api/latest?provider=anime3rb&limit=20
"""
import dataclasses
import json
import time
from urllib.parse import parse_qs

from app.providers import available_providers, get_provider
from app.transport import TRANSPORT

VERSION = "0.1.1"
CACHE = {
    "/api/health": "public, max-age=60",
    "/api/search": "public, s-maxage=300, stale-while-revalidate=600",
    "/api/details": "public, s-maxage=3600, stale-while-revalidate=86400",
    "/api/episodes": "public, s-maxage=1800, stale-while-revalidate=3600",
    "/api/latest": "public, s-maxage=300, stale-while-revalidate=600",
    "/api/streams": "private, max-age=60",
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
