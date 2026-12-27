# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "mcp>=2.4,<3",
#   "yt-dlp[default,curl-cffi,deno]", "imageio-ffmpeg", "segno", "pillow>=12", "pillow-heif", "pypdfium2",
# ]
# ///
"""The helper as an AI agent sees it. Like test_helper.py, it touches no real video site.

    uv run --script tests/test_agent.py
"""

import functools
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import tomllib
import unittest
import zipfile
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

TEMP = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
ROOT = Path(TEMP.name).resolve()
TOP = Path(__file__).resolve().parent.parent
os.environ["HOLY_FOLDER"] = str(ROOT / "saved")
os.environ.pop("HOLY_SIGNIN", None)
sys.path.insert(0, str(TOP / "helper"))
import agent  # noqa: E402
import convert  # noqa: E402
import helper  # noqa: E402
from mcp import Client, StdioServerParameters  # noqa: E402
from PIL import Image  # noqa: E402


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def copyfile(self, source, output):
        try:
            super().copyfile(source, output)
        except (BrokenPipeError, ConnectionResetError):
            pass


def clip(name, seconds, size="320x180"):
    subprocess.run([convert.FFMPEG, "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                    f"testsrc2=size={size}:rate=24:duration={seconds}", "-f", "lavfi", "-i", f"sine=duration={seconds}",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac",
                    str(ROOT / name)], check=True)


class Test(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        clip("clip.mp4", 3)
        clip("slow.mp4", 40, "1920x1080")
        Image.new("RGB", (400, 200), "red").save(ROOT / "a.png")
        Image.new("RGB", (400, 200), "blue").save(ROOT / "b.png")
        server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(ROOT)))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        cls.site = f"http://127.0.0.1:{server.server_address[1]}"

    async def ask(self, tool, client=None, **arguments):
        if client:
            return await client.call_tool(tool, arguments)
        async with Client(agent.server) as client:
            return await client.call_tool(tool, arguments)

    async def works(self, tool, **arguments):
        result = await self.ask(tool, **arguments)
        self.assertFalse(result.is_error, result.content)
        return result.structured_content

    async def refuses(self, words, tool, **arguments):
        result = await self.ask(tool, **arguments)
        self.assertTrue(result.is_error)
        self.assertIn(words, result.content[0].text)

    async def test_look(self):
        about = await self.works("look_at_link", url=f"{self.site}/clip.mp4")
        self.assertEqual(about["title"], "clip")

    async def test_save_as_video_sound_and_a_piece(self):
        for more, seconds in (({}, 3), ({"format": "mp3"}, 3), ({"start": "1", "end": "0:02"}, 1)):
            with self.subTest(more):
                made = await self.works("save_link", url=f"{self.site}/clip.mp4", **more)
                self.assertEqual(made["state"], "done")
                path = Path(made["path"])
                self.assertEqual((path.parent, path.suffix), (ROOT / "saved", f".{more.get('format', 'mp4')}"))
                self.assertAlmostEqual(convert.inspect(path)["seconds"], seconds, delta=0.3)

    async def test_convert_keeps_the_originals(self):
        files = [str(ROOT / name) for name in ("a.png", "b.png")]
        before = [Path(f).read_bytes() for f in files]
        pdf = await self.works("convert_files", paths=files, format="pdf")
        self.assertTrue(convert.is_pdf(pdf["path"]))
        packed = await self.works("convert_files", paths=files, format="zip")
        self.assertEqual(zipfile.ZipFile(packed["path"]).namelist(), ["a.png", "b.png"])
        folder = await self.works("convert_files", paths=[packed["path"]], format="unzip")
        self.assertEqual(sorted(p.name for p in Path(folder["path"]).iterdir()), ["a.png", "b.png"])
        small = await self.works("convert_files", paths=files[:1], format="jpg", quality="50")
        self.assertEqual(Image.open(small["path"]).size, (200, 100))
        helper.Files.clear()
        self.assertEqual([Path(f).read_bytes() for f in files], before)
        self.assertFalse(helper.Files.known)

    async def test_refusals_say_what_to_do(self):
        clip_, picture = str(ROOT / "clip.mp4"), str(ROOT / "a.png")
        await self.refuses("isn't a link", "save_link", url="file:///etc/passwd")
        await self.refuses("Choose one of", "save_link", url=f"{self.site}/clip.mp4", quality="320")
        await self.refuses("Input should be", "save_link", url=f"{self.site}/clip.mp4", format="exe")
        await self.refuses("end after it starts", "convert_files", paths=[clip_], format="mp4", start="2", end="1")
        await self.refuses("no file at", "convert_files", paths=[str(ROOT / "nope.mp4")], format="mp3")
        await self.refuses("no file at", "convert_files", paths=[str(ROOT)], format="zip")
        await self.refuses("full path", "convert_files", paths=["clip.mp4"], format="mp3")
        await self.refuses("can't become mp3", "convert_files", paths=[picture], format="mp3")
        await self.refuses("No job", "check_job", id="nope")

    async def test_a_long_job_answers_early_and_can_be_checked_or_stopped(self):
        patience, agent.PATIENCE = agent.PATIENCE, 0.3
        try:
            async with Client(agent.server) as client:
                first = (await self.ask("convert_files", client, paths=[str(ROOT / "slow.mp4")], format="webm")).structured_content
                self.assertEqual((first["state"], first["path"]), ("converting", None))
                again = (await self.ask("check_job", client, id=first["id"])).structured_content
                self.assertEqual(again["id"], first["id"])
                agent.PATIENCE = 20
                stopped = (await self.ask("stop_job", client, id=first["id"])).structured_content
                self.assertEqual((stopped["state"], stopped["path"]), ("stopped", None))
        finally:
            agent.PATIENCE = patience

    async def test_progress_only_rises(self):
        seen = []

        async def note(progress, total, message):
            seen.append(progress)

        async with Client(agent.server) as client:
            await client.call_tool("save_link", {"url": f"{self.site}/slow.mp4", "format": "gif"}, progress_callback=note)
        self.assertTrue(seen)
        self.assertEqual(seen, sorted(set(seen)))

    async def test_only_the_person_can_allow_a_sign_in(self):
        async with Client(agent.server) as client:
            tools = (await client.list_tools()).tools
        self.assertEqual({t.name for t in tools},
                         {"look_at_link", "save_link", "convert_files", "check_job", "stop_job"})
        self.assertNotIn("signin", json.dumps([t.input_schema for t in tools]))
        self.assertIn("HOLY_SIGNIN", agent.advice(convert.Problem("X only shows this to people who are signed in.", "signin")))

    async def test_as_an_app_starts_it(self):
        """Its own process, talking over stdin and stdout, with ffmpeg and yt-dlp running inside."""
        started = StdioServerParameters(command=sys.executable, args=[str(TOP / "helper" / "agent.py")], env=dict(os.environ))
        async with Client(started) as client:
            for _ in range(2):
                made = await client.call_tool("save_link", {"url": f"{self.site}/clip.mp4", "format": "m4a"})
                self.assertEqual(made.structured_content["state"], "done")

    def test_both_lists_of_needs_agree(self):
        listed = tomllib.loads((TOP / "pyproject.toml").read_text())["project"]["dependencies"]
        script = re.search(r"# dependencies = \[(.*?)# \]", (TOP / "helper" / "helper.py").read_text(), re.S)[1]
        self.assertEqual(set(listed) - set(re.findall(r'"([^"]+)"', script)), {"mcp>=2.4,<3"})


def tearDownModule():
    helper.Files.clear()


if __name__ == "__main__":
    unittest.main(verbosity=2)
