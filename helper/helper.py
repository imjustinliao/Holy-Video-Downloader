# /// script
# requires-python = ">=3.10"
# dependencies = ["yt-dlp[default,curl-cffi,deno]", "imageio-ffmpeg", "segno"]
# ///
"""Holy Video Downloader: the helper.

Runs on your own computer. It serves the page at http://localhost:4873 and does
the downloading (yt-dlp) and the converting (ffmpeg). Nothing is sent to a
server of ours, because there isn't one.
"""

import base64
import hmac
import json
import mimetypes
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import uuid
import webbrowser
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

import imageio_ffmpeg
import segno
import yt_dlp
from yt_dlp.utils import DownloadCancelled, sanitize_filename

PORT = int(os.environ.get("HOLY_PORT", "4873"))
FOLDER = Path(os.environ.get("HOLY_FOLDER", Path.home() / "Downloads"))
SITE = Path(__file__).resolve().parent.parent / "site"
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()

VIDEO = ("mp4", "mov", "mkv", "webm", "avi", "gif")
AUDIO = ("mp3", "m4a", "wav", "flac", "ogg", "opus")
VIDEO_QUALITY = ("best", "1080", "720", "480")
AUDIO_QUALITY = ("best", "320", "192", "128")
BROWSERS = ("chrome", "safari", "firefox", "edge", "brave")
GIF_SECONDS = 30


class Problem(Exception):
    """Something the person can read and act on."""

    def __init__(self, message, code="failed"):
        super().__init__(message)
        self.code = code


# ---------------------------------------------------------------- yt-dlp

def explain(error, site=""):
    """Turn a yt-dlp error into one plain sentence."""
    text = re.sub(r"\x1b\[[0-9;]*m", "", str(error))
    low = text.lower()
    site = site or "This site"
    if "drm" in low:
        return Problem("This video is copy-protected, so it can't be saved.")
    if "unsupported url" in low:
        return Problem("There is no video this tool can read at that link.")
    if any(s in low for s in ("sign in", "log in", "login", "logged-in", "cookies", "private video", "nsfw")):
        return Problem(f"{site} only shows this to people who are signed in.", "signin")
    if any(s in low for s in ("no video formats", "no video could be found", "there is no video")):
        return Problem("There is no video in this post.")
    if "requested format is not available" in low:
        return Problem("This post has no file of that kind. Try another format.")
    if any(s in low for s in ("unavailable", "removed", "does not exist", "404")):
        return Problem("This video is gone, or it isn't available in your country.")
    if any(s in low for s in ("getaddrinfo", "resolve", "timed out", "connection")):
        return Problem("The site didn't answer. Check the link and your connection.")
    if "http error 5" in low:
        return Problem("The site has a problem with this video. Try again later.")
    if "http error 4" in low:
        return Problem("The site refused this request. Wait a while, then try again.")
    text = re.sub(r"^ERROR:\s*(\[[^\]]+\]\s*)?", "", text).split("; please report")[0]
    return Problem(text.strip()[:200] or "The download failed.")


def site_name(url):
    host = (urlsplit(url).hostname or "").lower()
    names = {"youtu": "YouTube", "instagram": "Instagram", "tiktok": "TikTok", "twitter": "X",
             "reddit": "Reddit", "redd.it": "Reddit", "vimeo": "Vimeo", "facebook": "Facebook",
             "fb.watch": "Facebook", "twitch": "Twitch", "soundcloud": "SoundCloud"}
    if host in ("x.com", "www.x.com", "mobile.x.com"):
        return "X"
    return next((n for key, n in names.items() if key in host), host.removeprefix("www."))


def base_options(signin=None):
    options = {
        "quiet": True, "no_warnings": True, "noprogress": True, "noplaylist": True,
        "playlist_items": "1", "ffmpeg_location": FFMPEG, "socket_timeout": 20,
        "retries": 5, "fragment_retries": 5, "concurrent_fragment_downloads": 4,
    }
    deno = shutil.which("deno", path=os.path.dirname(sys.executable)) or shutil.which("deno")
    if deno:
        options["js_runtimes"] = {"deno": {"path": deno}}
    if signin:
        options["cookiesfrombrowser"] = (signin,)
    return options


def first_entry(info):
    if info and info.get("_type") == "playlist":
        entries = [e for e in info.get("entries") or [] if e]
        if not entries:
            raise Problem("There is no video in this post.")
        return first_entry(entries[0])
    return info


def look(url, signin=None):
    """Read what is behind a link without downloading it."""
    with yt_dlp.YoutubeDL(base_options(signin)) as ydl:
        try:
            info = first_entry(ydl.extract_info(url, download=False))
        except Problem:
            raise
        except Exception as error:
            raise explain(error, site_name(url)) from error
        if info.get("is_live"):
            raise Problem("This is live right now. Try again when it has ended.")
        return {
            "title": info.get("title") or "Untitled",
            "site": site_name(url),
            "seconds": info.get("duration"),
            "picture": picture(ydl, info),
        }


def picture(ydl, info):
    """The thumbnail as a data address, so the page never contacts the site itself."""
    try:
        with ydl.urlopen(info["thumbnail"]) as reply:
            kind = (reply.headers.get("Content-Type") or "").split(";")[0]
            data = reply.read(3_000_001)
        if kind in ("image/jpeg", "image/png", "image/webp") and len(data) <= 3_000_000:
            return f"data:{kind};base64,{base64.b64encode(data).decode()}"
    except Exception:
        pass
    return None


# ---------------------------------------------------------------- ffmpeg

def inspect(path):
    """Codecs and length of a file, read from ffmpeg's own description."""
    text = subprocess.run([FFMPEG, "-hide_banner", "-i", str(path)], capture_output=True,
                          text=True, encoding="utf-8", errors="replace").stderr
    found = {"video": None, "audio": None, "seconds": None}
    for line in text.splitlines():
        stream = re.search(r"Stream #.*?: (Video|Audio): (\w+)", line)
        if stream and "attached pic" not in line:
            kind = stream[1].lower()
            found[kind] = found[kind] or stream[2].lower()
    length = re.search(r"Duration: (\d+):(\d+):([\d.]+)", text)
    if length:
        found["seconds"] = int(length[1]) * 3600 + int(length[2]) * 60 + float(length[3])
    return found


def recipe(fmt, quality, has, software=False):
    """ffmpeg output arguments. Copies a stream whenever the new file can hold it."""
    v, a = has["video"], has["audio"]
    if fmt in AUDIO:
        if not a:
            raise Problem("This video has no sound to save.")
        rate = None if quality == "best" else f"{quality}k"
        codec = {
            "mp3": ["libmp3lame", *(["-b:a", rate] if rate else ["-q:a", "0"])],
            "m4a": ["copy"] if a == "aac" and not rate else ["aac", "-b:a", rate or "256k"],
            "wav": ["pcm_s16le"],
            "flac": ["flac"],
            "ogg": ["copy"] if a == "vorbis" and not rate else ["libvorbis", *(["-b:a", rate] if rate else ["-q:a", "7"])],
            "opus": ["copy"] if a == "opus" and not rate else ["libopus", "-b:a", rate or "192k"],
        }[fmt]
        return ["-map", "0:a:0", "-vn", "-c:a", *codec]
    if not v:
        raise Problem("This link only has sound. Pick an audio format.")
    if fmt == "gif":
        return ["-t", str(GIF_SECONDS), "-an", "-filter_complex",
                "[0:v:0]fps=12,scale='min(480,iw)':-2:flags=lanczos,split[a][b];"
                "[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4"]
    maps = ["-map", "0:v:0", "-map", "0:a:0?"]
    if fmt == "mkv":
        return [*maps, "-c", "copy"]
    if fmt in ("mp4", "mov"):
        if v in ("h264", "hevc"):
            video = ["copy", *(["-tag:v", "hvc1"] if v == "hevc" else [])]
        elif sys.platform == "darwin" and not software:
            video = ["h264_videotoolbox", "-q:v", "65", "-pix_fmt", "yuv420p"]
        else:
            video = ["libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p"]
        audio = ["copy"] if a in ("aac", "mp3") else ["aac", "-b:a", "192k"]
        return [*maps, "-c:v", *video, "-c:a", *audio, "-movflags", "+faststart"]
    if fmt == "webm":
        video = ["copy"] if v in ("vp8", "vp9", "av1") else [
            "libvpx-vp9", "-crf", "32", "-b:v", "0", "-row-mt", "1", "-deadline", "realtime", "-cpu-used", "5"]
        audio = ["copy"] if a in ("opus", "vorbis") else ["libopus", "-b:a", "160k"]
        return [*maps, "-c:v", *video, "-c:a", *audio]
    return [*maps, "-c:v", "mpeg4", "-q:v", "3", "-c:a", "libmp3lame", "-q:a", "2"]  # avi


# ---------------------------------------------------------------- one download

class Job:
    def __init__(self, url, fmt, quality, signin):
        self.id = uuid.uuid4().hex
        self.url, self.fmt, self.quality, self.signin = url, fmt, quality, signin
        self.state, self.percent, self.note, self.code = "downloading", 0, "", ""
        self.file = None
        self.stopped = threading.Event()
        self.process = None
        self.parts = []

    def public(self):
        return {"id": self.id, "state": self.state, "percent": round(self.percent), "note": self.note,
                "code": self.code, "file": self.file.name if self.file else None, "folder": FOLDER.name}

    def stop(self):
        self.stopped.set()
        if self.process:
            self.process.terminate()

    def run(self):
        FOLDER.mkdir(parents=True, exist_ok=True)
        work = Path(tempfile.mkdtemp(prefix="holy-"))
        try:
            source, title = self.fetch(work)
            self.state, self.percent = "converting", 0
            made = self.convert(source, work / f"made.{self.fmt}")
            self.file = self.keep(made, title)
            if self.fmt == "gif" and (inspect(source)["seconds"] or 0) > GIF_SECONDS:
                self.note = f"A GIF keeps the first {GIF_SECONDS} seconds."
            self.percent, self.state = 100, "done"  # last, because the page stops asking here
        except Exception as error:
            if self.stopped.is_set():
                self.state = "stopped"
            else:
                problem = error if isinstance(error, Problem) else explain(error, site_name(self.url))
                self.note, self.code, self.state = str(problem), problem.code, "failed"
        finally:
            shutil.rmtree(work, ignore_errors=True)

    def progress(self, d):
        if self.stopped.is_set():
            raise DownloadCancelled()
        if d["status"] != "downloading":
            return
        name = d.get("filename")
        if name not in self.parts:
            self.parts.append(name)
        total = d.get("total_bytes") or d.get("total_bytes_estimate")
        share = d.get("downloaded_bytes", 0) / total if total else 0
        # Picture and sound often arrive as two files. The picture is most of the wait.
        wanted = len((d.get("info_dict") or {}).get("requested_formats") or []) or self.expected
        if wanted > 1:
            share = 0.9 * share if len(self.parts) == 1 else 0.9 + 0.1 * share
        self.percent = max(self.percent, min(share, 1) * 100)

    def fetch(self, work):
        self.expected = 1
        options = base_options(self.signin)
        options.update(outtmpl=str(work / "source.%(ext)s"), progress_hooks=[self.progress],
                       merge_output_format="mkv")
        if self.fmt in AUDIO:
            options["format"] = "ba/b"
            options["format_sort"] = {"m4a": ["acodec:m4a"], "opus": ["acodec:opus"]}.get(self.fmt, [])
        else:
            options["format"] = "bv*+ba/b"
            size = "480" if self.fmt == "gif" else self.quality
            codecs = {"webm": ["vcodec:vp9", "acodec:opus"], "mkv": []}.get(self.fmt, ["vcodec:h264", "acodec:m4a"])
            options["format_sort"] = ["res" if size == "best" else f"res:{size}", *codecs]
        with yt_dlp.YoutubeDL(options) as ydl:
            info = first_entry(ydl.extract_info(self.url, download=False))
            if info.get("is_live"):
                raise Problem("This is live right now. Try again when it has ended.")
            self.expected = len(info.get("requested_formats") or [1])
            ydl.process_ie_result(info, download=True)
        files = [f for f in work.iterdir() if f.stem == "source" and f.suffix != ".part"]
        if not files:
            raise Problem("The site sent nothing back. Try again in a minute.")
        return max(files, key=lambda f: f.stat().st_size), info.get("title") or "video"

    def convert(self, source, target):
        has = inspect(source)
        arguments = recipe(self.fmt, self.quality, has)
        if not self.ffmpeg(source, target, arguments, has["seconds"]):
            if "h264_videotoolbox" not in arguments:
                raise Problem("The file couldn't be converted. Try another format.")
            if not self.ffmpeg(source, target, recipe(self.fmt, self.quality, has, True), has["seconds"]):
                raise Problem("The file couldn't be converted. Try another format.")
        return target

    def ffmpeg(self, source, target, arguments, seconds):
        if self.stopped.is_set():
            raise DownloadCancelled()
        if self.fmt == "gif":
            seconds = min(seconds or GIF_SECONDS, GIF_SECONDS)
        command = [FFMPEG, "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-i", str(source),
                   *arguments, "-progress", "pipe:1", str(target)]
        self.process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                        text=True, encoding="utf-8", errors="replace")
        with self.process.stdout as lines:
            for line in lines:
                at = re.match(r"out_time_us=(\d+)", line)
                if at and seconds:
                    self.percent = min(99, int(at[1]) / 1e6 / seconds * 100)
        good = self.process.wait() == 0
        self.process = None
        if self.stopped.is_set():
            raise DownloadCancelled()
        return good and target.exists() and target.stat().st_size > 0

    def keep(self, made, title):
        name = sanitize_filename(title).strip(" .") or "video"
        name = name.encode()[:150].decode(errors="ignore").strip()
        target, n = FOLDER / f"{name}.{self.fmt}", 2
        while target.exists():
            target, n = FOLDER / f"{name} ({n}).{self.fmt}", n + 1
        shutil.move(str(made), target)
        return target


JOBS = {}


def show(path):
    """Open the folder with the file selected."""
    if sys.platform == "darwin":
        subprocess.Popen(["open", "-R", str(path)])
    elif os.name == "nt":
        subprocess.Popen(f'explorer /select,"{path}"')
    else:
        subprocess.Popen(["xdg-open", str(path.parent)])


# ---------------------------------------------------------------- phones

class Phone:
    """A second door, for a phone on the same Wi-Fi. Closed until someone opens it.

    It listens on this computer's address on the local network and only lets in a
    browser that has the key from the code on the screen. A new key every time.
    """

    server = None
    lock = threading.Lock()

    @classmethod
    def open(cls):
        with cls.lock:
            if not cls.server:
                try:
                    address = local_address()
                    cls.server = ThreadingHTTPServer((address, PORT + 1), Handler)
                except OSError:
                    raise Problem("This computer isn't on a network a phone can reach.") from None
                cls.server.key = secrets.token_urlsafe(18)
                threading.Thread(target=cls.server.serve_forever, daemon=True).start()
            host, port = cls.server.server_address[:2]
            link = f"http://{host}:{port}/?key={cls.server.key}"
            code = segno.make(link, error="m").svg_data_uri(scale=6, border=2, dark="#1d1d1b", light="#ffffff")
            return {"address": link, "code": code}

    @classmethod
    def close(cls):
        with cls.lock:
            if cls.server:
                cls.server.shutdown()
                cls.server.server_close()
                cls.server = None
        return {}


def local_address():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        probe.connect(("192.0.2.1", 9))  # sends nothing: it only asks which network would be used
        address = probe.getsockname()[0]
    if address.startswith("127."):
        raise OSError("no network")
    return address


# ---------------------------------------------------------------- the page and its requests

def read_request(body):
    url = str(body.get("url") or "").strip()
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise Problem("That isn't a link. Copy it from the address bar or the Share button.", "link")
    signin = body.get("signin") or None
    if signin and signin not in BROWSERS:
        raise Problem("Unknown browser.")
    return url, signin


class Handler(BaseHTTPRequestHandler):
    server_version = "Holy"
    sys_version = ""

    def log_message(self, *_):
        pass

    def allowed(self):
        """Only this computer's own page may talk to the helper.

        The Host check stops a hostile site from pointing its own name at this
        computer. The Origin check stops other sites from sending requests here.
        """
        address, port = self.server.server_address[:2]
        host = self.headers.get("Host", "")
        if host not in ((f"{address}:{port}",) if self.phone else (f"localhost:{port}", f"127.0.0.1:{port}")):
            return False
        if self.phone and not self.has_key():
            return False
        if not self.path.startswith("/api/"):
            return True
        origin = self.headers.get("Origin")
        if self.command == "POST" and origin != f"http://{host}":
            return False
        if origin and origin != f"http://{host}":
            return False
        return self.headers.get("Sec-Fetch-Site", "same-origin") in ("same-origin", "none")

    @property
    def phone(self):
        """True when the request came in through the phone's door."""
        return getattr(self.server, "key", None)

    def has_key(self):
        try:
            cookie = SimpleCookie(self.headers.get("Cookie", "")).get("holy")
        except CookieError:
            return False
        return bool(cookie) and hmac.compare_digest(cookie.value.encode(), self.phone.encode())

    def let_in(self):
        """Swap the key in the scanned link for a cookie, so it doesn't stay in the address."""
        given = parse_qs(urlsplit(self.path).query).get("key", [""])[0]
        if not self.phone or not hmac.compare_digest(given.encode(), self.phone.encode()):
            return False
        self.send_response(303)
        self.send_header("Location", "/")
        self.send_header("Set-Cookie", f"holy={self.phone}; HttpOnly; SameSite=Lax; Path=/")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Length", "0")
        self.end_headers()
        return True

    def send_file(self, path):
        with path.open("rb") as file:
            self.send_response(200)
            self.send_header("Content-Type", mimetypes.guess_type(path.name)[0] or "application/octet-stream")
            self.send_header("Content-Length", str(os.fstat(file.fileno()).st_size))
            self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{quote(path.name)}")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            try:
                shutil.copyfileobj(file, self.wfile)
            except (BrokenPipeError, ConnectionResetError):
                pass

    def send(self, status, data, kind="application/json"):
        if not isinstance(data, bytes):
            data = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/" and self.let_in():
            return None
        if not self.allowed():
            if self.phone and path == "/":
                return self.send(403, b"Scan the code on your computer again.", "text/plain")
            return self.send(403, {"error": "Not allowed."})
        if path == "/api/status":
            return self.send(200, {"ok": True, "folder": FOLDER.name, "phone": bool(self.phone)})
        file = re.fullmatch(r"/api/jobs/(\w+)/file", path)
        if file:
            job = JOBS.get(file[1])
            if job and job.file and job.file.exists():
                return self.send_file(job.file)
            return self.send(404, {"error": "The file has been moved or deleted."})
        if path.startswith("/api/jobs/"):
            job = JOBS.get(path.removeprefix("/api/jobs/"))
            return self.send(200, job.public()) if job else self.send(404, {"error": "No such download."})
        file = (SITE / (path.lstrip("/") or "index.html")).resolve()
        if SITE.resolve() not in file.parents or not file.is_file():
            return self.send(404, b"Not found", "text/plain")
        kind = {".js": "text/javascript", ".woff2": "font/woff2", ".svg": "image/svg+xml"}.get(
            file.suffix, mimetypes.guess_type(file.name)[0] or "application/octet-stream")
        self.send(200, file.read_bytes(), kind + ("; charset=utf-8" if kind.startswith("text/") else ""))

    def do_POST(self):
        if not self.allowed():
            return self.send(403, {"error": "Not allowed."})
        try:
            size = int(self.headers.get("Content-Length") or 0)
            if size > 20_000 or "application/json" not in self.headers.get("Content-Type", ""):
                return self.send(400, {"error": "Bad request."})
            body = json.loads(self.rfile.read(size) or b"{}")
            self.send(200, self.act(urlsplit(self.path).path, body if isinstance(body, dict) else {}))
        except Problem as problem:
            self.send(422, {"error": str(problem), "code": problem.code})
        except ValueError:
            self.send(400, {"error": "Bad request."})

    def act(self, path, body):
        if self.phone and (body.get("signin") or path.startswith("/api/phone") or path.endswith("/show")):
            raise Problem("Do this on the computer.")
        if path == "/api/phone":
            return Phone.open()
        if path == "/api/phone/off":
            return Phone.close()
        if path == "/api/look":
            return look(*read_request(body))
        if path == "/api/jobs":
            url, signin = read_request(body)
            fmt, quality = body.get("format"), body.get("quality") or "best"
            if fmt not in VIDEO + AUDIO or quality not in (VIDEO_QUALITY if fmt in VIDEO else AUDIO_QUALITY):
                raise Problem("Unknown format.")
            job = Job(url, fmt, quality, signin)
            JOBS[job.id] = job
            threading.Thread(target=job.run, daemon=True).start()
            return job.public()
        match = re.fullmatch(r"/api/jobs/(\w+)/(stop|show)", path)
        job = match and JOBS.get(match[1])
        if not job:
            raise Problem("No such download.")
        if match[2] == "stop":
            job.stop()
        elif job.file and job.file.exists():
            show(job.file)
        else:
            raise Problem("The file has been moved or deleted.")
        return job.public()


def main():
    address = f"http://localhost:{PORT}"
    try:
        server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    except OSError:
        print(f"\n  Already running. Open {address}\n")
        webbrowser.open(address)
        return
    print(f"\n  Holy Video Downloader is on: {address}")
    print(f"  Files are saved in {FOLDER}")
    print("  Keep this window open. Press Ctrl+C to turn it off.\n", flush=True)
    if "--no-open" not in sys.argv:
        webbrowser.open(address)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        for job in JOBS.values():
            job.stop()
        print("\n  Off.")


if __name__ == "__main__":
    main()
