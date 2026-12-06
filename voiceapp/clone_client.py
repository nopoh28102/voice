"""VoxCPM streaming process client, separated from base runtime."""
import base64
import json
import os
import subprocess
import numpy as np
from .clone_runtime import clone_python, ROOT
from .config import MODEL_DIR

class CloneClient:
    def __init__(self,device,offline):
        self.process=subprocess.Popen([str(clone_python()),"-u","-m","voiceapp.clone_worker"],
            cwd=str(ROOT),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
            text=True,encoding="utf-8",errors="replace",bufsize=1,
            creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0),
            env={**os.environ,"PYTHONUTF8":"1"})
        try:
            self.send({"device":device,"offline":offline,"cache":str(MODEL_DIR/"voxcpm")})
            if not self.read().get("ready"):
                raise RuntimeError("Voice model did not initialize.")
        except BaseException:
            self.close()
            raise
    def send(self,message):
        self.process.stdin.write(json.dumps(message,ensure_ascii=True)+"\n")
        self.process.stdin.flush()
    def read(self):
        while True:
            line=self.process.stdout.readline()
            if not line: raise RuntimeError("Voice engine ended unexpectedly.")
            try: msg=json.loads(line)
            except ValueError: continue
            if "error" in msg: raise RuntimeError(msg["error"])
            return msg
    def speak(self,text,reference):
        complete=False
        try:
            self.send({"text":text,"reference":reference})
            while True:
                msg=self.read()
                if msg.get("done"):
                    complete=True
                    return
                if "audio" in msg:
                    yield np.frombuffer(base64.b64decode(msg["audio"]),dtype="<f4"),int(msg["rate"])
        finally:
            if not complete:
                self.close()
    def interrupt(self):
        if self.process.poll() is None:
            self.process.terminate()
    def close(self):
        if self.process.poll() is None:
            self.process.terminate()
            try: self.process.wait(timeout=3)
            except subprocess.TimeoutExpired: self.process.kill()
        for pipe in (self.process.stdin,self.process.stdout):
            if pipe and not pipe.closed: pipe.close()
