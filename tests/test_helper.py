# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "yt-dlp[default,curl-cffi,deno]", "imageio-ffmpeg", "segno", "pillow>=12", "pillow-heif", "pypdfium2",
# ]
# ///
"""Runs without touching any real video site: it makes its own clip and serves it locally.

    uv run --script tests/test_helper.py
"""

import functools
import http.client
import io
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import unittest
import zipfile
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote

TEMP = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
ROOT = Path(TEMP.name)
os.environ["HOLY_FOLDER"] = str(ROOT / "saved")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "helper"))
import convert  # noqa: E402
import helper  # noqa: E402
from PIL import Image  # noqa: E402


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
    subprocess.run([convert.FFMPEG, "-loglevel", "error", "-y", *arguments, str(ROOT / name)], check=True)


class Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        picture = ["-f", "lavfi", "-i", "testsrc2=size=640x360:rate=24:duration=2"]
        sound = ["-f", "lavfi", "-i", "sine=duration=2"]
        clip("clip.mp4", *picture, *sound, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac")
        clip("vp9.webm", *picture, *sound, "-c:v", "libvpx-vp9", "-deadline", "realtime", "-c:a", "libopus")
        clip("silent.mp4", *picture, "-c:v", "libx264", "-pix_fmt", "yuv420p")
        clip("long.mp4", "-f", "lavfi", "-i", "testsrc2=size=320x180:rate=12:duration=40", "-c:v", "libx264", "-pix_fmt", "yuv420p")
        clip("tall.mov", "-f", "lavfi", "-i", "testsrc2=size=360x640:rate=24:duration=6", "-f", "lavfi", "-i", "sine=duration=6",
             "-c:v", "libx264", "-b:v", "4M", "-pix_fmt", "yuv420p", "-c:a", "aac")
        noise = Image.effect_noise((1200, 800), 90).convert("RGB")
        noise.save(ROOT / "photo.heic")
        noise.save(ROOT / "photo.png")
        turned = Image.new("RGB", (400, 200), "red").getexif()
        turned[0x0112] = 6  # "hold the camera upright"
        Image.new("RGB", (400, 200), "red").save(ROOT / "sideways.jpg", exif=turned)
        Image.new("RGBA", (300, 200), (0, 0, 0, 0)).save(ROOT / "clear.png")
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
        return self.finish({"url": f"http://127.0.0.1:{self.media}/{name}", "format": fmt, "quality": quality})

    def give(self, name, data=None):
        """Hand a file to the helper, as the page does."""
        data = (ROOT / name).read_bytes() if data is None else data
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        home = f"localhost:{self.port}"
        connection.request("POST", f"/api/files?name={quote(name)}", data, {
            "Host": home, "Origin": f"http://{home}", "Content-Type": "application/octet-stream"})
        reply = connection.getresponse()
        about = json.loads(reply.read())
        self.assertEqual(reply.status, 200, about)
        return about

    def turn(self, files, fmt, quality="same", **more):
        ids = [self.give(f)["id"] for f in ([files] if isinstance(files, str) else files)]
        return self.finish({"files": ids, "format": fmt, "quality": quality, **more})

    def made(self, job):
        self.assertEqual(job["state"], "done", job["note"])
        return helper.FOLDER / job["file"]

    def finish(self, body):
        status, job = self.call("POST", "/api/jobs", body)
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
        self.assertEqual(set(expected), set(convert.VIDEO + convert.AUDIO))
        for fmt, codecs in expected.items():
            with self.subTest(fmt):
                job = self.save("clip.mp4", fmt)
                self.assertEqual(job["state"], "done", job["note"])
                has = convert.inspect(helper.FOLDER / job["file"])
                self.assertEqual((has["video"], has["audio"]), codecs)
                if has["seconds"]:
                    self.assertAlmostEqual(has["seconds"], 2, delta=0.3)

    def test_vp9_becomes_an_mp4_that_plays_everywhere(self):
        job = self.save("vp9.webm", "mp4")
        self.assertEqual(job["state"], "done", job["note"])
        has = convert.inspect(helper.FOLDER / job["file"])
        self.assertEqual((has["video"], has["audio"]), ("h264", "aac"))

    def test_silent_video(self):
        self.assertEqual(self.save("silent.mp4", "mp4")["state"], "done")
        job = self.save("silent.mp4", "mp3")
        self.assertEqual((job["state"], job["note"]), ("failed", "This video has no sound to save."))

    def test_long_gif_is_cut_and_says_so(self):
        job = self.save("long.mp4", "gif")
        self.assertEqual(job["state"], "done", job["note"])
        self.assertIn("30 seconds", job["note"])
        self.assertAlmostEqual(convert.inspect(helper.FOLDER / job["file"])["seconds"], 30, delta=0.5)

    def test_a_link_keeps_the_picture_as_it_came(self):
        has = convert.inspect(self.made(self.save("clip.mp4", "mp4", "1080")))
        self.assertEqual((has["width"], has["height"]), (640, 360))

    def test_what_is_offered(self):
        for name, kind, offers in (
            ("clip.mp4", "video", ["video", "audio", "image", "zip"]), ("silent.mp4", "video", ["video", "image", "zip"]),
            ("photo.heic", "image", ["image", "zip"]),
        ):
            about = self.give(name)
            self.assertEqual((about["kind"], about["offers"]), (kind, offers))
            self.assertTrue(about["picture"].startswith("data:image/jpeg"))
        self.assertEqual(self.give("notes.txt", b"hello")["offers"], ["zip"])

    def test_every_picture_format(self):
        self.assertEqual(self.give("sideways.jpg")["width"], 200)
        for source in ("photo.heic", "photo.png", "clear.png", "sideways.jpg"):
            for fmt in convert.IMAGE:
                with self.subTest(source=source, fmt=fmt):
                    path = self.made(self.turn(source, fmt))
                    if fmt == "pdf":
                        self.assertEqual(len(list(convert.pdf_pages(path))), 1)
                        continue
                    with Image.open(path) as image:
                        image.load()
                        wanted = {"jpg": "JPEG"}.get(fmt, fmt.upper())
                        self.assertEqual(image.format, wanted)
                        if source == "sideways.jpg" and fmt != "ico":
                            self.assertEqual(image.size, (200, 400))
                        if source == "clear.png" and fmt == "jpg":
                            self.assertGreater(min(image.convert("RGB").getpixel((5, 5))), 250)

    def test_picture_sizes(self):
        for quality, size in (("50", (600, 400)), ("200", (2400, 1600))):
            job = self.turn("photo.png", "webp", quality)
            with Image.open(self.made(job)) as image:
                self.assertEqual(image.size, size)
            self.assertEqual("larger" in job["note"], quality == "200")

    def test_picture_fits_a_limit(self):
        for fmt in ("jpg", "webp", "avif"):
            out = ROOT / f"fit.{fmt}"
            convert.save_image(convert.open_image(ROOT / "photo.png"), out, fmt, 60_000)
            self.assertLessEqual(out.stat().st_size, 60_000)
            Image.open(out).load()

    def test_pictures_and_pdf(self):
        pdf = self.made(self.turn(["photo.heic", "clear.png", "sideways.jpg"], "pdf"))
        self.assertEqual(pdf.name, "3 pictures.pdf")
        job = self.finish({"files": [self.give("three.pdf", pdf.read_bytes())["id"]], "format": "png", "quality": "same"})
        folder = self.made(job)
        self.assertEqual(sorted(f.name for f in folder.iterdir()), ["three 1.png", "three 2.png", "three 3.png"])
        with Image.open(self.made(self.turn("clip.mp4", "jpg"))) as still:
            self.assertEqual(still.size, (640, 360))

    def test_video_sizes(self):
        for source, quality, size in (("clip.mp4", "720", (1280, 720)), ("tall.mov", "480", (480, 854)), ("tall.mov", "same", (360, 640))):
            for fmt in ("mp4", "webm") if quality == "480" else ("mp4",):
                with self.subTest(source=source, fmt=fmt):
                    job = self.turn(source, fmt, quality)
                    has = convert.inspect(self.made(job))
                    self.assertEqual((has["width"], has["height"]), size)
                    self.assertEqual("larger" in job["note"], quality != "same")

    def test_cutting(self):
        for fmt in ("mp4", "webm", "gif", "mp3", "wav"):
            with self.subTest(fmt):
                has = convert.inspect(self.made(self.turn("tall.mov", fmt, start="0:01.5", end="4")))
                self.assertAlmostEqual(has["seconds"], 2.5, delta=0.25)
        self.assertEqual(self.turn("tall.mov", "mp4", start="9")["state"], "failed")
        for start, end in (("5", "2"), ("abc", None)):
            body = {"files": [self.give("tall.mov")["id"]], "format": "mp4", "quality": "same", "start": start, "end": end}
            self.assertEqual(self.call("POST", "/api/jobs", body)[0], 422)

    def test_media_fits_a_limit(self):
        hooks = {"on_progress": lambda _: None, "on_process": lambda _: None, "stopped": lambda: False}
        for fmt, limit in (("mp4", 400_000), ("webm", 400_000), ("avi", 700_000), ("mp3", 40_000)):
            with self.subTest(fmt):
                out = ROOT / f"small.{fmt}"
                convert.make_media(ROOT / "tall.mov", out, fmt, "same", limit=limit, **hooks)
                self.assertLessEqual(out.stat().st_size, limit)
                self.assertAlmostEqual(convert.inspect(out)["seconds"], 6, delta=0.3)
        with self.assertRaisesRegex(convert.Problem, "too long to fit"):
            convert.make_media(ROOT / "tall.mov", ROOT / "tiny.mp4", "mp4", "same", limit=20_000, **hooks)

    def test_several_files(self):
        folder = self.made(self.turn(["clip.mp4", "clip.mp4", "tall.mov"], "mp3"))
        self.assertEqual(sorted(f.name for f in folder.iterdir()), ["clip (2).mp3", "clip.mp3", "tall.mp3"])

    def test_zip_and_unzip(self):
        packed = self.made(self.turn(["clip.mp4", "photo.png", "photo.png"], "pack"))
        with zipfile.ZipFile(packed) as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(archive.namelist(), ["clip.mp4", "photo.png", "photo (2).png"])
        about = self.give("things.zip", packed.read_bytes())
        self.assertIn("unzip", about["offers"])
        folder = self.made(self.finish({"files": [about["id"]], "format": "unpack", "quality": "same"}))
        self.assertEqual((folder / "clip.mp4").read_bytes(), (ROOT / "clip.mp4").read_bytes())

    def test_unsafe_archives_stay_inside(self):
        bad = io.BytesIO()
        with zipfile.ZipFile(bad, "w") as archive:
            archive.writestr("../../escaped.txt", "no")
            archive.writestr("/escaped.txt", "no")
        self.finish({"files": [self.give("bad.zip", bad.getvalue())["id"]], "format": "unpack", "quality": "same"})
        for kind, link in ((tarfile.SYMTYPE, "/etc"), (None, None)):
            bad = io.BytesIO()
            with tarfile.open(fileobj=bad, mode="w") as archive:
                item = tarfile.TarInfo("link" if kind else "../../escaped.txt")
                if kind:
                    item.type, item.linkname = kind, link
                archive.addfile(item, io.BytesIO(b""))
            job = self.finish({"files": [self.give("bad.tar", bad.getvalue())["id"]], "format": "unpack", "quality": "same"})
            self.assertEqual(job["state"], "failed")
        self.assertEqual(list(ROOT.rglob("escaped.txt")), [p for p in ROOT.rglob("escaped.txt") if helper.FOLDER in p.parents])
        self.assertFalse((helper.FOLDER / "escaped.txt").exists() or (ROOT.parent / "escaped.txt").exists())

    def test_files_are_let_go(self):
        about = self.give("clip.mp4")
        path = helper.Files.known[about["id"]]["path"]
        self.assertTrue(path.exists())
        self.call("POST", "/api/files/forget", {"ids": [about["id"]]})
        self.assertFalse(path.exists())
        self.assertEqual(self.call("POST", "/api/jobs", {"files": [about["id"]], "format": "mp3"})[0], 422)

    def test_broken_files(self):
        self.assertEqual(self.give("broken.mp4", b"not a video")["offers"], ["zip"])
        job = self.finish({"files": [self.give("broken.mp4", b"not a video")["id"]], "format": "mp4", "quality": "same"})
        self.assertEqual(job["state"], "failed")
        job = self.finish({"files": [self.give("broken.png", b"not a picture")["id"]], "format": "jpg", "quality": "same"})
        self.assertEqual((job["state"], job["note"]), ("failed", "This picture couldn't be read."))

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

    def test_only_our_extension_gets_in(self):
        body = {"url": f"http://127.0.0.1:{self.media}/clip.mp4", "format": "mp3", "quality": "best"}
        for origin in (helper.EXTENSION, "moz-extension://0f1e"):
            self.assertEqual(self.call("POST", "/api/jobs", body, Origin=origin, Sec_Fetch_Site="none")[0], 200)
            for path in ("/api/phone", "/api/files/forget", "/api/look"):
                self.assertEqual(self.call("POST", path, {}, Origin=origin)[0], 403)
            self.assertEqual(self.call("POST", "/api/jobs", body | {"signin": "chrome"}, Origin=origin)[0], 422)
        self.assertEqual(self.call("POST", "/api/jobs", body, Origin="chrome-extension://" + "a" * 32)[0], 403)

    def test_what_starts_it_by_itself(self):
        import autostart
        self.assertIn(str(autostart.HELPER), autostart.shell_line())
        self.assertIn("--upgrade", autostart.shell_line())
        self.assertIn("--no-open", autostart.windows_script())

    def test_page_is_served_and_nothing_else(self):
        self.assertIn(b"Holy Video Downloader", self.call("GET", "/")[1])
        for path in ("/../helper/helper.py", "/%2e%2e/helper/helper.py", "/nope"):
            self.assertEqual(self.call("GET", path)[0], 404)


def tearDownModule():
    helper.Files.clear()


if __name__ == "__main__":
    unittest.main(verbosity=2)
