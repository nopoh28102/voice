"""Private multi-sentence reference profiles. No network or weight training."""
import json
import re
import wave
from pathlib import Path
from uuid import uuid4
import numpy as np
from .audio import resample
from .config import PROFILE_DIR

LANGUAGES = {
    "ar": ("العربية (مصرية)", [
        "أهلاً وسهلاً، أنا سعيد إننا بنتكلم النهارده.",
        "خلينا نتفق على تفاصيل المشروع والموعد المناسب للتسليم.",
        "لو عندك أي سؤال، أنا موجود وممكن أشرحلك التفاصيل.",
        "النهارده هنراجع النتائج ونتكلم عن الخطوة الجاية."]),
    "en": ("English", [
        "Hello, it is a pleasure to meet you and discuss our project today.",
        "We can review the requirements and agree on a suitable delivery date.",
        "Please let me know if you have any questions about the next steps.",
        "I think this solution will help us improve the overall experience."]),
    "fr": ("Français", ["Bonjour, je suis ravi de discuter du projet avec vous.", "Nous pouvons examiner les détails et convenir des prochaines étapes."]),
    "de": ("Deutsch", ["Guten Tag, ich freue mich, heute mit Ihnen zu sprechen.", "Wir können die Anforderungen und die nächsten Schritte gemeinsam besprechen."]),
    "es": ("Español", ["Hola, me alegra hablar contigo sobre el proyecto de hoy.", "Podemos revisar los detalles y acordar los próximos pasos."]),
    "ru": ("Русский", ["Здравствуйте, я рад обсудить с вами наш проект.", "Давайте уточним детали и согласуем следующие шаги."]),
    "ja": ("日本語", ["こんにちは。今日はお話しできてうれしいです。", "プロジェクトの詳細と次のステップを確認しましょう。"]),
    "zh": ("中文", ["您好，很高兴今天与您讨论这个项目。", "我们可以检查细节并确定下一步计划。"]),
}

def clean_audio(samples, rate):
    audio = np.asarray(samples, dtype=np.float32)
    if audio.ndim == 2:
        audio = audio.mean(axis=1)
    if audio.ndim != 1 or not np.isfinite(audio).all():
        raise ValueError("Invalid audio.")
    if np.mean(np.abs(audio) >= .98) > .015:
        raise ValueError("Recording is clipping. Lower the microphone level.")
    audio = resample(audio, int(rate), 16000)
    block = 320
    if len(audio) < 16000 * 2:
        raise ValueError("Record at least two seconds.")
    n = len(audio) // block
    rms = np.sqrt(np.mean(audio[:n*block].reshape(n,block)**2,axis=1))
    active = np.flatnonzero(rms > max(.008, float(rms.max())*.08))
    if len(active) < 30:
        raise ValueError("Not enough audible speech. Move closer to your mic.")
    audio = audio[max(0,(active[0]-4)*block): min(len(audio),(active[-1]+5)*block)]
    if not 1.5 <= len(audio)/16000 <= 30:
        raise ValueError("Speech must be between 1.5 and 30 seconds.")
    peak = float(np.max(np.abs(audio)))
    if peak > 0:
        audio = audio * min(3., .85/peak)
    return audio.astype(np.float32)

def write_pcm(path, audio):
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(16000)
        f.writeframes((np.clip(audio,-1,1)*32767).astype("<i2").tobytes())

def read_pcm(path):
    with wave.open(str(path), "rb") as f:
        return np.frombuffer(f.readframes(f.getnframes()),dtype="<i2").astype(np.float32)/32768, f.getframerate()

class ProfileStore:
    def __init__(self, root=PROFILE_DIR / "studio"):
        self.root=Path(root)
        self.root.mkdir(parents=True,exist_ok=True)
    def list(self):
        return sorted(p.name for p in self.root.iterdir() if p.is_dir() and (p/"profile.json").is_file())
    def directory(self, name):
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,45}",name):
            raise ValueError("Profile name: use 1–45 English letters, digits, underscores or hyphens.")
        return self.root/name
    def create(self,name):
        folder=self.directory(name)
        if (folder/"profile.json").exists():
            raise ValueError("Profile already exists.")
        folder.mkdir(parents=True,exist_ok=True)
        self.save(name,{"name":name,"clips":[],"reference":None})
    def load(self,name):
        return json.loads((self.directory(name)/"profile.json").read_text(encoding="utf-8"))
    def save(self,name,data):
        path=self.directory(name)/"profile.json"
        temp=path.with_suffix(".tmp")
        temp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
        temp.replace(path)
    def add(self,name,language,text,audio,rate):
        if language not in LANGUAGES or not text.strip():
            raise ValueError("Choose a language and write the words spoken.")
        cleaned=clean_audio(audio,rate)
        data=self.load(name)
        if len(data["clips"]) >= 100:
            raise ValueError("Maximum 100 recordings per profile.")
        filename=f"{uuid4().hex}.wav"
        write_pcm(self.directory(name)/filename,cleaned)
        data["clips"].append({"id":filename,"language":language,"text":text.strip(),"seconds":round(len(cleaned)/16000,2)})
        data["reference"]=None
        self.save(name,data)
        self.invalidate_references(name)
        return data["clips"][-1]
    def remove(self,name,clip_id):
        data=self.load(name)
        clip=next((c for c in data["clips"] if c["id"]==clip_id),None)
        if clip is None: raise ValueError("Unknown clip.")
        data["clips"].remove(clip)
        data["reference"]=None
        self.save(name,data)
        (self.directory(name)/clip["id"]).unlink(missing_ok=True)
        self.invalidate_references(name)
    def invalidate_references(self,name):
        for path in self.directory(name).glob("reference-*.wav"):
            path.unlink(missing_ok=True)
    def build(self,name,preferred="all"):
        data=self.load(name)
        clips=data["clips"]
        if preferred != "all":
            clips=[c for c in clips if c["language"]==preferred]
        if not clips:
            raise ValueError("Record or import at least one suitable sentence.")
        # Round-robin languages so a long language list doesn't hide other samples.
        groups={}
        for c in clips: groups.setdefault(c["language"],[]).append(c)
        ordered=[]
        while any(groups.values()):
            for group in groups.values():
                if group: ordered.append(group.pop(0))
        chunks=[]; seconds=0.
        for c in ordered:
            audio,rate=read_pcm(self.directory(name)/c["id"])
            audio=resample(audio,rate,16000)
            if seconds+len(audio)/16000+.15 > 45 and chunks: continue
            chunks.extend([audio,np.zeros(2400,dtype=np.float32)])
            seconds+=len(audio)/16000+.15
        if seconds < 3:
            raise ValueError("Reference needs at least 3 seconds of clean speech.")
        reference=self.directory(name)/f"reference-{preferred}.wav"
        write_pcm(reference,np.concatenate(chunks))
        data["reference"]=reference.name
        self.save(name,data)
        return reference
