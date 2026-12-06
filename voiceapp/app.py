"""Desktop settings, model initialization, and live captions."""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from queue import Queue, Empty
from pathlib import Path
import threading
import webbrowser
from . import __version__
from .config import Settings, PROFILE_DIR
from .audio import devices
from .session import Session

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"Voice Bridge • المترجم الصوتي  {__version__}")
        self.geometry("900x740")
        self.minsize(760, 660)
        self.events = Queue()
        self.session = None
        self.recording = False
        self.closing = False
        self.configure(padx=20, pady=18)
        self.style = ttk.Style(self)
        self.style.theme_use("clam")
        self.style.configure("Title.TLabel", font=("Segoe UI", 22, "bold"))
        self.style.configure("TButton", padding=7)
        ttk.Label(self, text="Voice Bridge", style="Title.TLabel").pack(anchor="w")
        ttk.Label(self, text="Arabic ↔ English  •  Local AI  •  Private voice profile").pack(anchor="w", pady=(0,12))
        routing = ttk.LabelFrame(self, text=" Audio routing / توجيه الصوت ", padding=10)
        routing.pack(fill="x")
        routing.columnconfigure(1, weight=1)
        self.selectors = {}
        for row, (key, label) in enumerate([
            ("mic", "Your real microphone"),
            ("meeting_input", "Meeting capture • Cable B output"),
            ("meeting_output", "Translated mic • Cable A input"),
            ("headphones", "Your physical headphones"),
        ]):
            ttk.Label(routing, text=label).grid(row=row, column=0, sticky="w", pady=3)
            box = ttk.Combobox(routing, state="readonly", width=53)
            box.grid(row=row, column=1, sticky="ew", padx=8, pady=3)
            self.selectors[key] = box
        self.refresh_button = ttk.Button(routing, text="Refresh", command=self.refresh)
        self.refresh_button.grid(row=0, column=2)
        ttk.Label(routing, text="Meeting's mic = Cable A output; meeting's speaker = Cable B input. Never route both to the same cable.", wraplength=750).grid(row=4,column=0,columnspan=3,sticky="w",pady=5)
        config = ttk.LabelFrame(self, text=" AI engines ", padding=10)
        config.pack(fill="x", pady=10)
        self.options = {}
        for i, (key, label, opts) in enumerate([
            ("mode", "Direction", ("both","out","in")),
            ("whisper", "Recognition", ("tiny","base","small","medium","large-v3-turbo")),
            ("device", "Compute", ("cpu","cuda")),
            ("translation", "Translation", ("marian","hymt")),
            ("tts", "Outgoing voice", ("piper","clone"))
        ]):
            ttk.Label(config, text=label).grid(row=0,column=i,sticky="w")
            box = ttk.Combobox(config, state="readonly", values=opts, width=15)
            box.set(opts[0])
            box.grid(row=1,column=i,padx=(0,8),sticky="ew")
            self.options[key]=box
        self.options["whisper"].set("small")
        self.offline = tk.BooleanVar(value=False)
        ttk.Checkbutton(config, text="Offline only (after first model download)", variable=self.offline).grid(row=2,column=0,columnspan=5,sticky="w",pady=(8,0))
        profile = ttk.Frame(self)
        profile.pack(fill="x")
        self.reference = tk.StringVar()
        ttk.Label(profile,text="Voice reference WAV:").pack(side="left")
        self.ref_entry = ttk.Entry(profile,textvariable=self.reference)
        self.ref_entry.pack(side="left",fill="x",expand=True,padx=(8,5))
        self.import_button = ttk.Button(profile,text="Import",command=self.import_voice)
        self.import_button.pack(side="left")
        self.record_button = ttk.Button(profile,text="Record 15s",command=self.record_voice)
        self.record_button.pack(side="left",padx=(5,0))
        self.studio_btn = ttk.Button(profile,text="Voice Studio",command=self.open_studio)
        self.studio_btn.pack(side="left",padx=(5,0))
        bar = ttk.Frame(self)
        bar.pack(fill="x", pady=12)
        self.start_btn = ttk.Button(bar,text="▶ Start interpreter",command=self.start)
        self.start_btn.pack(side="left")
        self.stop_btn = ttk.Button(bar,text="■ Stop", command=self.stop, state="disabled")
        self.stop_btn.pack(side="left",padx=7)
        self.mute = tk.BooleanVar(value=False)
        ttk.Checkbutton(bar,text="Mute my translation",variable=self.mute,command=self.toggle_mute).pack(side="left")
        ttk.Button(bar,text="Browser meeting setup",command=self.meeting_setup).pack(side="right",padx=3)
        ttk.Button(bar,text="Clear captions",command=self.clear).pack(side="right")
        self.status = tk.StringVar(value="Configure audio devices, then start.")
        ttk.Label(self,textvariable=self.status,wraplength=830).pack(anchor="w",pady=(0,5))
        frame = ttk.Frame(self)
        frame.pack(fill="both",expand=True)
        self.log = tk.Text(frame,wrap="word",font=("Segoe UI",11),state="disabled",height=10)
        scroll = ttk.Scrollbar(frame,command=self.log.yview)
        self.log.configure(yscrollcommand=scroll.set)
        self.log.pack(side="left",fill="both",expand=True)
        scroll.pack(side="right",fill="y")
        ttk.Label(self,text="Captions stay in memory. Let other participants know you use AI translation.",wraplength=820).pack(anchor="w",pady=5)
        self.refresh()
        self.after(80,self.poll)
        self.protocol("WM_DELETE_WINDOW",self.close)

    def refresh(self):
        try:
            all_devices = devices()
            # Prefer WASAPI for Windows routing; use other hosts only if needed.
            wasapi = [item for item in all_devices if "WASAPI" in item[2].upper()]
            source = wasapi or all_devices
            for key, box in self.selectors.items():
                kind = "input" if key in ("mic","meeting_input") else "output"
                values = [f"{i}: {d['name']} ({host})" for i,d,host in source if d[f"max_{kind}_channels"] > 0]
                box["values"] = values
                box.set("")
                if key == "meeting_output":
                    matches=[v for v in values if "cable input" in v.lower()]
                    if matches: box.set(matches[0])
                elif key == "meeting_input":
                    matches=[v for v in values if "voicemeeter" in v.lower() and ("out b1" in v.lower() or "output" in v.lower())]
                    if matches: box.set(matches[0])
                if key in ("mic","headphones") and values:
                    choices = [v for v in values if not any(x in v.lower() for x in ("cable","voicemeeter","virtual"))]
                    if choices:
                        box.set(choices[0])
        except Exception as exc:
            self.status.set(str(exc))

    def id(self, key, required=True):
        value=self.selectors[key].get()
        if not value:
            if not required: return -1
            raise ValueError(f"Choose {key.replace('_',' ')}.")
        return int(value.split(":",1)[0])

    def open_studio(self):
        if self.recording or (self.session and self.session.running): return
        from .studio import Studio
        Studio(self)

    def meeting_setup(self):
        window=tk.Toplevel(self)
        window.title("Browser and Zoom • Audio setup")
        window.geometry("650x480")
        frame=ttk.Frame(window,padding=18);frame.pack(fill="both",expand=True)
        ttk.Label(frame,text="Connect your meeting",style="Title.TLabel").pack(anchor="w")
        steps=("1. Install VB-CABLE and Voicemeeter from their official sites; reboot if required.\n\n"
               "2. On the meeting site choose microphone: CABLE Output. Speaker: Voicemeeter Input.\n\n"
               "3. In Voicemeeter route only virtual input to B / B1, not A / A1. In Voice Bridge choose CABLE Input (meeting output), Voicemeeter Out B1 (meeting capture), real microphone and physical headphones.\n\n"
               "4. In Chrome allow microphone access for the meeting. Select the devices in Meet settings or Zoom audio settings. Test with a colleague. Do not select the same route in both directions.")
        ttk.Label(frame,text=steps,wraplength=610,justify="left").pack(anchor="w",pady=12)
        for caption,url in [("Open Google Meet","https://meet.google.com/"),("Open Zoom Web","https://app.zoom.us/wc"),("VB-CABLE driver","https://vb-audio.com/Cable/"),("Voicemeeter","https://vb-audio.com/Voicemeeter/")]:
            ttk.Button(frame,text=caption,command=lambda u=url:webbrowser.open(u)).pack(fill="x",pady=2)

    def import_voice(self):
        path=filedialog.askopenfilename(filetypes=[("WAV audio","*.wav")])
        if path:
            self.reference.set(path)

    def record_voice(self):
        if self.recording or (self.session and self.session.running):
            return
        try:
            mic=self.id("mic")
        except ValueError as exc:
            messagebox.showerror("Microphone",str(exc))
            return
        self.recording=True
        self.record_button.configure(state="disabled")
        self.studio_btn.configure(state="disabled")
        self.start_btn.configure(state="disabled")
        self.status.set("Recording your voice for 15 seconds… speak naturally in Arabic.")
        def worker():
            try:
                import sounddevice as sd
                import soundfile as sf
                from uuid import uuid4
                rate=int(sd.query_devices(mic)["default_samplerate"])
                audio=sd.rec(rate*15,samplerate=rate,channels=1,device=mic,dtype="float32")
                sd.wait()
                PROFILE_DIR.mkdir(parents=True,exist_ok=True)
                path=PROFILE_DIR / f"reference-{uuid4().hex[:8]}.wav"
                sf.write(str(path),audio,rate,subtype="PCM_16")
                self.events.put(("recorded",str(path)))
            except Exception as exc:
                self.events.put(("record_error",str(exc)))
        threading.Thread(target=worker,daemon=True).start()

    def notify(self, kind, text):
        self.events.put((kind,text))

    def start(self):
        if self.session and self.session.running:
            return
        try:
            opts={key:box.get() for key,box in self.options.items()}
            mode=opts["mode"]
            cfg=Settings(mic=self.id("mic",mode!="in"),meeting_input=self.id("meeting_input",mode!="out"),
                meeting_output=self.id("meeting_output",mode!="in"),headphones=self.id("headphones",mode!="out"),
                reference=self.reference.get(),local_only=self.offline.get(),**opts).validate()
            self.session=Session(cfg,self.notify)
            self.toggle_mute()
            self.set_active(True)
            self.session.start()
        except Exception as exc:
            self.set_active(False)
            messagebox.showerror("Can't start",str(exc))

    def set_active(self, active):
        for box in [*self.selectors.values(),*self.options.values()]:
            box.configure(state="disabled" if active else "readonly")
        for button in (self.refresh_button,self.import_button,self.record_button,self.studio_btn,self.ref_entry,self.start_btn):
            button.configure(state="disabled" if active else "normal")
        self.stop_btn.configure(state="normal" if active else "disabled")

    def stop(self):
        if self.session:
            self.session.stop()
            self.status.set("Stopping…")
            self.stop_btn.configure(state="disabled")

    def toggle_mute(self):
        if self.session:
            (self.session.out_muted.set if self.mute.get() else self.session.out_muted.clear)()

    def clear(self):
        self.log.configure(state="normal")
        self.log.delete("1.0","end")
        self.log.configure(state="disabled")

    def poll(self):
        while True:
            try:
                kind,text=self.events.get_nowait()
            except Empty:
                break
            if kind in ("caption","warning","error"):
                self.log.configure(state="normal")
                self.log.insert("end",text+"\n\n")
                if int(self.log.index("end-1c").split(".")[0])>500:
                    self.log.delete("1.0","100.0")
                self.log.see("end")
                self.log.configure(state="disabled")
            if kind in ("status","warning","error","stopped"):
                self.status.set(text)
            if kind=="stopped":
                self.set_active(False)
            if kind in ("recorded","record_error"):
                self.recording=False
                self.record_button.configure(state="normal")
                self.studio_btn.configure(state="normal")
                self.start_btn.configure(state="normal")
                if kind=="recorded":
                    self.reference.set(text)
                    self.status.set("Private voice sample saved locally.")
                else:
                    self.status.set(text)
        if self.closing and not self.recording and not (self.session and self.session.running):
            self.destroy()
            return
        self.after(80,self.poll)

    def close(self):
        if self.recording or (self.session and self.session.running):
            self.closing=True
            self.stop()
            self.status.set("Closing after the current work finishes…")
        else:
            self.destroy()

def main():
    App().mainloop()

if __name__=="__main__":
    main()
