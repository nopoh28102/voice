"""Two independent worker queues with bounded delay and explicit routing."""
import threading
import time
from queue import Queue, Empty
from .audio import capture, play
from .engines import Engines

class Session:
    def __init__(self, settings, notify):
        self.settings = settings.validate()
        self.notify = notify
        self.stop_event = threading.Event()
        self.out_muted = threading.Event()
        self.in_muted = threading.Event()
        self.thread = None
        self.engines = None

    @property
    def running(self):
        return self.thread is not None and self.thread.is_alive()

    def start(self):
        if self.running:
            raise RuntimeError("Session already running")
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def stop(self):
        self.stop_event.set()
        if self.engines is not None and self.engines.clone is not None:
            try: self.engines.clone.interrupt()
            except OSError: pass

    def guard(self, callback, *args):
        try:
            callback(*args)
        except Exception as exc:
            if not self.stop_event.is_set():
                self.notify("error", f"{type(exc).__name__}: {exc}")
            self.stop()

    def run(self):
        workers = []
        try:
            self.engines = Engines(self.settings, self.notify)
            self.engines.prepare()
            if self.stop_event.is_set():
                return
            s = self.settings
            routes = []
            if s.mode in ("both", "out"):
                routes.append((s.mic, s.meeting_output, "ar", "en", self.out_muted))
            if s.mode in ("both", "in"):
                routes.append((s.meeting_input, s.headphones, "en", "ar", self.in_muted))
            for input_id, output_id, source, target, muted in routes:
                phrases = Queue(maxsize=3)
                for fn, args in [
                    (capture, (input_id, phrases, self.stop_event, muted, s, self.notify)),
                    (self.process, (phrases, output_id, source, target, muted))
                ]:
                    thread = threading.Thread(target=self.guard, args=(fn, *args), daemon=True)
                    workers.append(thread)
                    thread.start()
            if not self.stop_event.is_set():
                self.notify("status", "Live — both selected routes active")
            self.stop_event.wait()
        except Exception as exc:
            self.notify("error", f"{type(exc).__name__}: {exc}")
        finally:
            self.stop()
            for worker in workers:
                worker.join()
            if self.engines is not None:
                self.engines.close()
            self.engines = None
            self.notify("stopped", "Session stopped.")

    def process(self, queue, output, source, target, muted):
        while not self.stop_event.is_set():
            try:
                stamp, audio = queue.get(timeout=.15)
            except Empty:
                continue
            if muted.is_set() or time.monotonic() - stamp > self.settings.max_age:
                continue
            text = self.engines.transcribe(audio, source)
            if not text or muted.is_set() or self.stop_event.is_set():
                continue
            translated = self.engines.translate(text, source, target)
            if not translated or muted.is_set() or self.stop_event.is_set():
                continue
            age = time.monotonic() - stamp
            if age > self.settings.max_age:
                self.notify("warning", "Stale phrase discarded to keep the conversation current.")
                continue
            self.notify("caption", f"{source.upper()} → {target.upper()}  [{age:.1f}s processing]\n{text}\n{translated}")
            play(output, self.engines.speak(translated, target), self.stop_event, muted)
