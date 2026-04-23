from faster_whisper import WhisperModel

_model = None


def _get_model() -> WhisperModel:
    global _model
    if _model is None:
        # "base" gives a good speed/accuracy balance without GPU
        _model = WhisperModel("base", device="cpu", compute_type="int8")
    return _model


def transcribe_video(video_path: str) -> list[dict]:
    """
    Transcribe a video file and return word-level timestamps.

    Returns a list of dicts: [{word, start, end, probability}, ...]
    Returns an empty list if no speech is detected.
    """
    model = _get_model()

    segments, _ = model.transcribe(
        video_path,
        word_timestamps=True,
        beam_size=5,
        language=None,   # auto-detect
        vad_filter=True, # skip silent parts for speed
    )

    words = []
    for segment in segments:
        if not segment.words:
            continue
        for w in segment.words:
            word_text = w.word.strip()
            if not word_text:
                continue
            start = round(w.start, 3)
            end = round(w.end, 3)
            if end <= start:
                end = start + 0.4
            words.append({
                'word': word_text,
                'start': start,
                'end': end,
                'probability': round(w.probability, 3),
            })

    return words
