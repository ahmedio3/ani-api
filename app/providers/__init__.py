"""Provider registry. Add new providers here; the HTTP layer stays unchanged.

`status` is the last verified state on the live Vercel deployment
(2026-12-18); it is documentation for clients, not a live probe.
"""
from .anime3rb import Anime3rbProvider
from .animeify import AnimeifyProvider
from .hianime import HiAnimeProvider
from .anime_slayer import AnimeSlayerProvider

_CLASSES = {
    "anime3rb": Anime3rbProvider,
    "animeify": AnimeifyProvider,
    "hianime": HiAnimeProvider,
    "anime_slayer": AnimeSlayerProvider,
}

_META = [
    {"id": "anime3rb", "name": "Anime3rb", "language": "ar-sub",
     "status": "blocked", "note": "Cloudflare challenge from datacenter IPs (Vercel + Wispbyte)"},
    {"id": "animeify", "name": "Animeify", "language": "ar-sub",
     "status": "working", "note": "verified live on Vercel 2026-12-18: search/episodes/streams/latest"},
    {"id": "hianime", "name": "HiAnime", "language": "en-sub",
     "status": "working", "note": "verified live on Vercel 2026-12-18: search/episodes/streams/latest (English sub)"},
    {"id": "anime_slayer", "name": "Anime Slayer", "language": "ar-sub",
     "status": "unknown", "note": "testing on live deployment"},
]

_PROVIDERS = {}


def get_provider(provider_id: str):
    provider_id = (provider_id or "anime3rb").strip().lower()
    if provider_id not in _CLASSES:
        return None
    if provider_id not in _PROVIDERS:
        _PROVIDERS[provider_id] = _CLASSES[provider_id]()
    return _PROVIDERS[provider_id]


def available_providers():
    return [dict(m) for m in _META]
