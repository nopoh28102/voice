"""Voice enrollment window: record, import, review and build local profiles."""
import threading
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog
from queue import Queue, Empty
from .profiles import ProfileStore, LANGUAGES
from .clone_runtime import install_clone, clone_python

class Studio(tk.Toplevel):
    def __init__(self,parent):
        super().__init__(parent)
        self.parent=parent
        self.title("Voice Studio • استوديو بصمتي الصوتية")
        self.geometry("820x700")
        self.minsize(690,610)
        self.store=ProfileStore()
        self.events=Queue()
        self.busy=False
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.transient(parent)
        self.grab_set()
        root=ttk.Frame(self,padding=16); root.pack(fill="both",expand=True)
        ttk.Label(root,text="Voice Studio",style="Title.TLabel").pack(anchor="w")
        ttk.Label(root,text="Create a private reference profile from several natural sentences. No voice upload.",wraplength=760).pack(anchor="w",pady=(0,12))
        top=ttk.Frame(root); top.pack(fill="x")
        self.profile=ttk.Combobox(top,state="readonly",values=self.store.list(),width=25)
        self.profile.pack(side="left"); self.profile.bind("<<ComboboxSelected>>",lambda _:self.refresh())
        ttk.Button(top,text="+ New profile",command=self.new_profile).pack(side="left",padx=6)
        self.consent=tk.BooleanVar(value=False)
        ttk.Checkbutton(root,text="I own this voice or have explicit permission to use it",variable=self.consent).pack(anchor="w",pady=8)
        row=ttk.Frame(root); row.pack(fill="x")
        self.language=ttk.Combobox(row,values=list(LANGUAGES),state="readonly",width=8)
        self.language.set("ar"); self.language.pack(side="left")
        self.language.bind("<<ComboboxSelected>>",lambda _:self.prompt(0))
        self.index=0
        ttk.Button(row,text="Next sentence",command=lambda:self.prompt(self.index+1)).pack(side="left",padx=6)
        ttk.Label(row,text="Read the sentence naturally or replace it with your own").pack(side="left")
        self.text=tk.Text(root,height=3,wrap="word",font=("Segoe UI",12))
        self.text.pack(fill="x",pady=7)
        self.prompt(0)
        tools=ttk.Frame(root);tools.pack(fill="x")
        ttk.Label(tools,text="Seconds:").pack(side="left")
        self.seconds=ttk.Spinbox(tools,from_=4,to=30,width=5)
        self.seconds.set(12);self.seconds.pack(side="left",padx=4)
        self.record=ttk.Button(tools,text="● Record",command=self.record_clip);self.record.pack(side="left",padx=3)
        self.import_btn=ttk.Button(tools,text="Import audio",command=self.import_clip);self.import_btn.pack(side="left",padx=3)
        ttk.Button(tools,text="Play selected",command=self.play_clip).pack(side="left",padx=3)
        ttk.Button(tools,text="Delete selected",command=self.delete_clip).pack(side="left",padx=3)
        self.tree=ttk.Treeview(root,columns=("lang","duration","text"),show="headings",height=7,selectmode="browse")
        for key,title,width in [("lang","Language",100),("duration","Seconds",75),("text","Recorded sentence",440)]:
            self.tree.heading(key,text=title);self.tree.column(key,width=width,stretch=key=="text")
        self.tree.pack(fill="both",expand=True,pady=10)
        build=ttk.Frame(root);build.pack(fill="x")
        self.preferred=ttk.Combobox(build,values=["all",*LANGUAGES],state="readonly",width=8)
        self.preferred.set("all");self.preferred.pack(side="left")
        ttk.Button(build,text="Build voice profile",command=self.build).pack(side="left",padx=6)
        ttk.Button(build,text="Use in interpreter",command=self.use).pack(side="left")
        backend=ttk.Frame(root);backend.pack(fill="x",pady=8)
        ttk.Button(backend,text="Install clone engine (CPU)",command=lambda:self.install("cpu")).pack(side="left")
        ttk.Button(backend,text="Install NVIDIA clone engine",command=lambda:self.install("cuda")).pack(side="left",padx=6)
        ttk.Button(backend,text="Preview voice",command=self.preview).pack(side="left")
        self.status=tk.StringVar(value="Create a profile and record 3–8 sentences in your natural voice.")
        ttk.Label(root,textvariable=self.status,wraplength=760).pack(anchor="w")
        if self.store.list():self.profile.set(self.store.list()[0]);self.refresh()
        self.after(100,self.poll)
    def prompt(self,index):
        prompts=LANGUAGES[self.language.get()][1]
        self.index=index%len(prompts)
        self.text.delete("1.0","end");self.text.insert("1.0",prompts[self.index])
    def new_profile(self):
        if self.busy:return
        name=simpledialog.askstring("New profile","Name (English letters/numbers):",parent=self)
        if not name:return
        try:
            self.store.create(name);self.profile["values"]=self.store.list();self.profile.set(name);self.refresh()
        except Exception as e:messagebox.showerror("Profile",str(e),parent=self)
    def require_profile(self):
        value=self.profile.get()
        if not value:raise ValueError("Create or select a profile first.")
        return value
    def clip_args(self):
        if not self.consent.get():raise ValueError("Confirm that you may use this voice.")
        text=self.text.get("1.0","end").strip()
        if not text:raise ValueError("Enter the sentence you will speak.")
        return self.require_profile(),self.language.get(),text
    def launch(self,work,on_success=None):
        if self.busy:return
        self.busy=True
        self.done_callback=on_success
        def do():
            try:self.events.put(("done",work()))
            except Exception as exc:self.events.put(("error",str(exc)))
        threading.Thread(target=do,daemon=True).start()
    def record_clip(self):
        if self.busy:return
        try:
            name,lang,text=self.clip_args()
            seconds=int(self.seconds.get())
            if not 4<=seconds<=30: raise ValueError("Recording must be 4–30 seconds.")
            mic=self.parent.id("mic")
        except Exception as e:messagebox.showerror("Recording",str(e),parent=self);return
        self.status.set(f"Recording {seconds}s — speak now.")
        def work():
            import sounddevice as sd
            rate=int(sd.query_devices(mic)["default_samplerate"])
            audio=sd.rec(rate*seconds,samplerate=rate,channels=1,device=mic,dtype="float32")
            sd.wait()
            return self.store.add(name,lang,text,audio,rate)
        self.launch(work,lambda _:self.after_clip())
    def import_clip(self):
        if self.busy:return
        try:name,lang,text=self.clip_args()
        except Exception as e:messagebox.showerror("Import",str(e),parent=self);return
        file=filedialog.askopenfilename(parent=self,filetypes=[("Audio","*.wav *.flac *.ogg *.mp3"),("All files","*.*")])
        if not file:return
        def work():
            import soundfile as sf
            info=sf.info(file)
            if info.duration>40:raise ValueError("Use an individual recording of up to 30 seconds.")
            audio,rate=sf.read(file,dtype="float32")
            return self.store.add(name,lang,text,audio,rate)
        self.launch(work,lambda _:self.after_clip())
    def after_clip(self):
        self.refresh();self.prompt(self.index+1);self.status.set("Sample saved locally. Record the next sentence.")
    def refresh(self):
        for row in self.tree.get_children():self.tree.delete(row)
        if self.profile.get():
            d=self.store.load(self.profile.get())
            for c in d["clips"]:
                self.tree.insert("","end",iid=c["id"],values=(c["language"],c["seconds"],c["text"]))
            self.status.set(f"{len(d['clips'])} private clips • {sum(c['seconds'] for c in d['clips']):.1f}s recorded")
    def selected(self):
        ids=self.tree.selection()
        if not ids:raise ValueError("Select a recording first.")
        return self.require_profile(),ids[0]
    def play_clip(self):
        if self.busy:return
        try:name,clip=self.selected();device=self.parent.id("headphones")
        except Exception as e:messagebox.showerror("Playback",str(e),parent=self);return
        def work():
            import soundfile as sf
            import sounddevice as sd
            audio,rate=sf.read(str(self.store.directory(name)/clip),dtype="float32")
            sd.play(audio,rate,device=device);sd.wait()
        self.launch(work,lambda _:self.status.set("Playback finished"))
    def delete_clip(self):
        if self.busy:return
        try:name,clip=self.selected()
        except Exception as e:messagebox.showerror("Delete",str(e),parent=self);return
        if messagebox.askyesno("Delete recording","Delete this local voice sample?",parent=self):
            self.store.remove(name,clip);self.refresh()
    def build(self):
        if self.busy:return
        try:
            if not self.consent.get():raise ValueError("Confirm voice consent first.")
            ref=self.store.build(self.require_profile(),self.preferred.get())
            self.status.set(f"Reference generated: {ref.name}. Select Use in interpreter.")
        except Exception as e:messagebox.showerror("Build profile",str(e),parent=self)
    def reference(self):
        name=self.require_profile();data=self.store.load(name)
        if not data.get("reference"):raise ValueError("Build or rebuild the profile first.")
        path=self.store.directory(name)/data["reference"]
        if not path.is_file():raise ValueError("Missing reference. Rebuild the profile.")
        return path
    def use(self):
        if self.busy:return
        try:
            if not self.consent.get():raise ValueError("Confirm voice consent first.")
            self.parent.reference.set(str(self.reference()))
            self.parent.options["tts"].set("clone")
            self.parent.status.set("Voice profile selected.")
            self.destroy()
        except Exception as e:messagebox.showerror("Profile",str(e),parent=self)
    def install(self,device):
        if self.busy:return
        if not messagebox.askyesno("Install local engine","Download optional VoxCPM dependencies? This can take multiple GB. No API key required.",parent=self):return
        self.status.set("Installing local voice engine…")
        self.launch(lambda:install_clone(lambda text:self.events.put(("status",text)),device),
                    lambda _:self.status.set("Clone engine installed. Preview your voice next."))
    def preview(self):
        if self.busy:return
        try:
            if not self.consent.get():raise ValueError("Confirm voice consent first.")
            ref=self.reference();device=self.parent.id("headphones")
            text=self.text.get("1.0","end").strip()
            if not text:raise ValueError("Enter preview text.")
            compute=self.parent.options["device"].get();offline=self.parent.offline.get()
        except Exception as e:messagebox.showerror("Preview",str(e),parent=self);return
        self.status.set("Loading VoxCPM2 and generating preview. First load may take several minutes.")
        def work():
            from .clone_client import CloneClient
            from .audio import play
            client=CloneClient(compute,offline)
            try:play(device,client.speak(text,str(ref)),threading.Event(),threading.Event())
            finally:client.close()
        self.launch(work,lambda _:self.status.set("Voice preview finished."))
    def poll(self):
        while True:
            try:kind,data=self.events.get_nowait()
            except Empty:break
            if kind=="status":self.status.set(data)
            else:
                self.busy=False
                if kind=="error":self.status.set(data);messagebox.showerror("Voice Studio",data,parent=self)
                elif self.done_callback:self.done_callback(data)
        self.after(100,self.poll)
    def close(self):
        if self.busy:
            self.status.set("Please wait for the current recording, installation or preview.")
        else:self.destroy()
