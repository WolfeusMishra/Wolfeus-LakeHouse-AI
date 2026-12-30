"""Generate a WAV and matching word cues using Kokoro's English pipeline."""
import base64
from functools import lru_cache
from io import BytesIO
import wave

RATE = 24000
VOICES = {"bf_emma", "af_heart", "af_bella"}


@lru_cache(maxsize=2)
def pipeline(language):
    from kokoro import KPipeline

    return KPipeline(lang_code=language, repo_id="hexgrad/Kokoro-82M", device="cpu")


def synthesize(text, voice):
    if not isinstance(text, str) or not text.strip() or len(text) > 2000:
        raise ValueError("Speech must contain 1–2,000 characters.")
    if not isinstance(voice, str) or voice not in VOICES:
        raise ValueError("Unknown voice.")
    output = BytesIO()
    cues = []
    offset = 0
    with wave.open(output, "wb") as wav:
        wav.setparams((1, 2, RATE, 0, "NONE", ""))
        for result in pipeline(voice[0])(text, voice=voice):
            samples = result.audio.detach().cpu().numpy().reshape(-1)
            wav.writeframes((samples.clip(-1, 1) * 32767).astype("<i2").tobytes())
            word = ""
            start = None
            end = None
            for token in result.tokens or ():
                if token.start_ts is not None:
                    if start is None:
                        start = token.start_ts
                    end = token.end_ts
                word += token.text
                if token.whitespace and word.strip():
                    if start is not None:
                        cues.append([offset + start, offset + end, word.strip()])
                    word, start, end = "", None, None
            if word.strip() and start is not None:
                cues.append([offset + start, offset + end, word.strip()])
            offset += len(samples) / RATE
    if not offset or not cues:
        raise RuntimeError("No timed speech returned.")
    return {"audio": base64.b64encode(output.getvalue()).decode("ascii"), "cues": cues}
