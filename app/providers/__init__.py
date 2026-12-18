"""Provider registry. Add new providers here; the HTTP layer stays unchanged."""
from .anime3rb import Anime3rbProvider

_PROVIDERS = {}


def get_provider(provider_id: str):
    provider_id = (provider_id or "anime3rb").strip().lower()
    if provider_id not in _PROVIDERS:
        if provider_id == "anime3rb":
            _PROVIDERS[provider_id] = Anime3rbProvider()
        else:
            return None
    return _PROVIDERS[provider_id]


def available_providers():
    return [{"id": "anime3rb", "name": "Anime3rb", "language": "ar-sub"}]
