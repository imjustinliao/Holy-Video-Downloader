# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "yt-dlp[default,curl-cffi,deno]", "imageio-ffmpeg", "segno", "pillow>=12", "pillow-heif", "pypdfium2",
# ]
# ///
"""Holy Video Downloader: the helper.

Runs on your own computer. It serves the page at http://localhost:4873, does the
downloading (yt-dlp) and hands files to convert.py. Nothing is sent to a server
of ours, because there isn't one.
"""

import base64
import hmac
import json
import mimetypes
import os
import re
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import uuid
import webbrowser
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

import autostart as autostart_module
import convert
import segno
import yt_dlp
from convert import ARCHIVE, AUDIO, FFMPEG, IMAGE, VIDEO, Problem, Stopped
from yt_dlp.utils import DownloadCancelled, sanitize_filename

PORT = int(os.environ.get("HOLY_PORT", "4873"))
FOLDER = Path(os.environ.get("HOLY_FOLDER", Path.home() / "Downloads"))
SITE = Path(__file__).resolve().parent.parent / "site"

# The second scale on the page, by kind of format. "best" is for links, "same" for files.
QUALITY = {
    "video": ("best", "same", "480", "720", "1080", "2160"),
    "audio": ("best", "same", "320", "192", "128"),
    "image": ("best", "same", "25", "50", "200", "400"),
    "archive": ("best", "same"),
}
LIMITS = (10, 20, 25, 50, 100)  # Discord allows 20 MB for free and 50 with Nitro Basic; many mailboxes 25
BROWSERS = ("chrome", "safari", "firefox", "edge", "brave")
LARGEST_FILE = 20_000_000_000


def kind_of(fmt):
    return next((k for k, all_ in (("video", VIDEO), ("audio", AUDIO), ("image", IMAGE), ("archive", ARCHIVE))
                 if fmt in all_), None)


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


def cover(ydl, info):
    """The video's own thumbnail, as bytes."""
    with ydl.urlopen(info["thumbnail"]) as reply:
        return reply.read(20_000_000)


def picture(ydl, info):
    """The thumbnail as a data address, so the page never contacts the site itself."""
    try:
        return as_address(cover(ydl, info))
    except Exception:
        return None


def as_address(data):
    kinds = ((b"\xff\xd8", "jpeg"), (b"\x89PNG", "png"), (b"RIFF", "webp"))
    kind = next((k for start, k in kinds if data and data.startswith(start)), None)
    return f"data:image/{kind};base64,{base64.b64encode(data).decode()}" if kind and len(data) < 3_000_000 else None


# ---------------------------------------------------------------- files handed over by the page

class Files:
    """Copies of the files the page gave us. They go when the page lets go of them, or when the helper stops."""

    folder = Path(tempfile.mkdtemp(prefix="holy-files-"))
    known = {}

    @classmethod
    def add(cls, name, stream, size):
        name = sanitize_filename(Path(name.replace("\\", "/")).name)[:150] or "file"
        if size > min(LARGEST_FILE, shutil.disk_usage(cls.folder).free - 1_000_000_000):
            raise Problem("There isn't enough space on this computer for that file.")
        id_ = uuid.uuid4().hex
        path = cls.folder / id_
        try:
            with path.open("wb") as file:
                left = size
                while left:
                    block = stream.read(min(left, 1 << 20))
                    if not block:
                        raise Problem("The file didn't arrive completely. Try again.")
                    file.write(block)
                    left -= len(block)
            about = convert.describe(path, name)
        except BaseException:
            path.unlink(missing_ok=True)
            raise
        cls.known[id_] = {"path": path, "name": name, "kind": about["kind"]}
        return about | {"id": id_, "name": name, "size": size, "picture": as_address(about["picture"])}

    @classmethod
    def forget(cls, ids):
        for id_ in ids:
            file = cls.known.pop(id_, None)
            if file:
                file["path"].unlink(missing_ok=True)
        return {}

    @classmethod
    def clear(cls):
        shutil.rmtree(cls.folder, ignore_errors=True)


# ---------------------------------------------------------------- one job: get it, turn it, keep it

class Job:
    def __init__(self, want, phone=False):
        self.id = uuid.uuid4().hex
        self.want, self.fmt, self.phone = want, want["format"], phone
        self.url, self.signin = want.get("url"), want.get("signin")
        self.state = "downloading" if self.url else "converting"
        self.percent, self.note, self.code = 0, "", ""
        self.file = None
        self.stopped = threading.Event()
        self.process = None
        self.parts, self.expected = [], 1

    def public(self):
        return {"id": self.id, "state": self.state, "percent": round(self.percent), "note": self.note,
                "code": self.code, "file": self.file.name if self.file else None, "folder": FOLDER.name}

    def stop(self):
        self.stopped.set()
        process = self.process
        if process:
            process.terminate()

    def run(self):
        FOLDER.mkdir(parents=True, exist_ok=True)
        work = Path(tempfile.mkdtemp(prefix="holy-"))
        try:
            if self.url:
                sources = [self.fetch(work)]
            else:
                sources = [(f["path"], f["name"], f["kind"]) for f in self.want["files"]]
            self.state, self.percent = "converting", 0
            made = self.turn(sources, work)
            self.file = self.keep(made, work)
            self.percent, self.state = 100, "done"  # last, because the page stops asking here
        except Exception as error:
            if self.stopped.is_set():
                self.state = "stopped"
            else:
                problem = error if isinstance(error, Problem) else self.explain(error)
                self.note, self.code, self.state = str(problem), problem.code, "failed"
        finally:
            shutil.rmtree(work, ignore_errors=True)

    def explain(self, error):
        if self.url:
            return explain(error, site_name(self.url))
        print(f"  {type(error).__name__}: {error}", file=sys.stderr)
        return Problem("The file couldn't be converted. Try another format.")

    # -- get it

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
        if self.expected > 1:
            share = 0.9 * share if len(self.parts) == 1 else 0.9 + 0.1 * share
        self.percent = max(self.percent, min(share, 1) * 100)

    def fetch(self, work):
        options = base_options(self.signin)
        options.update(outtmpl=str(work / "source.%(ext)s"), progress_hooks=[self.progress],
                       merge_output_format="mkv")
        if self.fmt in AUDIO:
            options["format"] = "ba/b"
            options["format_sort"] = {"m4a": ["acodec:m4a"], "opus": ["acodec:opus"]}.get(self.fmt, [])
        else:
            options["format"] = "bv*+ba/b"
            size = "480" if self.fmt == "gif" else self.want["quality"]
            codecs = {"webm": ["vcodec:vp9", "acodec:opus"], "mkv": []}.get(self.fmt, ["vcodec:h264", "acodec:m4a"])
            options["format_sort"] = ["res" if size == "best" else f"res:{size}", *codecs]
        with yt_dlp.YoutubeDL(options) as ydl:
            info = first_entry(ydl.extract_info(self.url, download=False))
            title = info.get("title") or "video"
            if self.fmt in IMAGE:
                if not info.get("thumbnail"):
                    raise Problem("This video has no cover picture.")
                path = work / "source"
                path.write_bytes(cover(ydl, info))
                return path, title, "image"
            if info.get("is_live"):
                raise Problem("This is live right now. Try again when it has ended.")
            self.expected = len(info.get("requested_formats") or [1])
            ydl.process_ie_result(info, download=True)
        files = [f for f in work.iterdir() if f.stem == "source" and f.suffix != ".part"]
        if not files:
            raise Problem("The site sent nothing back. Try again in a minute.")
        return max(files, key=lambda f: f.stat().st_size), title, "video"

    # -- turn it

    def turn(self, sources, work):
        """Returns (path, name) pairs. The names are what the person will see."""
        stopped = self.stopped.is_set
        stem = (lambda name: name) if self.url else (lambda name: Path(name).stem)
        if self.fmt == "pack":
            target = work / "made.zip"
            convert.pack([(path, name) for path, name, _ in sources], target, stopped, self.share(0, 1))
            return [(target, f"{stem(sources[0][1]) if len(sources) == 1 else f'{len(sources)} files'}.zip")]

        made, images = [], []
        for index, (path, name, kind) in enumerate(sources):
            if stopped():
                raise Stopped()
            share = self.share(index, len(sources))
            target = work / f"made-{index}"
            if self.fmt == "unpack":
                convert.unpack(path, target)
                made.append((target, re.sub(r"(\.tar)?\.\w+$", "", name) or name))
            elif self.fmt in IMAGE:
                percent = int(self.want["quality"]) if self.want["quality"].isdigit() else 100
                pages = (convert.resize_image(p, percent) for p in convert.pictures(path, kind))
                if self.fmt == "pdf":
                    images.extend(pages)
                else:
                    for number, page in enumerate(pages, 1):
                        if stopped():
                            raise Stopped()
                        out = work / f"made-{index}-{number}"
                        convert.save_image(page, out, self.fmt, self.want["limit"])
                        made.append((out, f"{stem(name)}{f' {number}' if kind == 'pdf' else ''}.{self.fmt}"))
                if percent > 100:
                    self.note = "Made larger. That can't add detail the original didn't have."
            else:
                target = target.with_suffix(f".{self.fmt}")
                # A link's picture size was chosen when it was downloaded, so there is nothing left to resize.
                quality = "best" if self.url and self.fmt in VIDEO else self.want["quality"]
                self.note = convert.make_media(
                    path, target, self.fmt, quality, start=self.want["start"], end=self.want["end"],
                    limit=self.want["limit"], on_progress=share, on_process=self.hold, stopped=stopped) or self.note
                made.append((target, f"{stem(name)}.{self.fmt}"))
            share(1)
        if images:
            target = work / "made.pdf"
            convert.make_pdf(images, target)
            made = [(target, f"{stem(sources[0][1]) if len(sources) == 1 else f'{len(sources)} pictures'}.pdf")]
        return made

    def hold(self, process):
        self.process = process

    def share(self, index, count):
        def report(part):
            self.percent = min(99, (index + part) / count * 100)
        return report

    # -- keep it

    def keep(self, made, work):
        """One result is a file. Several are a folder, or a zip for a phone, which can only take one file."""
        if len(made) == 1:
            path, name = made[0]
        elif self.phone:
            path, name = work / "all.zip", f"{len(made)} files.zip"
            convert.pack(made, path, self.stopped.is_set)
        else:
            path, name, taken = work / "all", f"{len(made)} files", set()
            path.mkdir()
            for each, its_name in made:
                shutil.move(str(each), path / convert.unique(self.safe(its_name), taken))
        name = self.safe(name)
        suffix = "" if path.is_dir() else Path(name).suffix
        stem = name.removesuffix(suffix)
        target, n = FOLDER / name, 2
        while target.exists():
            target, n = FOLDER / f"{stem} ({n}){suffix}", n + 1
        shutil.move(str(path), target)
        return target

    @staticmethod
    def safe(name):
        path = Path(name)
        suffix = path.suffix if len(path.suffix) < 8 else ""
        stem = sanitize_filename(name.removesuffix(suffix)).strip(" .") or "file"
        return stem.encode()[:150].decode(errors="ignore").strip() + suffix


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


def seconds_of(text):
    """'1:30' or '90' to seconds. Empty is None."""
    text = str(text or "").strip()
    if not text:
        return None
    if not re.fullmatch(r"(\d+:){0,2}\d+(\.\d+)?", text):
        raise Problem("Write times like 1:30.", "time")
    total = 0
    for part in text.split(":"):
        total = total * 60 + float(part)
    return total


def read_want(body):
    """Everything the page may ask for, checked against short lists. Nothing is passed on as it came."""
    fmt, quality, limit = body.get("format"), body.get("quality") or "best", body.get("limit") or None
    kind = kind_of(fmt)
    if not kind or quality not in QUALITY[kind] or limit not in (None, *LIMITS):
        raise Problem("Unknown format.")
    want = {"format": fmt, "quality": quality, "limit": limit and limit * 1_000_000,
            "start": seconds_of(body.get("start")), "end": seconds_of(body.get("end"))}
    if want["end"] is not None and want["end"] <= (want["start"] or 0):
        raise Problem("The cut has to end after it starts.", "time")
    if body.get("files"):
        want["files"] = [Files.known.get(str(id_)) for id_ in list(body["files"])[:500]]
        if not all(want["files"]):
            raise Problem("Those files are gone. Choose them again.", "files")
        return want
    if kind == "archive":
        raise Problem("Choose files to zip.")
    want["url"], want["signin"] = read_request(body)
    return want


# The extension can start, follow, stop and show a download. Nothing else.
EXTENSION = "chrome-extension://mbfjecihhelbpmiifnflkgjdhdbkfbkj"
EXTENSION_MAY = re.compile(r"/api/(status|jobs(/\w+(/(stop|show))?)?)")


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
        if self.extension(origin):
            return not self.phone and bool(EXTENSION_MAY.fullmatch(urlsplit(self.path).path))
        if self.command == "POST" and origin != f"http://{host}":
            return False
        if origin and origin != f"http://{host}":
            return False
        return self.headers.get("Sec-Fetch-Site", "same-origin") in ("same-origin", "none")

    @staticmethod
    def extension(origin):
        """Our own browser extension. A web page cannot send either of these origins.

        Chrome, Edge and Brave give ours one fixed address. Firefox makes up a new
        one for every install, so any Firefox extension is let in that far.
        """
        return bool(origin) and (origin == EXTENSION or origin.startswith("moz-extension://"))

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
            if job and job.file and job.file.is_file():
                return self.send_file(job.file)
            return self.send(404, {"error": "The file has been moved or deleted."})
        if path.startswith("/api/jobs/"):
            job = JOBS.get(path.removeprefix("/api/jobs/"))
            return self.send(200, job.public()) if job else self.send(404, {"error": "No such download."})
        file = (SITE / (path.lstrip("/") or "index.html")).resolve()
        if file.is_dir():
            file /= "index.html"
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
            address = urlsplit(self.path)
            if address.path == "/api/files" and self.headers.get("Content-Type") == "application/octet-stream":
                self.close_connection = True  # if we refuse a file halfway, the rest must not be read as a request
                return self.send(200, Files.add(parse_qs(address.query).get("name", ["file"])[0], self.rfile, size))
            if size > 60_000 or "application/json" not in self.headers.get("Content-Type", ""):
                return self.send(400, {"error": "Bad request."})
            body = json.loads(self.rfile.read(size) or b"{}")
            self.send(200, self.act(urlsplit(self.path).path, body if isinstance(body, dict) else {}))
        except Problem as problem:
            self.send(422, {"error": str(problem), "code": problem.code})
        except ValueError:
            self.send(400, {"error": "Bad request."})

    def act(self, path, body):
        if self.extension(self.headers.get("Origin")) and (body.get("signin") or body.get("files")):
            raise Problem("Do this on the page.")
        if self.phone and (body.get("signin") or path.startswith("/api/phone") or path.endswith("/show")):
            raise Problem("Do this on the computer.")
        if path == "/api/phone":
            return Phone.open()
        if path == "/api/phone/off":
            return Phone.close()
        if path == "/api/look":
            return look(*read_request(body))
        if path == "/api/files/forget":
            return Files.forget([str(id_) for id_ in body.get("ids") or []])
        if path == "/api/jobs":
            job = Job(read_want(body), bool(self.phone))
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


def autostart(word):
    """'on' starts it in the background, now and at every sign-in. 'off' undoes that."""
    address = f"http://localhost:{PORT}"
    if word == "off":
        autostart_module.switch(False)
        print("\n  Off. It will not start by itself any more.\n")
        return 0
    if autostart_module.switch(True):
        for _ in range(240):
            try:
                with socket.create_connection(("127.0.0.1", PORT), timeout=1):
                    break
            except OSError:
                time.sleep(0.5)
        else:
            autostart_module.switch(False)
            return 1
        print(f"\n  Holy Video Downloader is on: {address}")
        print(f"  Files are saved in {FOLDER}")
        print("  It now starts by itself. You can close this window and bookmark the page.\n", flush=True)
        if "--no-open" not in sys.argv:
            webbrowser.open(address)
        return 0
    return 1


def main():
    if "--autostart" in sys.argv:
        sys.exit(autostart("off" if "off" in sys.argv else "on"))
    address = f"http://localhost:{PORT}"
    try:
        server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    except OSError:
        print(f"\n  Already running. Open {address}\n")
        webbrowser.open(address)
        Files.clear()
        return
    print(f"\n  Holy Video Downloader is on: {address}")
    print(f"  Files are saved in {FOLDER}")
    print("  Keep this window open. Press Ctrl+C to turn it off.\n", flush=True)
    if "--no-open" not in sys.argv:
        webbrowser.open(address)

    def leave(*_):
        raise KeyboardInterrupt

    for name in ("SIGTERM", "SIGHUP"):  # closing the window counts as turning it off
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), leave)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        for job in JOBS.values():
            job.stop()
        Files.clear()
        print("\n  Off.")


if __name__ == "__main__":
    main()
