"""
Generates ASS subtitle files with a TikTok/CapCut karaoke-style effect.

The effect: words appear in groups of 4. As each word is spoken it turns
yellow (karaoke fill), then goes back to white.  Text has a thick black
outline so it reads on any background.
"""


def _secs_to_ass(seconds: float) -> str:
    """Convert float seconds to ASS timestamp H:MM:SS.cc"""
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    cs = int(round((seconds % 1) * 100))
    if cs >= 100:
        cs = 99
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _escape_ass(text: str) -> str:
    """Escape characters that are special inside ASS dialogue text."""
    return (
        text
        .replace('\\', '\\\\')
        .replace('{', '\\{')
        .replace('}', '\\}')
        .replace('\n', '\\N')
    )


def _group_words(words: list, max_per_line: int = 4) -> list:
    """Chunk a flat word list into subtitle lines."""
    lines = []
    i = 0
    while i < len(words):
        group = words[i: i + max_per_line]
        lines.append({
            'words': group,
            'start': group[0]['start'],
            'end': group[-1]['end'],
        })
        i += max_per_line
    return lines


def generate_ass(words: list, video_width: int = 1080, video_height: int = 1920) -> str:
    """
    Build an ASS subtitle string with karaoke-style word highlighting.

    Primary colour  = white  (inactive words)
    Secondary colour = yellow (active/current word highlight via \\kf tag)
    """
    font_size = max(60, int(video_height * 0.055))   # ~105 px at 1920
    margin_v = int(video_height * 0.30)               # 30% from bottom

    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {video_width}
PlayResY: {video_height}
WrapStyle: 1
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Karaoke,Arial Black,{font_size},&H00FFFFFF,&H0000FFFF,&H00000000,&H00000000,-1,0,0,0,100,100,2,0,1,6,3,2,20,20,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    if not words:
        return header

    lines = _group_words(words, max_per_line=4)
    dialogues = []

    for line in lines:
        start = _secs_to_ass(line['start'])
        end = _secs_to_ass(line['end'])

        parts = []
        for word in line['words']:
            duration_cs = max(1, int(round((word['end'] - word['start']) * 100)))
            # \kf = karaoke fill (left-to-right colour sweep while word is spoken)
            parts.append(f"{{\\kf{duration_cs}}}{_escape_ass(word['word'])}")

        text = ' '.join(parts)
        dialogues.append(f"Dialogue: 0,{start},{end},Karaoke,,0,0,0,,{text}")

    return header + '\n'.join(dialogues) + '\n'
