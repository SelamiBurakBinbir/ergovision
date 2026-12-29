"""Arayuz (arayuz.py) ve ortak oturum sinifi (ergonomi.session).

Streamlit AppTest ile iki sayfa (Video Analizi, Canli Analiz) hatasiz cizilmeli; sonuc ekrani
sentetik bir oturumla 3 kart, seviye dagilimi ve RULA/REBA grafiklerini birlikte gostermeli.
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
PAGES = ["Video Analizi", "Canlı Analiz"]

try:
    from streamlit.testing.v1 import AppTest
except ImportError:          # streamlit kurulu degilse arayuz testleri atlanir
    AppTest = None


@unittest.skipIf(AppTest is None, "streamlit kurulu degil")
class MediaServingTests(unittest.TestCase):
    """starlette 1.8+ ile Streamlit'in gzip katmani resim/videoya baslik gondermiyordu
    (arayuzde bos grafik ve acilmayan video). requirements.txt: starlette<1.8."""

    def test_media_responses_start_with_headers(self):
        import asyncio
        from streamlit.web.server.starlette.starlette_gzip_middleware import MediaAwareGZipMiddleware

        async def app(scope, receive, send):
            ctype = scope["path"].strip("/").replace("_", "/").encode()
            await send({"type": "http.response.start", "status": 200,
                        "headers": [(b"content-type", ctype)]})
            await send({"type": "http.response.body", "body": b"x" * 5000, "more_body": False})

        async def call(path, gzip):
            sent = []

            async def send(m):
                sent.append(m["type"])

            async def receive():
                return {"type": "http.request"}
            hdr = [(b"accept-encoding", b"gzip")] if gzip else []
            await MediaAwareGZipMiddleware(app)({"type": "http", "path": path, "headers": hdr},
                                                receive, send)
            return sent

        for path in ("/image_png", "/video_mp4"):
            for gz in (True, False):
                with self.subTest(path=path, gzip=gz):
                    self.assertEqual(asyncio.run(call(path, gz))[:1], ["http.response.start"],
                                     "starlette surumu uyumsuz: pip install \"starlette<1.8\"")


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


class TaskTests(unittest.TestCase):
    """3 gorev sorusu -> RULA/REBA girdileri (ergonomi.task)."""

    def setUp(self):
        from ergonomi.config import load_config
        self.base = load_config(None)

    def test_mapping(self):
        from ergonomi.task import apply_task
        c = apply_task(self.base, True, "5–10 kg", "Orta (tutacaksız ama kavranabilir)")
        i = c["inputs"]
        self.assertEqual((i["muscle_use"], i["reba_activity"]), (1, 1))
        self.assertEqual((i["load_force"], i["reba_load"], i["reba_coupling"]), (1, 1, 1))
        c = apply_task(self.base, False, "< 2 kg", "İyi (tutacaklı)")
        i = c["inputs"]
        self.assertEqual((i["muscle_use"], i["reba_activity"], i["load_force"], i["reba_load"],
                          i["reba_coupling"]), (0, 0, 0, 0, 0))

    def test_rula_load_is_intermittent_and_base_untouched(self):
        from ergonomi.task import LOADS, apply_task
        # 'statik/tekrarli' (2) yuksuz karelere de +2 ekler; arayuz hic secmez
        self.assertNotIn(2, [rula for rula, _ in LOADS.values()])
        apply_task(self.base, True, "> 10 kg", "Zayıf")
        self.assertEqual(self.base["inputs"]["muscle_use"], 0)


@unittest.skipIf(AppTest is None, "streamlit kurulu degil")
class UiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.out = os.path.join(cls.tmp, "out")
        cls.session = make_session(os.path.join(cls.out, "ornek"),
                                   lambda t: dict(trunk=35, neck_raw=45, upper_arm=70, lower_arm=30, wrist=10),
                                   duration=6, fps=10, inputs={"muscle_use": 1})
        os.environ["ERGO_OUT"] = cls.out
        os.environ["ERGO_UPLOADS"] = os.path.join(cls.tmp, "uploads")

    @classmethod
    def tearDownClass(cls):
        os.environ.pop("ERGO_OUT", None)
        os.environ.pop("ERGO_UPLOADS", None)
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def app(self, page, **state):
        at = AppTest.from_file(APP, default_timeout=60)
        for k, v in state.items():
            at.session_state[k] = v
        at.run()
        at.sidebar.button_group(key="page").set_value(page).run()
        self.assertFalse(at.exception, [e.value for e in at.exception])
        return at

    def test_only_two_pages(self):
        at = self.app("Video Analizi")
        self.assertEqual(list(at.sidebar.button_group(key="page").options), PAGES)

    def test_every_page_renders_with_three_task_questions(self):
        for page in PAGES:
            with self.subTest(page=page):
                at = self.app(page)
                self.assertTrue(at.header)
                self.assertEqual(len(at.selectbox), 3)

    def test_start_disabled_without_video(self):
        at = self.app("Video Analizi")
        btn = [b for b in at.button if b.label == "Analizi başlat"][0]
        self.assertTrue(btn.disabled)

    def test_result_view_treats_rula_and_reba_equally(self):
        at = self.app("Video Analizi", video_last=self.session)
        labels = [m.label for m in at.metric]
        self.assertEqual(labels, ["RULA ortalaması", "REBA ortalaması", "En çok zorlanan"])
        levels = " ".join(str(h.proto.body) for h in at.get("html"))
        self.assertIn("<strong>RULA</strong>", levels)
        self.assertIn("<strong>REBA</strong>", levels)
        # darbogaz + RULA + REBA grafikleri sekmesiz, ayni ekranda
        self.assertEqual(len(at.get("vega_lite_chart")), 3)
        self.assertEqual(len(at.tabs), 0)

    def test_result_waits_for_stopped_run_to_finish_writing(self):
        # Durdur: Streamlit yeni betigi, eskisi summary.json'u yazmadan baslatir
        import threading
        folder = os.path.join(self.out, "gec_yazilan")
        done = threading.Event()

        def finish_late():
            shutil.copytree(self.session, folder)
            done.set()
        timer = threading.Timer(1.0, finish_late)
        at = AppTest.from_file(APP, default_timeout=60)
        at.session_state["video_last"] = folder
        at.session_state["run_done"] = done
        timer.start()
        at.run()
        timer.join()
        self.assertFalse(at.exception)
        self.assertEqual(len(at.metric), 3)

    def test_controls_live_in_sidebar(self):
        for page in PAGES:
            with self.subTest(page=page):
                at = self.app(page)
                self.assertEqual(len(at.sidebar.selectbox), 3)
                self.assertIn("Analizi başlat", [b.label for b in at.sidebar.button])


if __name__ == "__main__":
    unittest.main()
