"""
Video processing pipeline: crop to 9:16, burn ASS subtitles, add hook text.

Uses FFmpeg exclusively (no moviepy) for speed and reliability.
The background is a blurred/scaled version of the original so no content is lost.
"""

import json
import os
import subprocess
import tempfile

from subtitle_generator import generate_ass

TARGET_W = 1080
TARGET_H = 1920


def get_video_info(path: str) -> dict:
    cmd = [
        'ffprobe', '-v', 'quiet',
        '-print_format', 'json',
        '-show_streams', '-show_format',
        path,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    data = json.loads(result.stdout)

    video = next(s for s in data['streams'] if s['codec_type'] == 'video')
    w = int(video['width'])
    h = int(video['height'])

    duration = float(video.get('duration') or data.get('format', {}).get('duration', 0))
    return {'width': w, 'height': h, 'duration': duration}


def _find_font() -> str | None:
    candidates = [
        '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf',
        '/usr/share/fonts/liberation/LiberationSans-Bold.ttf',
        '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
        '/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf',
        '/usr/share/fonts/truetype/ubuntu/Ubuntu-B.ttf',
        '/usr/share/fonts/truetype/freefont/FreeSansBold.ttf',
        '/System/Library/Fonts/Helvetica.ttc',
        'C:/Windows/Fonts/arialbd.ttf',
    ]
    for p in candidates:
        if os.path.exists(p):
            return p
    return None


def _escape_drawtext(text: str) -> str:
    """Escape text for FFmpeg drawtext filter."""
    return (
        text
        .replace('\\', '\\\\')
        .replace("'", "\\'")
        .replace(':', '\\:')
        .replace(',', '\\,')
        .replace('[', '\\[')
        .replace(']', '\\]')
    )


def _escape_ass_path(path: str) -> str:
    """Escape a file path for the FFmpeg ass filter."""
    return path.replace('\\', '/').replace(':', '\\:')


def _compute_fg_size(orig_w: int, orig_h: int) -> tuple[int, int]:
    """Scale original video to fit within TARGET_W x TARGET_H, preserving aspect ratio."""
    scale = min(TARGET_W / orig_w, TARGET_H / orig_h)
    fw = int(orig_w * scale)
    fh = int(orig_h * scale)
    # Must be even for libx264
    fw = fw if fw % 2 == 0 else fw - 1
    fh = fh if fh % 2 == 0 else fh - 1
    return fw, fh


def process_clip(
    input_path: str,
    output_path: str,
    words: list,
    hook_text: str,
    target_width: int = TARGET_W,
    target_height: int = TARGET_H,
) -> str:
    info = get_video_info(input_path)
    fw, fh = _compute_fg_size(info['width'], info['height'])
    ox = (target_width - fw) // 2
    oy = (target_height - fh) // 2

    # Write ASS subtitle file to a temp path with no spaces/special chars
    ass_fd, ass_path = tempfile.mkstemp(suffix='.ass', prefix='kca_')
    try:
        with os.fdopen(ass_fd, 'w', encoding='utf-8') as f:
            f.write(generate_ass(words, target_width, target_height))

        vf = _build_vf(
            ass_path, hook_text,
            target_width, target_height,
            fw, fh, ox, oy,
        )

        # overlay + split = multiple input pads → must use -filter_complex, not -vf
        # -map '[vout]' selects our processed video; '0:a?' passes audio (optional)
        cmd = [
            'ffmpeg', '-y',
            '-i', input_path,
            '-filter_complex', vf,
            '-map', '[vout]',
            '-map', '0:a?',
            '-c:v', 'libx264', '-preset', 'fast', '-crf', '23',
            '-c:a', 'aac', '-b:a', '128k',
            '-movflags', '+faststart',
            output_path,
        ]

        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError(f"FFmpeg failed:\n{result.stderr[-2000:]}")

    finally:
        try:
            os.remove(ass_path)
        except OSError:
            pass

    return output_path


def _build_vf(
    ass_path: str,
    hook_text: str,
    tw: int, th: int,
    fw: int, fh: int,
    ox: int, oy: int,
) -> str:
    escaped_ass = _escape_ass_path(ass_path)
    hook_font_size = max(40, int(th * 0.038))
    hook_y = int(th * 0.045)

    # Background: scale + crop to full target size then blur
    bg_filter = (
        f"scale={tw}:{th}:force_original_aspect_ratio=increase,"
        f"crop={tw}:{th},"
        f"boxblur=30:5"
    )

    # Foreground: scale to fit keeping aspect ratio
    fg_filter = f"scale={fw}:{fh}"

    # Base composite — [vout] is the final labeled output consumed by -map
    ass_filter = f"ass='{escaped_ass}'"

    if hook_text and hook_text.strip():
        font_path = _find_font()
        font_arg = f"fontfile='{font_path}':" if font_path else ''
        escaped_hook = _escape_drawtext(hook_text.strip().upper())
        last_filter = (
            f"drawtext={font_arg}"
            f"text='{escaped_hook}':"
            f"fontsize={hook_font_size}:"
            f"fontcolor=yellow:"
            f"borderw=5:bordercolor=black@1.0:"
            f"x=(w-text_w)/2:y={hook_y}:"
            f"box=1:boxcolor=black@0.45:boxborderw=14"
        )
        vf = (
            f"[0:v]split=2[bg_in][fg_in];"
            f"[bg_in]{bg_filter}[bg];"
            f"[fg_in]{fg_filter}[fg];"
            f"[bg][fg]overlay={ox}:{oy}[base];"
            f"[base]{ass_filter}[subbed];"
            f"[subbed]{last_filter}[vout]"
        )
    else:
        vf = (
            f"[0:v]split=2[bg_in][fg_in];"
            f"[bg_in]{bg_filter}[bg];"
            f"[fg_in]{fg_filter}[fg];"
            f"[bg][fg]overlay={ox}:{oy}[base];"
            f"[base]{ass_filter}[vout]"
        )

    return vf
