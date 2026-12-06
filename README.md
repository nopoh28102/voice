# Voice Bridge — المترجم الصوتي المباشر

**Early working-source prototype (0.1.0)** for Windows 10/11 x64, designed for Arabic ↔ English meetings. It uses existing AI engines rather than training new models. No account, credits, or paid API required. Models must be downloaded before offline operation. The app is not yet validated on a physical Windows meeting or benchmarked on your hardware.

## Quick start — تشغيل البرنامج

1. Install [Python 3.11 x64](https://www.python.org/downloads/) with the Python launcher.
2. Download this repository as ZIP and extract it.
3. Double-click `start.cmd`. Or open PowerShell in the extracted folder:

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1
powershell -ExecutionPolicy Bypass -File .\start.ps1
```

The first session downloads Whisper, Marian and Piper models (potentially several GB, depending on the model). Do not choose Offline only until a session has successfully initialized with your selected engines. No conversation audio is sent to these model hosts. Actual latency depends on hardware and phrase length; the current engine is phrase-based near-real-time, not word-for-word simultaneous interpretation.

### Audio routing — mandatory for safe two-way audio

Use two **separate** virtual audio paths and physical headphones. For example, use two virtual cables, or [VB-CABLE](https://vb-audio.com/Cable/) plus a separate [Voicemeeter](https://vb-audio.com/Voicemeeter/) virtual path. The standard VB-CABLE driver supplies only one path; the A/B add-ons are donationware. Voicemeeter has its own donationware terms. Set up the second path according to its official instructions and avoid routing the translated output back to the incoming source. Free options are dependent on the virtual audio driver and its licensing, not Voice Bridge. Restart Windows if required by the driver.

| Route | Meeting app settings | Voice Bridge |
|---|---|---|
| Your reply | Microphone = Cable A Output (recording endpoint) | Real microphone → Cable A Input (playback endpoint) |
| Client | Speaker = Cable B Input (playback endpoint) | Cable B Output (recording endpoint) → physical headphones |

For a single standard VB-CABLE + Voicemeeter setup: use CABLE Input/Output as Cable A, and Voicemeeter Input/Out B1 as Cable B. Route only the meeting virtual input to B/B1 (not A/A1) and disable B/B1 on unrelated inputs; choose a physical A1 device if Voicemeeter requires one. Keep the headphone endpoint exclusive to the translated playback. See the official routing manual.

Select the real input and headphones manually; defaults are only suggestions. Choose **both** in Voice Bridge and click Start. For Google Meet, Zoom and Teams choose the corresponding devices in audio settings. Do not enable Windows “Listen to this device” or mix the two paths. If you only have one virtual cable, choose **out** or **in** mode; you need just the corresponding route, but do not have both spoken directions at once. Do not use speakers that leak the translated audio into your physical mic. Test with a colleague before a real client meeting.

### Quality profiles

- **Light**: `base` or `tiny` Whisper, CPU, Marian, Piper. Less accurate for Egyptian Arabic.
- **Balanced**: `small` Whisper, CPU, Marian, Piper. Default; still depends on hardware.
- **High quality**: `large-v3-turbo` Whisper + NVIDIA CUDA, optional Hy-MT2 translation + VoxCPM2 clone. CUDA and compatible cuBLAS/cuDNN libraries must be installed separately for faster-whisper; [upstream instructions](https://github.com/SYSTRAN/faster-whisper#gpu). This profile requires materially more RAM/VRAM and may be slow, or not fit, on a weak device. No speed or quality guarantee.
- Incoming Arabic is spoken by a Piper Arabic Kareem voice (not a guaranteed Egyptian voice; its dataset terms require separate review for commercial use); outgoing English uses the public-domain-dataset LJSpeech voice by default (female, not your identity). Use VoxCPM2 for your own voice.

### Your voice — no training needed

Install the optional VoxCPM dependency:

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1 -Clone
```

Install the appropriate PyTorch CUDA wheel for your GPU from [PyTorch](https://pytorch.org/get-started/locally/) before using CUDA cloning. VoxCPM2's Windows/Python package compatibility and memory needs should be verified on your hardware.

Select your physical microphone then click **Record 15s**, or import a clean WAV (3–60s, 10–20s recommended). Use your own natural voice in a quiet room, no music or other voices. Then choose **clone** under Outgoing voice, and choose CPU or CUDA as appropriate. CPU may be very slow. VoxCPM2 uses a reference sample, not a separately trained identity model. No need to send your voice to this repository or upload it to a website. Recordings are in `%LOCALAPPDATA%\VoiceBridge\profiles`, and Git ignores voice files. Delete references locally if no longer needed. Only clone a voice you own or have explicit consent to use. Inform other participants of AI-assisted translation.

Example reference script (Egyptian Arabic):

> أهلاً وسهلاً، أنا سعيد جدًا إننا بنتكلم النهارده. حابب أشرح فكرة المشروع بالتفصيل ونتفق على الخطوات اللي هنشتغل عليها الفترة الجاية. لو عندك أي سؤال، ممكن تسألني في أي وقت.

### Optional Tencent Hy-MT2 local translation

Default translation is Marian (Arabic ↔ English). For stronger contextual translation, download a suitable [Hy-MT2 1.8B GGUF](https://huggingface.co/tencent/Hy-MT2-1.8B-GGUF) variant and a Windows binary from [llama.cpp releases](https://github.com/ggml-org/llama.cpp/releases). Start its local server (choose the actual downloaded model file):

```powershell
.\llama-server.exe -m "C:\models\Hy-MT2.gguf" --host 127.0.0.1 --port 8080 -c 1024
```

Choose `hymt` in Voice Bridge. Requests go only to loopback; no key or external service. This is an optional integration, not a bundled model. Quality for dialects must be tested. Keep the server bound to loopback; do not expose it publicly.

## Architecture

- Audio capture and playback: PortAudio via sounddevice; explicit isolated Windows recording/playback endpoints.
- Phrase detection: WebRTC VAD, short pre-roll, silence endpoint and maximum phrase duration.
- Speech recognition: [faster-whisper](https://github.com/SYSTRAN/faster-whisper), local int8 CPU or CUDA.
- Translation: [Marian AR-EN](https://huggingface.co/Helsinki-NLP/opus-mt-ar-en), [Marian EN-AR](https://huggingface.co/Helsinki-NLP/opus-mt-en-ar) (Apache 2.0); optional [Tencent Hy-MT2](https://github.com/Tencent-Hunyuan/Hy-MT2).
- Local voice: [Piper](https://github.com/OHF-Voice/piper1-gpl); check individual voice model cards before redistribution or commercial use.
- Optional reference-based voice cloning: [OpenBMB VoxCPM2](https://github.com/OpenBMB/VoxCPM) (Apache 2.0), streaming output.
- Independent bounded phrase queues for both directions, stale phrase discard, explicit stop and outgoing mute, timestamped live captions, no automatic conversation storage.
- Inspired by [Sokuji](https://github.com/kizuna-ai-lab/sokuji), [AI Live Translator](https://github.com/Ahshika/AI-Live-Translator), and [Vox](https://github.com/w23x0/vox). Their source is not copied; established engine packages are reused directly. NLLB non-commercial weights are deliberately not used.

## Verification and limitations

```powershell
.\.venv\Scripts\python -m unittest discover -s tests -v
```

The unit tests cover segmentation, queue limits, resampling, route validation and clone-reference requirements. A separate Windows model-smoke workflow installs the real dependencies, downloads tiny Whisper, both Marian models and both Piper voices, and checks real text translation, audio generation and speech recognition from synthesized speech. It is not a live-call or cloning test. GitHub Actions runs these tests on Windows and creates a downloadable source ZIP. The ZIP is a Python launcher package, **not** a standalone EXE. Integration testing with real sound devices and downloaded model weights is still required. The model phase may take a while to stop while loading; the app prevents a second concurrent session. Audio devices are not auto-routed by the app; select them in both the meeting and Voice Bridge. The interpreter cannot translate every language yet; Arabic/English is the first pair. Translations can contain errors, especially names, numbers, slang, overlapping voices and specialized terminology; do not treat output as authoritative. Use captions to check important commitments.

## التثبيت بالعربي باختصار

- نزّل المشروع وثبّت Python 3.11، ثم افتح start.cmd.
- جهّز مسارين صوتيين افتراضيين مختلفين وسماعة حقيقية كما في الجدول.
- ابدأ بقاعدة Whisper base أو small، وCPU، وMarian، وPiper.
- شغّل اجتماع تجريبي أولاً. بعد التحميل يمكن اختيار Offline only.
- لنسخ صوتك ثبّت خيار Clone ثم سجّل 15 ثانية من داخل التطبيق واختر clone.
- الملف الصوتي خاص بك ولا يحتاج رفعه إلى GitHub.

## Windows installer 0.2.0 (beta)

Download `VoiceBridge-Setup-0.2.0.exe` from [Releases](https://github.com/nopoh28102/voice/releases) once the Windows build succeeds. No separately installed Python is needed. The unsigned installer bundles the Python runtime and base engine libraries; AI weights and the optional VoxCPM2 engine are downloaded separately on first setup. Keep enough free disk space. CPU is supported by the base engine; a compatible NVIDIA GPU is strongly recommended for voice cloning and lower latency. There are no paid API credits in the local pipeline.

### Voice Studio / تسجيل بصمة الصوت

1. Open **Voice Studio**; create a private profile using an English-letter name.
2. Select your physical microphone, select a language, and read the displayed sentence naturally. Record multiple sentences (4–30 seconds per recording) or import your own audio and enter the actual transcript. Arabic/Egyptian, English, French, German, Spanish, Russian, Japanese and Chinese scripts are included.
3. Inspect or play each recording, remove noisy clips, and build a reference using all languages or just a selected language. Aim for 20–45 seconds of varied clean speech. You may record only languages you speak; it is not necessary to speak every target language.
4. Install the optional local VoxCPM2 runtime (CPU or compatible NVIDIA CUDA), preview the voice, then choose **Use profile**. Enable VoxCPM2 in the meeting voice engine.
5. This is zero-shot reference enrollment, not neural-network fine-tuning. Samples stay on the PC, and voice similarity, pronunciation and speed vary. Delete samples you no longer want.

### Browser/Zoom (Google Meet, Teams, and compatible desktop meeting clients)

- Install the vendor's VB-CABLE and Voicemeeter virtual audio drivers separately; restart Windows if asked.
- Route meeting speakers to a dedicated virtual input and configure its matching recording device as the app's incoming source. Route the app's translated outgoing voice to the other virtual cable input; select its matching recording device as the meeting microphone.
- Use headphones and select the physical microphone only in VoiceBridge. Never route translated playback back into the incoming source. Use the **Meeting setup** panel to review routing and test devices.
- In Chrome/Edge, grant microphone permission and choose the virtual meeting microphone in the web meeting's audio settings. On Zoom choose the same devices in Audio settings. Disable aggressive noise suppression/automatic mic gain if it distorts synthesized speech; use echo prevention and headphones.
- Start the local engines, test both paths in a private meeting, and confirm that the client can hear you before using it with customers. The live pipeline currently supports Arabic ↔ English, not all the enrollment languages. This connects through Windows audio devices rather than a browser extension or meeting bot. Latency, clone quality and real meeting interoperability are not yet certified.
