"""Adapters for existing open-source engines; no paid endpoints."""
import io
import json
import threading
import urllib.request
import wave
import numpy as np
from .config import MODEL_DIR

PIPER = {
    "ar": ("ar/ar_JO/kareem/medium", "ar_JO-kareem-medium"),
    "en": ("en/en_US/ljspeech/medium", "en_US-ljspeech-medium"),
}

class Engines:
    def __init__(self, settings, notify):
        self.settings = settings
        self.notify = notify
        self.asr = None
        self.mt = {}
        self.voices = {}
        self.clone = None
        self.asr_lock = threading.Lock()
        self.clone_lock = threading.Lock()
        self.mt_locks = {"ar": threading.Lock(), "en": threading.Lock()}
        MODEL_DIR.mkdir(parents=True, exist_ok=True)

    def prepare(self):
        from faster_whisper import WhisperModel
        s = self.settings
        self.notify("status", "Loading Whisper (first run downloads models)…")
        self.asr = WhisperModel(s.whisper, device=s.device,
                                compute_type="int8" if s.device == "cpu" else "float16",
                                download_root=str(MODEL_DIR / "whisper"),
                                local_files_only=s.local_only, cpu_threads=4)
        if s.translation == "hymt":
            try:
                with urllib.request.build_opener(urllib.request.ProxyHandler({})).open("http://127.0.0.1:8080/health", timeout=5) as response:
                    if response.status != 200:
                        raise RuntimeError("Local translation service not ready")
            except Exception as exc:
                raise RuntimeError("Start llama-server with Hy-MT2 on 127.0.0.1:8080 or choose Marian.") from exc
        directions = [("ar", "en"), ("en", "ar")] if s.mode == "both" else (
            [("ar","en")] if s.mode == "out" else [("en","ar")])
        for source, target in directions:
            self.notify("status", f"Preparing {source} → {target}")
            if s.translation == "marian":
                self.load_marian(source, target)
            if s.tts == "clone" and target == "en":
                self.load_clone()
            else:
                self.load_piper(target)

    def load_marian(self, source, target):
        from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
        import torch
        model_id = f"Helsinki-NLP/opus-mt-{source}-{target}"
        opts = {"cache_dir": str(MODEL_DIR / "marian"), "local_files_only": self.settings.local_only}
        tok = AutoTokenizer.from_pretrained(model_id, **opts)
        model = AutoModelForSeq2SeqLM.from_pretrained(model_id, **opts).eval()
        torch.set_num_threads(4)
        self.mt[source] = (tok, model)

    def load_piper(self, target):
        from huggingface_hub import hf_hub_download
        try:
            from piper_tts import PiperVoice
        except ImportError:
            from piper import PiperVoice
        folder, name = PIPER[target]
        opts = {"repo_id": "rhasspy/piper-voices", "cache_dir": str(MODEL_DIR / "piper"),
                "local_files_only": self.settings.local_only}
        path = hf_hub_download(filename=f"{folder}/{name}.onnx", **opts)
        conf = hf_hub_download(filename=f"{folder}/{name}.onnx.json", **opts)
        self.voices[target] = PiperVoice.load(path, config_path=conf)

    def load_clone(self):
        import soundfile as sf
        from voxcpm import VoxCPM
        info = sf.info(self.settings.reference)
        if not 3 <= info.duration <= 60:
            raise ValueError("Voice sample must be 3–60 seconds; 10–20 seconds preferred.")
        self.notify("status", "Loading VoxCPM2 voice cloning (large model)…")
        self.clone = VoxCPM.from_pretrained(hf_model_id="openbmb/VoxCPM2",
            load_denoiser=False, optimize=False, device=self.settings.device,
            cache_dir=str(MODEL_DIR / "voxcpm"), local_files_only=self.settings.local_only)

    def transcribe(self, audio, lang):
        with self.asr_lock:
            parts, _ = self.asr.transcribe(audio, language=lang, beam_size=2,
                vad_filter=True, condition_on_previous_text=False,
                no_speech_threshold=.6)
            return " ".join(p.text.strip() for p in parts).strip()

    def translate(self, text, source, target):
        if self.settings.translation == "hymt":
            # Optional local llama.cpp server only; no external address or API key.
            language = "English" if target == "en" else "Arabic"
            request = urllib.request.Request("http://127.0.0.1:8080/v1/chat/completions",
                data=json.dumps({"messages":[{"role":"user","content":
                    f"Translate the following segment into {language}, without additional explanation:\n{text}"}],
                    "temperature":0.1,"max_tokens":256,"stream":False}).encode(),
                headers={"Content-Type":"application/json"})
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=20) as response:
                return json.load(response)["choices"][0]["message"]["content"].strip()
        import torch
        tok, model = self.mt[source]
        with self.mt_locks[source], torch.inference_mode():
            batch = tok(text, return_tensors="pt", truncation=True, max_length=512)
            tokens = model.generate(**batch, max_new_tokens=256, num_beams=2)
            return tok.decode(tokens[0], skip_special_tokens=True).strip()

    def speak(self, text, target):
        if target == "en" and self.settings.tts == "clone":
            with self.clone_lock:
                for chunk in self.clone.generate_streaming(text=text,
                    reference_wav_path=self.settings.reference, normalize=False,
                    inference_timesteps=8):
                    yield np.asarray(chunk, dtype=np.float32), int(self.clone.tts_model.sample_rate)
            return
        # Piper's API writes a WAV into a memory buffer; no persistent meeting audio.
        mem = io.BytesIO()
        with wave.open(mem, "wb") as wav:
            self.voices[target].synthesize_wav(text, wav)
        mem.seek(0)
        with wave.open(mem, "rb") as wav:
            rate = wav.getframerate()
            if wav.getsampwidth() != 2:
                raise ValueError("Unexpected Piper sample format")
            data = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2").astype(np.float32) / 32768
        yield data, rate
