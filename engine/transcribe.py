"""Local speech-to-text with word timings (faster-whisper). Audio never leaves the machine."""
import wave
import numpy as np
from .config import WHISPER_MODEL

_model = None


def _get_model():
    global _model
    if _model is None:
        from faster_whisper import WhisperModel
        _model = WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8")
    return _model


def transcribe(wav_path, duration, on_progress=None):
    wf = wave.open(str(wav_path))
    audio = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    segs, info = _get_model().transcribe(audio, word_timestamps=True, vad_filter=True)
    words = []
    for s in segs:
        for w in s.words or []:
            words.append({"w": w.word.strip(), "s": round(w.start, 3), "e": round(w.end, 3), "p": round(w.probability, 3)})
        if on_progress and duration:
            on_progress(min(s.end / duration, 1.0))
    return {"language": info.language, "words": words}
