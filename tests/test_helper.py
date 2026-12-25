# /// script
# requires-python = ">=3.10"
# dependencies = ["yt-dlp[default,curl-cffi,deno]", "imageio-ffmpeg", "segno"]
# ///
"""Runs without touching any real video site: it makes its own clip and serves it locally.

    uv run --script tests/test_helper.py
"""

import functools
import http.client
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

TEMP = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
ROOT = Path(TEMP.name)
os.environ["HOLY_FOLDER"] = str(ROOT / "saved")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "helper"))
import helper  # noqa: E402


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def copyfile(self, source, output):
        try:
            super().copyfile(source, output)
        except (BrokenPipeError, ConnectionResetError):
            pass  # yt-dlp peeks at the start of a file, then hangs up


def serve(handler):
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server.server_address[1]


def clip(name, *arguments):
    subprocess.run([helper.FFMPEG, "-loglevel", "error", "-y", *arguments, str(ROOT / name)], check=True)


class Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        picture = ["-f", "lavfi", "-i", "testsrc2=size=640x360:rate=24:duration=2"]
        sound = ["-f", "lavfi", "-i", "sine=duration=2"]
        clip("clip.mp4", *picture, *sound, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac")
        clip("vp9.webm", *picture, *sound, "-c:v", "libvpx-vp9", "-deadline", "realtime", "-c:a", "libopus")
        clip("silent.mp4", *picture, "-c:v", "libx264", "-pix_fmt", "yuv420p")
        clip("long.mp4", "-f", "lavfi", "-i", "testsrc2=size=320x180:rate=12:duration=40", "-c:v", "libx264", "-pix_fmt", "yuv420p")
        cls.media = serve(functools.partial(Quiet, directory=str(ROOT)))
        cls.port = serve(helper.Handler)

    def call(self, method, path, body=None, **headers):
        home = f"localhost:{self.port}"
        sent = {"Host": home, "Origin": f"http://{home}", "Content-Type": "application/json"}
        sent.update({k.replace("_", "-"): v for k, v in headers.items()})
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        connection.request(method, path, json.dumps(body) if body is not None else None,
                           {k: v for k, v in sent.items() if v is not None})
        reply = connection.getresponse()
        data = reply.read()
        return reply.status, json.loads(data) if "json" in reply.headers["Content-Type"] else data

    def save(self, name, fmt, quality="best"):
        status, job = self.call("POST", "/api/jobs", {
            "url": f"http://127.0.0.1:{self.media}/{name}", "format": fmt, "quality": quality})
        self.assertEqual(status, 200, job)
        for _ in range(600):
            job = self.call("GET", f"/api/jobs/{job['id']}")[1]
            if job["state"] not in ("downloading", "converting"):
                return job
            time.sleep(0.1)
        self.fail("took too long")

    def test_every_format(self):
        expected = {
            "mp4": ("h264", "aac"), "mov": ("h264", "aac"), "mkv": ("h264", "aac"), "webm": ("vp9", "opus"),
            "avi": ("mpeg4", "mp3"), "gif": ("gif", None), "mp3": (None, "mp3"), "m4a": (None, "aac"),
            "wav": (None, "pcm_s16le"), "flac": (None, "flac"), "ogg": (None, "vorbis"), "opus": (None, "opus"),
        }
        self.assertEqual(set(expected), set(helper.VIDEO + helper.AUDIO))
        for fmt, codecs in expected.items():
            with self.subTest(fmt):
                job = self.save("clip.mp4", fmt)
                self.assertEqual(job["state"], "done", job["note"])
                has = helper.inspect(helper.FOLDER / job["file"])
                self.assertEqual((has["video"], has["audio"]), codecs)
                if has["seconds"]:
                    self.assertAlmostEqual(has["seconds"], 2, delta=0.3)

    def test_vp9_becomes_an_mp4_that_plays_everywhere(self):
        job = self.save("vp9.webm", "mp4")
        self.assertEqual(job["state"], "done", job["note"])
        has = helper.inspect(helper.FOLDER / job["file"])
        self.assertEqual((has["video"], has["audio"]), ("h264", "aac"))

    def test_silent_video(self):
        self.assertEqual(self.save("silent.mp4", "mp4")["state"], "done")
        job = self.save("silent.mp4", "mp3")
        self.assertEqual((job["state"], job["note"]), ("failed", "This video has no sound to save."))

    def test_long_gif_is_cut_and_says_so(self):
        job = self.save("long.mp4", "gif")
        self.assertEqual(job["state"], "done", job["note"])
        self.assertIn("30 seconds", job["note"])
        self.assertAlmostEqual(helper.inspect(helper.FOLDER / job["file"])["seconds"], 30, delta=0.5)

    def test_never_overwrites(self):
        self.assertNotEqual(self.save("clip.mp4", "flac")["file"], self.save("clip.mp4", "flac")["file"])

    def test_missing_video(self):
        job = self.save("nothing.mp4", "mp4")
        self.assertEqual(job["state"], "failed")
        self.assertTrue(job["note"])

    def test_other_websites_are_refused(self):
        body = {"url": "https://example.com/a", "format": "mp4", "quality": "best"}
        for headers in ({"Origin": "https://evil.example"}, {"Origin": None}, {"Origin": "null"},
                        {"Host": "evil.example"}, {"Host": f"evil.example:{self.port}"},
                        {"Sec_Fetch_Site": "cross-site"}):
            with self.subTest(headers):
                self.assertEqual(self.call("POST", "/api/jobs", body, **headers)[0], 403)
        self.assertEqual(self.call("GET", "/api/status", Origin="https://evil.example")[0], 403)
        self.assertEqual(self.call("GET", "/", Host="evil.example")[0], 403)

    def test_bad_requests(self):
        good = "https://example.com/a"
        for body in ({"url": "file:///etc/passwd", "format": "mp4"}, {"url": "hello", "format": "mp4"},
                     {"url": good, "format": "exe"}, {"url": good, "format": "mp4", "quality": "9000"},
                     {"url": good, "format": "mp4", "signin": "chrome:/tmp"}):
            with self.subTest(body):
                self.assertEqual(self.call("POST", "/api/jobs", body)[0], 422)

    def test_phone_needs_the_key(self):
        address = helper.local_address
        helper.local_address = lambda: "127.0.0.1"
        helper.PORT = 0 - 1  # PORT + 1 is 0: any free port
        try:
            opened = self.call("POST", "/api/phone", {})[1]
            self.assertTrue(opened["code"].startswith("data:image/svg+xml"))
            port, key = helper.Phone.server.server_address[1], helper.Phone.server.key
            home = f"127.0.0.1:{port}"

            def phone(method, path, body=None, cookie=None, origin=f"http://{home}"):
                connection = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
                sent = {"Host": home, "Origin": origin, "Content-Type": "application/json"}
                if cookie:
                    sent["Cookie"] = f"holy={cookie}"
                connection.request(method, path, json.dumps(body) if body is not None else None, sent)
                reply = connection.getresponse()
                return reply.status, reply.read(), reply.headers

            for cookie in (None, "wrong", key[:-1]):
                self.assertEqual(phone("GET", "/", cookie=cookie)[0], 403)
                self.assertEqual(phone("GET", "/api/status", cookie=cookie)[0], 403)
            self.assertEqual(phone("GET", "/?key=wrong")[0], 403)
            status, _, headers = phone("GET", f"/?key={key}")
            self.assertEqual((status, headers["Location"]), (303, "/"))
            self.assertIn(key, headers["Set-Cookie"])
            self.assertEqual(phone("GET", "/", cookie=key)[0], 200)
            self.assertEqual(phone("POST", "/api/phone/off", {}, key, "https://evil.example")[0], 403)
            for path, body in (("/api/phone/off", {}), ("/api/jobs/abc/show", {}),
                               ("/api/look", {"url": "https://example.com/a", "signin": "chrome"})):
                self.assertEqual(phone("POST", path, body, key)[0], 422)

            job = self.save("clip.mp4", "mp3")
            status, data, headers = phone("GET", f"/api/jobs/{job['id']}/file", cookie=key)
            self.assertEqual((status, data), (200, (helper.FOLDER / job["file"]).read_bytes()))
            self.assertIn("attachment", headers["Content-Disposition"])
            self.assertEqual(phone("GET", f"/api/jobs/{job['id']}/file")[0], 403)

            self.call("POST", "/api/phone/off", {})
            self.assertIsNone(helper.Phone.server)
        finally:
            helper.local_address = address

    def test_page_is_served_and_nothing_else(self):
        self.assertIn(b"Holy Video Downloader", self.call("GET", "/")[1])
        for path in ("/../helper/helper.py", "/%2e%2e/helper/helper.py", "/nope"):
            self.assertEqual(self.call("GET", path)[0], 404)


if __name__ == "__main__":
    unittest.main(verbosity=2)
