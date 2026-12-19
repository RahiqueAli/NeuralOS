"""Opt-in keyword listener. Only status events leave this process."""

import ctypes as c
import json
import sys

from speech import BASE, RATE, Speech

sys.path.insert(0, str(BASE / "runtime"))


def events(chunks):
    engine = Speech()
    fn = engine.api.vosk_recognizer_new_grm
    fn.argtypes = [c.c_void_p, c.c_float, c.c_char_p]
    fn.restype = c.c_void_p
    rec = fn(engine.model, RATE, b'["hey neural", "hey neuro", "[unk]"]')
    if not rec:
        raise ValueError("Wake detector failed to start.")
    try:
        yield "ready"
        for pcm in chunks:
            status = engine.api.vosk_recognizer_accept_waveform(rec, pcm, len(pcm))
            if status < 0:
                raise ValueError("Could not read audio.")
            if status:
                text = json.loads(engine.api.vosk_recognizer_result(rec))["text"]
                if text in ("hey neural", "hey neuro"):
                    yield "wake"
    finally:
        engine.api.vosk_recognizer_free(rec)


if __name__ == "__main__":
    import os
    import threading

    import sounddevice as sd

    # Stop even if the parent window crashes while the room is silent.
    def watch_parent():
        sys.stdin.buffer.read()
        os._exit(0)

    threading.Thread(target=watch_parent, daemon=True).start()
    with sd.RawInputStream(
        samplerate=RATE, channels=1, dtype="int16", blocksize=1600
    ) as stream:
        for event in events(iter(lambda: bytes(stream.read(1600)[0]), b"")):
            print(event, flush=True)
