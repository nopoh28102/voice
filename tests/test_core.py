import unittest
from queue import Queue
import numpy as np
from voiceapp.audio import Segmenter, resample, put_latest
from voiceapp.config import Settings

class Detector:
    def is_speech(self, pcm, rate):
        return bool(np.frombuffer(pcm,dtype="<i2").any())

class CoreTests(unittest.TestCase):
    def test_resample(self):
        self.assertEqual(len(resample(np.zeros(48000),48000,16000)),16000)

    def test_vad_phrase(self):
        vad=Segmenter(Detector(),silence_ms=90)
        result=None
        for frame in [np.zeros(480)]*4+[np.ones(480)*.2]*8+[np.zeros(480)]*3:
            result=vad.feed(frame)
        self.assertIsNotNone(result)
        self.assertGreater(len(result),480*6)

    def test_silence(self):
        vad=Segmenter(Detector())
        for _ in range(100):
            self.assertIsNone(vad.feed(np.zeros(480)))

    def test_bounded_queue(self):
        q=Queue(2)
        self.assertFalse(put_latest(q,1))
        put_latest(q,2)
        self.assertTrue(put_latest(q,3))
        self.assertEqual([q.get(),q.get()],[2,3])

    def test_separate_routes(self):
        with self.assertRaises(ValueError):
            Settings(0,0,2,3).validate()
        with self.assertRaises(ValueError):
            Settings(0,1,2,2).validate()
        self.assertEqual(Settings(0,1,2,3).validate().mode,"both")

    def test_reference_required(self):
        with self.assertRaises(ValueError):
            Settings(0,1,2,3,tts="clone").validate()

if __name__=="__main__":
    unittest.main()
