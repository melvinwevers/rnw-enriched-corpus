#!/usr/bin/env python3
"""
MusicBrainz API client for read-only metadata enrichment.

No OAuth required - just needs a polite User-Agent header.
Rate limit: 1 request/second (can be increased to 50 req/sec with good behavior).
"""

import asyncio
import json
import logging
from typing import Optional
from urllib.parse import quote

import httpx

logger = logging.getLogger(__name__)


class MusicBrainzClient:
    """
    Simple MusicBrainz API client for read-only queries.

    No authentication required - just provide a User-Agent.
    """

    BASE_URL = "https://musicbrainz.org/ws/2"

    def __init__(
        self,
        user_agent: str = "RNW-MusicEnricher/1.0 (melvin.wevers@uva.nl)",
        rate_limit: float = 1.0  # requests per second
    ):
        """
        Initialize MusicBrainz client.

        Args:
            user_agent: Polite user agent string (REQUIRED by MusicBrainz)
                       Format: "AppName/Version (contact-email)"
            rate_limit: Requests per second (default: 1.0, max: 50.0)
        """
        self.user_agent = user_agent
        self.rate_limit = rate_limit
        self._last_request_time = 0.0

        self.headers = {
            'User-Agent': self.user_agent,
            'Accept': 'application/json'
        }

        logger.info(f"MusicBrainz client initialized: rate={rate_limit} req/sec")

    async def _rate_limit_wait(self):
        """Enforce rate limit."""
        now = asyncio.get_event_loop().time()
        elapsed = now - self._last_request_time
        min_interval = 1.0 / self.rate_limit

        if elapsed < min_interval:
            wait_time = min_interval - elapsed
            await asyncio.sleep(wait_time)

        self._last_request_time = asyncio.get_event_loop().time()

    async def search_recording(
        self,
        title: str,
        artist: Optional[str] = None,
        limit: int = 5
    ) -> list[dict]:
        """
        Search for recordings by title and/or artist.

        Best for: Pop, rock, jazz music.

        Args:
            title: Recording title
            artist: Artist name (optional but recommended)
            limit: Max results (default: 5)

        Returns:
            List of recording dicts with: id, title, artist_name, length, score
        """
        await self._rate_limit_wait()

        # Build query
        query_parts = [f'recording:"{title}"']
        if artist:
            query_parts.append(f'artist:"{artist}"')
        query = ' AND '.join(query_parts)

        params = {
            'query': query,
            'limit': limit,
            'fmt': 'json'
        }

        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                response = await client.get(
                    f"{self.BASE_URL}/recording",
                    params=params,
                    headers=self.headers
                )
                response.raise_for_status()
                data = response.json()

                recordings = []
                for rec in data.get('recordings', []):
                    recordings.append({
                        'mb_recording_id': rec.get('id'),
                        'title': rec.get('title'),
                        'artist_name': self._extract_artist_name(rec),
                        'length': rec.get('length'),  # milliseconds
                        'score': rec.get('score', 0),  # MusicBrainz search score (0-100)
                        'first_release_date': rec.get('first-release-date'),
                    })

                return recordings

        except Exception as e:
            logger.warning(f"MusicBrainz recording search failed: {e}")
            return []

    async def search_work(
        self,
        work_title: str,
        composer: Optional[str] = None,
        limit: int = 5
    ) -> list[dict]:
        """
        Search for works (compositions) by title and/or composer.

        Best for: Classical music (has composer-work structure).

        Args:
            work_title: Work title (e.g., "Symphony No. 5")
            composer: Composer name (e.g., "Tchaikovsky")
            limit: Max results

        Returns:
            List of work dicts with: id, title, composer_name, type, score
        """
        await self._rate_limit_wait()

        # Build query - simple text search works better than structured fields
        if composer:
            query = f'{work_title} {composer}'
        else:
            query = work_title

        params = {
            'query': query,
            'limit': limit,
            'fmt': 'json'
        }

        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                response = await client.get(
                    f"{self.BASE_URL}/work",
                    params=params,
                    headers=self.headers
                )
                response.raise_for_status()
                data = response.json()

                works = []
                for work in data.get('works', []):
                    works.append({
                        'mb_work_id': work.get('id'),
                        'title': work.get('title'),
                        'composer_name': self._extract_composer_name(work),
                        'work_type': work.get('type'),
                        'score': work.get('score', 0),
                    })

                return works

        except Exception as e:
            logger.warning(f"MusicBrainz work search failed: {e}")
            return []

    async def search_artist(
        self,
        artist_name: str,
        limit: int = 5
    ) -> list[dict]:
        """
        Search for artists by name.

        Args:
            artist_name: Artist name
            limit: Max results

        Returns:
            List of artist dicts with: id, name, type, country, score
        """
        await self._rate_limit_wait()

        # Simple text search works better
        params = {
            'query': artist_name,
            'limit': limit,
            'fmt': 'json'
        }

        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                response = await client.get(
                    f"{self.BASE_URL}/artist",
                    params=params,
                    headers=self.headers
                )
                response.raise_for_status()
                data = response.json()

                artists = []
                for artist in data.get('artists', []):
                    artists.append({
                        'mb_artist_id': artist.get('id'),
                        'name': artist.get('name'),
                        'sort_name': artist.get('sort-name'),
                        'type': artist.get('type'),  # Person, Group, Orchestra, etc.
                        'country': artist.get('country'),
                        'score': artist.get('score', 0),
                    })

                return artists

        except Exception as e:
            logger.warning(f"MusicBrainz artist search failed: {e}")
            return []

    def _extract_artist_name(self, recording: dict) -> Optional[str]:
        """Extract primary artist name from recording."""
        artist_credit = recording.get('artist-credit', [])
        if artist_credit and len(artist_credit) > 0:
            return artist_credit[0].get('name')
        return None

    def _extract_composer_name(self, work: dict) -> Optional[str]:
        """Extract composer name from work relations."""
        relations = work.get('relations', [])
        for rel in relations:
            if rel.get('type') == 'composer':
                artist = rel.get('artist', {})
                return artist.get('name')
        return None


# ---------------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------------

def is_classical(entry: dict) -> bool:
    """
    Detect if an entry is likely classical music.

    Args:
        entry: Music reference dict with title, composers, artists

    Returns:
        True if likely classical, False otherwise
    """
    title = (entry.get('title') or '').lower()
    artists = ' '.join(entry.get('artists', [])).lower()
    composers = entry.get('composers', [])

    # Has composer field (strong signal)
    if composers and len(composers) > 0:
        composer_str = ' '.join(str(c).lower() for c in composers if c)
        # Check if composer looks like a person name (not just "Unknown" etc.)
        if len(composer_str) > 3 and composer_str not in ['none', 'unknown', 'various']:
            return True

    # Classical genre keywords in title
    classical_keywords = [
        'symphony', 'symphonie', 'concerto', 'konsert', 'sonata', 'sonate',
        'quartet', 'kwartet', 'quintet', 'kwintet', 'sextet', 'septet', 'octet',
        'overture', 'ouverture', 'prelude', 'prélude', 'fugue', 'fuga',
        'suite', 'serenade', 'nocturne', 'rhapsody', 'rapsodie',
        'etude', 'étude', 'variations', 'variaties', 'mazurka', 'waltz', 'wals',
        'bagatelle', 'impromptu', 'intermezzo', 'scherzo', 'rondo',
        'fantasia', 'fantasie', 'toccata', 'adagio', 'allegro', 'andante'
    ]
    if any(kw in title for kw in classical_keywords):
        return True

    # Orchestral/classical performer keywords
    orchestral_keywords = [
        'orkest', 'orchestra', 'philharmonic', 'philharmonie',
        'symphony orchestra', 'symfonie orkest', 'kamerorkest', 'chamber orchestra',
        'concertgebouw', 'ensemble', 'quartet', 'kwartet', 'quintet', 'kwintet',
        'choir', 'koor', 'chorus', 'chor'
    ]
    if any(kw in artists for kw in orchestral_keywords):
        return True

    return False


async def test_client():
    """Test the MusicBrainz client with sample queries."""
    client = MusicBrainzClient(
        user_agent="RNW-MusicEnricher-Test/1.0 (test@example.com)",
        rate_limit=1.0
    )

    print("=== Testing MusicBrainz Client ===\n")

    # Test 1: Pop music recording search
    print("1. Searching for recording: 'Blue Suede Shoes' by 'Elvis Presley'")
    recordings = await client.search_recording(
        title="Blue Suede Shoes",
        artist="Elvis Presley"
    )
    print(f"   Found {len(recordings)} results:")
    for i, rec in enumerate(recordings[:3], 1):
        print(f"   {i}. {rec['title']} - {rec['artist_name']} (score: {rec['score']})")
    print()

    # Test 2: Classical work search
    print("2. Searching for work: 'Symphony No. 5' by 'Tchaikovsky'")
    works = await client.search_work(
        work_title="Symphony No. 5",
        composer="Tchaikovsky"
    )
    print(f"   Found {len(works)} results:")
    for i, work in enumerate(works[:3], 1):
        print(f"   {i}. {work['title']} - {work['composer_name']} (score: {work['score']})")
    print()

    # Test 3: Artist search
    print("3. Searching for artist: 'The Beatles'")
    artists = await client.search_artist("The Beatles")
    print(f"   Found {len(artists)} results:")
    for i, artist in enumerate(artists[:3], 1):
        print(f"   {i}. {artist['name']} ({artist['type']}, {artist['country']}) (score: {artist['score']})")
    print()

    # Test 4: Classical detection
    print("4. Testing classical music detection:")
    test_entries = [
        {
            'title': 'Blue Suede Shoes',
            'composers': None,
            'artists': ['Elvis Presley']
        },
        {
            'title': 'Symphony No. 5',
            'composers': ['Tchaikovsky'],
            'artists': ['Concertgebouw Orchestra']
        },
        {
            'title': 'Concerto for Piano',
            'composers': ['Mozart'],
            'artists': ['Vienna Philharmonic']
        }
    ]

    for entry in test_entries:
        is_class = is_classical(entry)
        print(f"   {entry['title']}: {'CLASSICAL' if is_class else 'POP/ROCK'}")


if __name__ == "__main__":
    # Run test
    asyncio.run(test_client())
