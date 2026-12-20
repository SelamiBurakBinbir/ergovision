"""Arayuz (arayuz.py) ve ortak oturum sinifi (ergonomi.session).

Streamlit AppTest ile her sayfa hatasiz cizilmeli; sentetik oturumlarla Oturumlar,
Karsilastirma ve Ayarlar sayfalari gercek veriyle calismali.
"""
import json
import os
import shutil
import tempfile
import unittest

import numpy as np

from tests.synth import make_session

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "arayuz.py")
PAGES = ["Video Analizi", "Canlı Analiz", "Oturumlar", "Karşılaştırma", "Doğrulama", "Ayarlar"]

try:
    from streamlit.testing.v1 import AppTest
except ImportError:          # streamlit kurulu degilse arayuz testleri atlanir
    AppTest = None


class WriterTests(unittest.TestCase):
    def test_writer_falls_back_and_reports_codec(self):
        import cv2
        from ergonomi.session import make_writer
        with tempfile.TemporaryDirectory() as d:
            w, codec = make_writer(cv2, os.path.join(d, "x.mp4"), 25.0, (64, 48))
            for _ in range(5):
                w.write(np.zeros((48, 64, 3), np.uint8))
            w.release()
            self.assertIn(codec, ("avc1", "mp4v"))
            self.assertGreater(os.path.getsize(os.path.join(d, "x.mp4")), 0)


class SessionTests(unittest.TestCase):
    def test_finish_is_idempotent_and_writes_summary(self):
        from ergonomi.config import load_config
        from ergonomi.session import AnalysisSession
        with tempfile.TemporaryDirectory() as d:
            s = AnalysisSession(load_config(None), "x.mp4", src_fps=25, log_dir=d, complexity=0)
            for i in range(3):
                s.step(np.zeros((120, 160, 3), np.uint8), i * 0.04)
            p1 = s.finish(interrupted=True)
            p2 = s.finish()
            self.assertIs(p1, p2)
            with open(os.path.join(d, "summary.json"), encoding="utf-8") as fh:
                saved = json.load(fh)
            self.assertEqual(saved["frames"], 3)
            self.assertTrue(saved["interrupted"])


@unittest.skipIf(AppTest is None, "streamlit kurulu degil")
class UiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.out = os.path.join(cls.tmp, "out")
        inp = {"muscle_use": 1}
        for i in range(2):
            make_session(os.path.join(cls.out, f"asis_{i}"),
                         lambda t: dict(trunk=35, neck_raw=45, upper_arm=70, lower_arm=30, wrist=10),
                         duration=6, fps=10, inputs=inp)
            make_session(os.path.join(cls.out, f"tobe_{i}"),
                         lambda t: dict(trunk=5, neck_raw=20, upper_arm=15, lower_arm=80, wrist=5),
                         duration=6, fps=10, inputs=inp)
        os.environ["ERGO_OUT"] = cls.out
        os.environ["ERGO_UPLOADS"] = os.path.join(cls.tmp, "uploads")

    @classmethod
    def tearDownClass(cls):
        os.environ.pop("ERGO_OUT", None)
        os.environ.pop("ERGO_UPLOADS", None)
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def app(self, page):
        at = AppTest.from_file(APP, default_timeout=60)
        at.run()
        at.sidebar.radio(key="page").set_value(page).run()
        self.assertFalse(at.exception, [e.value for e in at.exception])
        return at

    def test_every_page_renders(self):
        for page in PAGES:
            with self.subTest(page=page):
                at = self.app(page)
                self.assertTrue(at.header, page)

    def test_sessions_page_lists_sessions(self):
        at = self.app("Oturumlar")
        df = at.dataframe[0].value
        self.assertEqual(len(df), 4)
        self.assertTrue(at.metric)          # secilen oturumun ozet kartlari

    def test_compare_page_builds_report(self):
        at = self.app("Karşılaştırma")
        at.multiselect(key="cmp_asis").set_value(["asis_0", "asis_1"]).run()
        at.multiselect(key="cmp_tobe").set_value(["tobe_0", "tobe_1"]).run()
        at.button[0].click().run()
        self.assertFalse(at.exception, [e.value for e in at.exception])
        out = os.path.join(self.out, "_raporlar", "rapor")
        for f in ("rapor.md", "comparison.json", "darbogaz.png"):
            self.assertTrue(os.path.isfile(os.path.join(out, f)), f)
        labels = {m.label: m.value for m in at.metric}
        self.assertIn("Ortalama RULA (To-Be)", labels)
        # rapor klasoru oturum listesine girmemeli
        at.sidebar.radio(key="page").set_value("Oturumlar").run()
        self.assertEqual(len(at.dataframe[0].value), 4)

    def test_settings_apply_changes_session_config_only(self):
        with open(os.path.join(ROOT, "config.yaml"), encoding="utf-8") as fh:
            before = fh.read()
        at = self.app("Ayarlar")
        at.selectbox(key="set_muscle_use").set_value(1).run()
        at.button[0].click().run()             # form "Uygula"
        self.assertFalse(at.exception)
        self.assertEqual(at.session_state.cfg["inputs"]["muscle_use"], 1)
        with open(os.path.join(ROOT, "config.yaml"), encoding="utf-8") as fh:
            self.assertEqual(fh.read(), before)


if __name__ == "__main__":
    unittest.main()
