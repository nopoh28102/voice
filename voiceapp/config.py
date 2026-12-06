from dataclasses import dataclass
from pathlib import Path
import os

DATA = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "VoiceBridge"
MODEL_DIR = DATA / "models"
PROFILE_DIR = DATA / "profiles"

@dataclass(frozen=True)
class Settings:
    mic: int
    meeting_input: int
    meeting_output: int
    headphones: int
    whisper: str = "small"
    device: str = "cpu"
    translation: str = "marian"
    tts: str = "piper"
    reference: str = ""
    local_only: bool = False
    mode: str = "both"
    max_age: float = 20.0
    silence_ms: int = 450
    max_phrase_ms: int = 9000

    def validate(self):
        if self.mode not in {"both", "out", "in"}:
            raise ValueError("Unknown direction")
        if self.mode == "both" and self.mic == self.meeting_input:
            raise ValueError("Microphone and meeting capture must be separate.")
        if self.mode == "both" and self.meeting_output == self.headphones:
            raise ValueError("Meeting output and headphones must be separate.")
        if self.tts == "clone" and self.mode != "in":
            if not self.reference or not Path(self.reference).is_file():
                raise ValueError("Select your own reference WAV first.")
        if self.device not in {"cpu", "cuda"}:
            raise ValueError("Unknown compute device")
        return self
