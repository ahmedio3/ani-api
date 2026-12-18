# SPDX-License-Identifier: GPL-3.0-only
# Adapted from ani-cli-arabic (src/providers/hianime.py), which is licensed
# under the GNU General Public License v3.0. This file is likewise GPL-3.0;
# see the LICENSE file at the root of this repository for the full text.
# Changes from upstream: imports retargeted to this project's `app` package
# (`..check_transport` -> `..transport`, whose enabled()/BrowserSession()
# provide the same interface), session built through app.transport.requests
# (curl_cffi TLS impersonation with a plain-requests fallback, so no
# HTTPAdapter mounting), stdlib-logger call shape, and small robustness
# fixes (single fetch in get_latest_episodes, guarded .json() parsing,
# numeric episode-number comparison, int display_num).
"""
HiAnime English Anime Provider for ani-cli-arabic
Replaces AniDB following the upstream ani-cli v5.1 migration.
"""

from __future__ import annotations

import re
import json
import base64
from typing import List, Optional, Dict, Any, Set
from urllib.parse import quote_plus
from .. import transport as check_transport
from ..transport import requests
from ..search import relevant
from .base import BaseAnimeProvider
from ..models import AnimeResult, Episode, QualityOption
from ..logger import logger

class HiAnimeProvider(BaseAnimeProvider):
    id = "hianime"
    name = "HiAnime"
    description = "English Anime Provider (Upstream ani-cli)"

    supported_features: Set[str] = {
        "search",
        "latest",
        "popular",
    }

    BASE_URL = "https://hianime.at"

    def __init__(self):
        if check_transport.enabled():
            self.session = check_transport.BrowserSession(timeout=10)
        else:
            # app.transport.requests is curl_cffi when available (TLS
            # impersonation) and a plain-requests shim otherwise; both
            # accept impersonate/timeout, neither needs adapter mounting.
            self.session = requests.Session(impersonate="chrome", timeout=10)
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
        })

    def _get(self, url: str) -> Optional[Any]:
        try:
            return self.session.get(url, timeout=10)
        except Exception as e:
            logger.error("[HIANIME] Request failed: %s", e)
            return None

    def _get_json_html(self, url: str) -> str:
        """Fetch a HiAnime theme-API endpoint and return its `html` payload."""
        resp = self._get(url)
        if not resp:
            return ""
        try:
            return resp.json().get('html') or ""
        except Exception as e:
            logger.error("[HIANIME] Non-JSON response from %s: %s", url, e)
            return ""

    def _parse_list(self, html: str) -> List[AnimeResult]:
        results = []
        seen = set()
        for m in re.finditer(r'<h3 class="film-name">\s*<a href="([^"]+)"\s*title="([^"]+)"', html):
            url = m.group(1).split("?")[0]
            slug = url.split("/")[-1]
            title = m.group(2).replace("&#039;", "'").replace("&quot;", '"').replace("&amp;", "&")
            if slug in seen:
                continue
            seen.add(slug)

            # Try to get thumbnail (optional, might need broader regex but keep it simple for now)
            # In HiAnime thumbnails are usually above the h3, let's just leave it empty if we can't extract easily.
            # Actually let's use a dummy or just empty for now, or match it better:

            results.append(AnimeResult(
                id=slug,
                title_en=title.strip(),
                title_ar=title.strip(),
                thumbnail="",
                score="N/A",
                type="SERIES"
            ))
        return results

    @relevant
    def search_anime(self, query: str) -> List[AnimeResult]:
        resp = self._get(f"{self.BASE_URL}/search?keyword={quote_plus(query)}")
        if not resp:
            return []
        # Exclude sidebar
        html = resp.text.split('id="main-sidebar"')[0]
        return self._parse_list(html)

    def get_anime_details(self, anime_id: str) -> AnimeResult:
        # Upstream returned a stub; resolve via search + episode count so
        # the API details endpoint returns something real.
        title = anime_id.rsplit("-", 1)[0].replace("-", " ")
        match = None
        try:
            for r in self.search_anime(title):
                if r.id == anime_id:
                    match = r
                    break
        except Exception:
            pass
        if match is None:
            match = AnimeResult(id=anime_id, title_en=title.title(), title_ar=title.title())
        try:
            eps = self.get_episodes(anime_id)
            if eps:
                match.episodes = str(len(eps))
        except Exception:
            pass
        return match

    def get_episodes(self, anime_id: str) -> List[Episode]:
        num_id = anime_id.split("-")[-1]
        html = self._get_json_html(f"{self.BASE_URL}/api/theme/episode/list/{num_id}")
        if not html:
            return []
        eps = []
        for m in re.finditer(r'data-number="([^"]+)"[\s\S]*?data-id="([0-9]+)"', html):
            try:
                display_num = int(float(m.group(1)))
            except ValueError:
                display_num = 1
            eps.append(Episode(number=m.group(1), display_num=display_num, url=m.group(2), anime_id=anime_id))
        return eps

    def get_streaming_servers(self, anime_id: str, episode_num: str, anime_type: str = "SERIES") -> Optional[Dict[str, Any]]:
        num_id = anime_id.split("-")[-1]
        html = self._get_json_html(f"{self.BASE_URL}/api/theme/episode/list/{num_id}")
        if not html:
            return None
        data_id = None
        for m in re.finditer(r'data-number="([^"]+)"[\s\S]*?data-id="([0-9]+)"', html):
            try:
                same_episode = float(m.group(1)) == float(episode_num)
            except (TypeError, ValueError):
                same_episode = m.group(1) == str(episode_num)
            if same_episode:
                data_id = m.group(2)
                break

        if not data_id: return None

        shtml = self._get_json_html(f"{self.BASE_URL}/api/theme/episode/servers?episodeId={data_id}")
        if not shtml:
            return None

        # We need ZokoAnime hash for SUB or DUB
        # For simplicity, let's grab sub
        zoko_hash = None
        for m in re.finditer(r'data-type="([^"]+)".*?data-server-name="ZokoAnime".*?data-hash="([^"]+)"', shtml, flags=re.DOTALL | re.IGNORECASE):
            # Prefer sub, but take dub if it's the only one
            if m.group(1).lower() == "sub":
                zoko_hash = m.group(2)
                break
            zoko_hash = m.group(2)

        if not zoko_hash:
            return None

        embed_url = base64.b64decode(zoko_hash).decode('utf-8')
        embed_resp = self._get(embed_url)
        if not embed_resp: return None

        blob = re.search(r'window\.__P="([^"]+)"', embed_resp.text)
        if not blob: return None

        decoded = base64.b64decode(blob.group(1))
        key = b"otaku-embed-v1"
        output = bytearray()
        for i in range(len(decoded)):
            output.append(decoded[i] ^ key[i % len(key)])

        try:
            data = json.loads(output.decode('utf-8'))
        except Exception:
            return None

        m3u8 = data.get('src')
        if not m3u8: return None

        return {
            "CurrentEpisode": {"zoko": m3u8},
            "Qualities": [
                QualityOption("Auto", "zoko", "info", m3u8, headers={"Referer": "https://zokoanime.video/"}, ext="m3u8")
            ]
        }

    def get_episode_streams(self, episode: Episode) -> List[QualityOption]:
        anime_id = getattr(episode, "anime_id", "")
        if not anime_id:
            return []
        server_dict = self.get_streaming_servers(anime_id, episode.number)
        return (server_dict or {}).get("Qualities", [])

    def get_latest_episodes(self, limit: int = 20) -> List[AnimeResult]:
        resp = self._get(f"{self.BASE_URL}/home")
        if not resp:
            return []
        return self._parse_list(resp.text)[:limit]

    def get_pinned_anime(self, limit: int = 20) -> List[AnimeResult]:
        return self.get_latest_episodes()

    def get_trending_anime(self, from_index: int = 0, limit: int = 20) -> List[AnimeResult]:
        return self.get_latest_episodes()

    def get_top_rated_anime(self, from_index: int = 0, limit: int = 20, rate_tier: str = "") -> List[AnimeResult]:
        return self.get_latest_episodes()

    def get_movies(self, from_index: int = 0, limit: int = 20) -> List[AnimeResult]:
        return self.get_latest_episodes()

    def get_genre_anime(self, genre_slug: str, from_index: int = 0, limit: int = 20) -> List[AnimeResult]:
        return self.get_latest_episodes()

    def get_studio_anime(self, studio_name: str, from_index: int = 0, limit: int = 20) -> List[AnimeResult]:
        return self.get_latest_episodes()

    def get_anime_list(self, filter_type: str = "", filter_data: str = "", anime_type: str = "SERIES", from_index: int = 0, limit: int = 30) -> List[AnimeResult]:
        return self.get_latest_episodes()
