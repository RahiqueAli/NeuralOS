"""Local, push-to-talk transcription. Audio is never written to disk."""

import ctypes as c
import json
import os
import tempfile
from collections import deque
from pathlib import Path

BASE = Path(__file__).resolve().parent
RATE = 16000


def microphones():
    import sounddevice as sd

    # Use the Windows default host API to avoid showing each input three times.
    host = sd.query_hostapis(sd.default.hostapi)
    return {sd.query_devices(index)["name"]: index for index in host["devices"]
            if sd.query_devices(index)["max_input_channels"] and
            not sd.query_devices(index)["name"].startswith("Microsoft Sound Mapper")}


class Speech:
    def __init__(self, language="en"):
        self.api = c.CDLL(str(BASE / "runtime/vosk/libvosk.dll"))
        p, s, i, f = c.c_void_p, c.c_char_p, c.c_int, c.c_float
        for name, ret, args in [
            ("vosk_set_log_level", None, [i]),
            ("vosk_model_new", p, [s]),
            ("vosk_recognizer_new", p, [p, f]),
            ("vosk_recognizer_free", None, [p]),
            ("vosk_recognizer_accept_waveform", i, [p, s, i]),
            ("vosk_recognizer_final_result", s, [p]),
            ("vosk_recognizer_result", s, [p]),
        ]:
            fn = getattr(self.api, name)
            fn.argtypes, fn.restype = args, ret
        self.api.vosk_set_log_level(-1)
        model = "vosk-model-small-hi-0.22" if language == "hi" else "vosk-model-small-en-us-0.15"
        self.model = self.api.vosk_model_new(
            str(BASE / "models" / model).encode()
        )
        if not self.model:
            raise ValueError(f"Could not load the local {language} speech model.")

    def transcribe(self, chunks):
        rec = self.api.vosk_recognizer_new(self.model, RATE)
        if not rec:
            raise ValueError("Speech recognizer could not start.")
        try:
            segments = []
            for block in chunks:
                status = self.api.vosk_recognizer_accept_waveform(
                    rec, block, len(block)
                )
                if status < 0:
                    raise ValueError("Could not decode audio.")
                if status:
                    text = json.loads(self.api.vosk_recognizer_result(rec))["text"]
                    if text:
                        segments.append(text.strip())
            segments.append(json.loads(self.api.vosk_recognizer_final_result(rec))["text"])
            return " ".join(segments).strip()
        finally:
            self.api.vosk_recognizer_free(rec)

    def listen(self, microphone=""):
        import sounddevice as sd
        import numpy as np
        import audioop

        device = microphones().get(microphone)
        if microphone and device is None:
            raise ValueError("Selected microphone unavailable. Choose another in Settings.")
        info = sd.query_devices(device, "input")
        name = info["name"]
        rate = int(info["default_samplerate"])
        channels = min(2, info["max_input_channels"])
        frames = rate // 10
        parent = os.getppid()
        stop = Path(tempfile.gettempdir()) / f"neuralos-{parent}.stop"
        meter = stop.with_suffix(".level")
        stopped = False

        def capture(stream):
            nonlocal stopped
            speaking = False
            quiet = 0
            levels = deque(maxlen=30)
            envelope = 1000.0
            converter = None
            active = 0
            while True:
                if stop.exists() or os.getppid() != parent:
                    stopped = True
                    return
                data, _ = stream.read(frames)
                raw = np.frombuffer(data, dtype=np.int16).reshape(-1, channels)
                # Array microphones can have a quiet channel or opposite polarities.
                mono = raw[:, raw.std(axis=0).argmax()].tobytes()
                pcm, converter = audioop.ratecv(mono, 2, 1, rate, RATE, converter)
                samples = np.frombuffer(pcm, dtype=np.int16).astype(np.float32)
                level = float(samples.std())
                try:
                    meter.write_text(str(min(100, round(level / 4))), encoding="ascii")
                except OSError:
                    pass
                # Track background sound slowly and allow short pauses between words.
                levels.append(level)
                floor = sorted(levels)[len(levels) // 10] if len(levels) >= 10 else 15
                if level > max(8, floor * 1.8):
                    active += 1
                    speaking = speaking or active >= 2
                    quiet = 0
                else:
                    active = 0
                    if speaking:
                        quiet += 1
                # Normalize quiet speech online so recording length never dictates RAM use.
                envelope = max(750, envelope * .94, float(np.abs(samples).max()))
                gain = max(1, 12000 / envelope)
                yield (samples * gain).astype(np.int16).tobytes()
                if quiet >= 20:
                    return

        try:
            with sd.RawInputStream(
                device=device, samplerate=rate, channels=channels, dtype="int16", blocksize=frames
            ) as stream:
                result = self.transcribe(capture(stream))
        except sd.PortAudioError as exc:
            raise ValueError(
                "Check your default microphone and Windows microphone permissions."
            ) from exc
        finally:
            try:
                meter.unlink(missing_ok=True)
            except OSError:
                pass
        if not result and not stopped:
            raise ValueError(f"Audio reached {name}, but speech was unclear. Check your microphone and language in Settings.")
        return result
