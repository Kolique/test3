import os


def generate_hook(transcript: str, title: str = '') -> str:
    """
    Generate a short attention-grabbing hook text for the clip.

    Uses Claude Haiku if ANTHROPIC_API_KEY is set, otherwise falls back to
    keyword-based templates.
    """
    api_key = os.environ.get('ANTHROPIC_API_KEY', '').strip()
    if api_key:
        hook = _claude_hook(transcript, title, api_key)
        if hook:
            return hook
    return _template_hook(transcript, title)


def _claude_hook(transcript: str, title: str, api_key: str) -> str:
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=api_key)
        msg = client.messages.create(
            model='claude-haiku-4-5-20251001',
            max_tokens=80,
            messages=[{
                'role': 'user',
                'content': (
                    'Generate a short, punchy hook text (5-8 words, ALL CAPS) for a TikTok/Shorts clip.\n'
                    'Rules: grabbing attention immediately, use 1 emoji max, no hashtags.\n'
                    f'Clip title: {title}\n'
                    f'Transcript (first 400 chars): {transcript[:400]}\n\n'
                    'Respond with ONLY the hook text, nothing else.'
                ),
            }],
        )
        hook = msg.content[0].text.strip()
        # Hard cap so it fits on screen
        return hook[:65] if len(hook) > 65 else hook
    except Exception:
        return ''


_TEMPLATES = [
    (['clutch', 'ace', '1v5', '1v4', 'outplay', 'insane play'], 'CE MOMENT EST DINGUE 🔥'),
    (['win', 'won', 'victory', 'champion'], 'IL A TOUT DÉCHIRÉ 🏆'),
    (['fail', 'miss', 'lost', 'dead', 'die', 'died'], 'ÇA TOURNE MAL 💀'),
    (['rage', 'angry', 'mad', 'tilted', 'scream', 'toxic'], 'IL PÈTE UN CÂBLE 😤'),
    (['funny', 'laugh', 'lol', 'hilarious', 'wtf', 'omg'], 'ATTENDS LA FIN... 😂'),
    (['record', 'world record', 'speedrun', 'pb'], 'RECORD BATTU 🤯'),
    (['banned', 'ban', 'perma', 'timeout'], 'IL VIENT DE SE FAIRE BANNIR 💀'),
    (['raid', 'donation', 'sub', 'gifted'], 'LE CHAT EXPLOSE 🎉'),
    (['never seen', 'impossible', 'unbelievable', 'crazy'], 'T\'AS VU ÇA ? 👀'),
]


def _template_hook(transcript: str, title: str) -> str:
    text = (title + ' ' + transcript).lower()
    for keywords, hook in _TEMPLATES:
        if any(kw in text for kw in keywords):
            return hook
    return "TU VAS PAS CROIRE ÇA 👀"
