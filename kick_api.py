import requests

_HEADERS = {
    'User-Agent': (
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
        'AppleWebKit/537.36 (KHTML, like Gecko) '
        'Chrome/124.0.0.0 Safari/537.36'
    ),
    'Accept': 'application/json, text/plain, */*',
    'Accept-Language': 'en-US,en;q=0.9',
    'Referer': 'https://kick.com',
    'Origin': 'https://kick.com',
}


def get_clips(channel_name: str, sort: str = 'view', time_filter: str = 'month', page: int = 1) -> list:
    """Fetch clips for a Kick channel via the unofficial API."""
    url = f'https://kick.com/api/v2/channels/{channel_name}/clips'
    params = {
        'sort': sort,
        'time': time_filter,
        'cursor': '',
        'page': page,
    }

    session = requests.Session()
    session.headers.update(_HEADERS)

    resp = session.get(url, params=params, timeout=20)

    if resp.status_code == 404:
        raise ValueError(f"Chaîne '{channel_name}' introuvable sur Kick.")
    if resp.status_code == 429:
        raise RuntimeError("Trop de requêtes vers Kick. Réessayez dans quelques secondes.")
    resp.raise_for_status()

    data = resp.json()
    raw_clips = data.get('clips', [])

    result = []
    for clip in raw_clips:
        channel_info = clip.get('channel') or {}
        result.append({
            'id': str(clip.get('id', '')),
            'title': clip.get('title', 'Sans titre'),
            'thumbnail_url': clip.get('thumbnail_url', ''),
            'clip_url': clip.get('clip_url', ''),
            'views': clip.get('views', 0),
            'duration': clip.get('duration', 0),
            'created_at': clip.get('created_at', ''),
            'channel': channel_info.get('slug', channel_name),
        })

    return result
