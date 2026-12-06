import tempfile
import unittest
import numpy as np
from voiceapp.profiles import ProfileStore, clean_audio
from pathlib import Path

class ProfileTests(unittest.TestCase):
    def test_multilingual_enrollment(self):
        with tempfile.TemporaryDirectory() as root:
            store = ProfileStore(Path(root))
            store.create("MyVoice")
            samples = .15*np.sin(np.arange(16000*4)*.06)
            first = store.add("MyVoice","ar","أهلاً",samples,16000)
            store.add("MyVoice","en","Hello",samples,16000)
            self.assertEqual(store.list(),["MyVoice"])
            self.assertEqual(len(store.load("MyVoice")["clips"]),2)
            ref = store.build("MyVoice")
            self.assertTrue(ref.exists())
            self.assertTrue(store.build("MyVoice","en").exists())
            store.remove("MyVoice", first["id"])
            self.assertFalse(ref.exists())
            self.assertIsNone(store.load("MyVoice")["reference"])
    def test_invalid_samples(self):
        for samples in (np.zeros(64000), np.ones(64000)):
            with self.assertRaises(ValueError):
                clean_audio(samples,16000)
    def test_bad_profile_name(self):
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(ValueError):
                ProfileStore(root).create("../bad")

if __name__ == "__main__":
    unittest.main()
