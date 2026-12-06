"""Download and exercise real CPU engines without a microphone (opt-in CI)."""
import sys
import numpy as np
from voiceapp.audio import resample
from voiceapp.config import Settings
from voiceapp.engines import Engines

def main():
    # Windows runners may default redirected stdout to a legacy code page.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    engine = Engines(Settings(0,1,2,3,whisper="tiny"),lambda kind,text: print(kind,text,flush=True))
    engine.prepare()
    for source, target, phrase in [
        ("en", "ar", "Hello, we will finish the project next week."),
        ("ar", "en", "مرحباً، سوف ننتهي من المشروع الأسبوع القادم."),
    ]:
        translated = engine.translate(phrase, source, target)
        assert translated and translated != phrase, (source,translated)
        print(source,target,translated)
        chunks = list(engine.speak(translated,target))
        assert chunks and sum(len(a) for a,_ in chunks) > 0
        assert all(np.isfinite(a).all() for a,_ in chunks)
    audio,rate = next(engine.speak("Hello, this is a test of the voice interpreter.","en"))
    recognized = engine.transcribe(resample(audio,rate,16000), "en")
    assert recognized, "Speech recognition returned empty output"
    print("Real CPU model smoke test passed:",recognized)

if __name__=="__main__":
    main()
