"""Turning one file into another. No network and no web page in here.

ffmpeg does video and sound, Pillow does pictures, pdfium reads PDF pages.
"""

import io
import re
import shutil
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

import imageio_ffmpeg
import pillow_heif
import pypdfium2
from PIL import Image, ImageOps

pillow_heif.register_heif_opener()
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()

VIDEO = ("mp4", "mov", "mkv", "webm", "avi", "gif")
AUDIO = ("mp3", "m4a", "wav", "flac", "ogg", "opus")
IMAGE = ("jpg", "png", "webp", "avif", "ico", "pdf")
ARCHIVE = ("pack", "unpack")
LIMITED = ("mp4", "mov", "mkv", "webm", "avi", "mp3", "m4a", "ogg", "opus", "jpg", "webp", "avif")
GIF_SECONDS = 30
MOST_PIXELS = 16_000  # the longest side a picture may be given


class Problem(Exception):
    """Something the person can read and act on."""

    def __init__(self, message, code="failed"):
        super().__init__(message)
        self.code = code


class Stopped(Exception):
    pass


# ---------------------------------------------------------------- what is this file?

def inspect(path):
    """Codecs, length and size of a video or sound file, from ffmpeg's own description."""
    text = subprocess.run([FFMPEG, "-hide_banner", "-i", str(path)], capture_output=True,
                          text=True, encoding="utf-8", errors="replace").stderr
    found = {"video": None, "audio": None, "seconds": None, "width": None, "height": None}
    for line in text.splitlines():
        stream = re.search(r"Stream #.*?: (Video|Audio): (\w+)", line)
        if stream and "attached pic" not in line:
            kind = stream[1].lower()
            if kind == "video" and not found["video"]:
                size = re.search(r", (\d{2,5})x(\d{2,5})", line)
                if size:
                    found["width"], found["height"] = int(size[1]), int(size[2])
            found[kind] = found[kind] or stream[2].lower()
    if re.search(r"rotation of -?90\.", text):
        found["width"], found["height"] = found["height"], found["width"]
    length = re.search(r"Duration: (\d+):(\d+):([\d.]+)", text)
    if length:
        found["seconds"] = int(length[1]) * 3600 + int(length[2]) * 60 + float(length[3])
    return found


def is_pdf(path):
    with open(path, "rb") as file:
        return file.read(5) == b"%PDF-"


def is_archive(path, name):
    name = name.lower()
    if name.endswith(".zip"):
        return zipfile.is_zipfile(path)
    return name.endswith((".tar", ".tgz", ".tar.gz", ".tar.bz2", ".tar.xz")) and tarfile.is_tarfile(path)


def describe(path, name):
    """What a file is, and which rows of formats make sense for it."""
    about = {"kind": "file", "offers": ["zip"], "seconds": None, "width": None, "height": None, "picture": None}
    if is_archive(path, name):
        return about | {"kind": "archive", "offers": ["zip", "unzip"]}
    if is_pdf(path):
        return about | {"kind": "pdf", "offers": ["image", "zip"], "picture": thumbnail(path, "pdf")}
    try:
        with Image.open(path) as image:
            if not (image.format in ("GIF", "PNG") and getattr(image, "n_frames", 1) > 1):
                width, height = ImageOps.exif_transpose(image).size
                return about | {"kind": "image", "offers": ["image", "zip"], "width": width, "height": height,
                                "picture": thumbnail(path, "image")}
    except Exception:
        pass  # not a picture
    has = inspect(path)
    if has["video"] and has["width"]:
        offers = ["video", *(["audio"] if has["audio"] else []), "image", "zip"]
        return about | {"kind": "video", "offers": offers, "picture": thumbnail(path, "video"),
                        **{k: has[k] for k in ("seconds", "width", "height")}}
    if has["audio"]:
        return about | {"kind": "audio", "offers": ["audio", "zip"], "seconds": has["seconds"]}
    return about


def thumbnail(path, kind):
    """A small JPEG for the record's label, or None."""
    try:
        if kind == "video":
            made = subprocess.run([FFMPEG, "-loglevel", "error", "-i", str(path), "-frames:v", "1",
                                   "-vf", "thumbnail=30,scale=360:-2", "-f", "mjpeg", "pipe:1"], capture_output=True)
            return made.stdout or None
        image = next(pdf_pages(path, 1)) if kind == "pdf" else open_image(path)
        image.thumbnail((360, 360))
        out = io.BytesIO()
        flat(image).save(out, "JPEG", quality=80)
        return out.getvalue()
    except Exception:
        return None


# ---------------------------------------------------------------- pictures

def open_image(path):
    with Image.open(path) as image:
        upright = ImageOps.exif_transpose(image)
        upright.load()
        return upright


def pdf_pages(path, most=None):
    pdf = pypdfium2.PdfDocument(path)
    try:
        for index in range(min(len(pdf), most or len(pdf))):
            yield pdf[index].render(scale=200 / 72).to_pil()
    finally:
        pdf.close()


def flat(image):
    """On white, for formats that can't be see-through."""
    if image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info:
        image = image.convert("RGBA")
        paper = Image.new("RGB", image.size, "white")
        paper.paste(image, mask=image.getchannel("A"))
        return paper
    return image.convert("RGB")


def resize_image(image, percent):
    if percent == 100:
        return image
    size = [max(1, round(side * percent / 100)) for side in image.size]
    if max(size) > MOST_PIXELS:
        raise Problem("That would make the picture too large. Choose a smaller size.")
    if image.mode in ("P", "1"):
        image = image.convert("RGBA")
    return image.resize(size, Image.Resampling.LANCZOS)


def save_image(image, target, fmt, limit=None):
    profile = {"icc_profile": image.info["icc_profile"]} if image.info.get("icc_profile") else {}
    if fmt == "png":
        return image.save(target, "PNG", optimize=True, **profile)
    if fmt == "ico":
        square = ImageOps.pad(image.convert("RGBA"), (256, 256), color=(0, 0, 0, 0))
        return square.save(target, "ICO", sizes=[(n, n) for n in (16, 32, 48, 64, 128, 256)])
    if fmt == "jpg":
        image, kind, best = flat(image), "JPEG", 92
    else:
        kind, best = fmt.upper(), 90 if fmt == "webp" else 75
        if image.mode not in ("RGB", "RGBA"):
            image = image.convert("RGBA" if "transparency" in image.info or "A" in image.mode else "RGB")
    if kind == "WEBP" and max(image.size) > 16_383:
        raise Problem("WebP can't hold a picture this large. Choose a smaller size or another format.")

    def attempt(picture, quality):
        out = io.BytesIO()
        picture.save(out, kind, quality=quality, **profile)
        return out.getvalue()

    data = attempt(image, best)
    while limit and len(data) > limit:
        low, high, fits = 30, best, None
        while low <= high:
            middle = (low + high) // 2
            tried = attempt(image, middle)
            if len(tried) <= limit:
                fits, low = tried, middle + 1
            else:
                high = middle - 1
        if fits:
            data = fits
        elif min(image.size) < 64:
            raise Problem("This picture can't be made that small.")
        else:
            image = image.resize([side * 3 // 4 for side in image.size], Image.Resampling.LANCZOS)
            data = attempt(image, 30)
    Path(target).write_bytes(data)
    return None


def pictures(source, kind):
    """Every picture in a file: a photo is one, a PDF is one for each page, a video is its first good frame."""
    if kind == "pdf":
        yield from pdf_pages(source)
    elif kind == "video":
        made = subprocess.run([FFMPEG, "-loglevel", "error", "-i", str(source), "-frames:v", "1",
                               "-vf", "thumbnail=30", "-c:v", "png", "-f", "image2pipe", "pipe:1"], capture_output=True)
        if not made.stdout:
            raise Problem("No picture could be read from this video.")
        yield Image.open(io.BytesIO(made.stdout))
    else:
        try:
            yield open_image(source)
        except Problem:
            raise
        except Exception:
            raise Problem("This picture couldn't be read.") from None


def make_pdf(images, target):
    pages = [flat(image) for image in images]
    pages[0].save(target, "PDF", save_all=True, append_images=pages[1:], resolution=200)


# ---------------------------------------------------------------- video and sound

def scale_to(short_side):
    """Set the short side, so 1080 means the same for a wide and an upright video."""
    return f"scale='if(gt(iw,ih),-2,{short_side})':'if(gt(iw,ih),{short_side},-2)':flags=lanczos"


def recipe(fmt, quality, has, *, software=False, cut=False, kbps=None):
    """ffmpeg output arguments. Copies a stream whenever the new file can hold it unchanged."""
    v, a = has["video"], has["audio"]
    if fmt in AUDIO:
        if not a:
            raise Problem("This video has no sound to save.")
        rate = f"{kbps}k" if kbps else None if quality in ("best", "same") else f"{quality}k"
        whole = not rate and not cut
        codec = {
            "mp3": ["copy"] if a == "mp3" and whole else ["libmp3lame", *(["-b:a", rate] if rate else ["-q:a", "0"])],
            "m4a": ["copy"] if a == "aac" and whole else ["aac", "-b:a", rate or "256k"],
            "wav": ["pcm_s16le"],
            "flac": ["flac"],
            "ogg": ["copy"] if a == "vorbis" and whole else ["libvorbis", *(["-b:a", rate] if rate else ["-q:a", "7"])],
            "opus": ["copy"] if a == "opus" and whole else ["libopus", "-b:a", rate or "192k"],
        }[fmt]
        return ["-map", "0:a:0", "-vn", "-c:a", *codec]

    if not v:
        raise Problem("This only has sound. Pick an audio format.")
    short = int(quality) if quality.isdigit() else None
    if fmt == "gif":
        size = scale_to(short) if short else "scale='min(480,iw)':-2:flags=lanczos"
        return ["-t", str(GIF_SECONDS), "-an", "-filter_complex",
                f"[0:v:0]fps=12,{size},split[a][b];"
                "[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4"]

    even = "scale=trunc(iw/2)*2:trunc(ih/2)*2"
    remade = ["-vf", scale_to(short) if short else even]
    whole = not short and not cut and not kbps
    sound_rate = "64k" if kbps and kbps < 400 else "96k" if kbps else None
    maps = ["-map", "0:v:0", "-map", "0:a:0?", "-dn", "-sn", "-map_chapters", "-1" if cut else "0"]
    ceiling = ["-b:v", f"{kbps}k", "-maxrate", f"{kbps}k", "-bufsize", f"{kbps * 2}k"] if kbps else None

    if fmt == "webm":
        video = ["copy"] if v in ("vp8", "vp9", "av1") and whole else [
            "libvpx-vp9", *(ceiling or ["-crf", "32", "-b:v", "0"]), "-pix_fmt", "yuv420p",
            "-row-mt", "1", "-deadline", "realtime", "-cpu-used", "5", *remade]
        audio = ["copy"] if a in ("opus", "vorbis") and whole else ["libopus", "-b:a", sound_rate or "160k"]
        return [*maps, "-c:v", *video, "-c:a", *audio]
    if fmt == "avi":
        return [*maps, "-c:v", "mpeg4", *(ceiling or ["-q:v", "3"]), "-pix_fmt", "yuv420p", *remade,
                "-c:a", "libmp3lame", *(["-b:a", sound_rate] if sound_rate else ["-q:a", "2"])]
    if fmt == "mkv" and whole:
        return [*maps, "-c", "copy"]
    if v in ("h264", "hevc") and whole:
        video = ["copy", *(["-tag:v", "hvc1"] if v == "hevc" else [])]
    elif sys.platform == "darwin" and not software and not kbps:
        video = ["h264_videotoolbox", "-q:v", "65", "-pix_fmt", "yuv420p", *remade]
    else:
        video = ["libx264", "-preset", "veryfast", *(ceiling or ["-crf", "20"]), "-pix_fmt", "yuv420p", *remade]
    audio = ["copy"] if a in ("aac", "mp3") and whole else ["aac", "-b:a", sound_rate or "192k"]
    return [*maps, "-c:v", *video, "-c:a", *audio, *(["-movflags", "+faststart"] if fmt != "mkv" else [])]


def run_ffmpeg(source, target, arguments, seconds, *, start=None, on_progress, on_process, stopped):
    if stopped():
        raise Stopped()
    command = [FFMPEG, "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
               *(["-ss", f"{start:.3f}"] if start else []), "-i", str(source),
               *arguments, "-progress", "pipe:1", str(target)]
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                               text=True, encoding="utf-8", errors="replace")
    on_process(process)
    with process.stdout as lines:
        for line in lines:
            at = re.match(r"out_time_us=(\d+)", line)
            if at and seconds:
                on_progress(min(0.99, int(at[1]) / 1e6 / seconds))
    good = process.wait() == 0
    on_process(None)
    if stopped():
        raise Stopped()
    return good and target.exists() and target.stat().st_size > 0


def make_media(source, target, fmt, quality, *, start=None, end=None, limit=None, **hooks):
    """Convert a video or sound file. Returns a note when there is something to know about the result."""
    has = inspect(source)
    length = has["seconds"]
    if length and (start or 0) >= length:
        raise Problem("The cut starts after the end.")
    if end and length and end >= length:
        end = None
    seconds = (end or length or 0) - (start or 0)
    cut = bool(start or end)
    shown = min(seconds or GIF_SECONDS, GIF_SECONDS) if fmt == "gif" else seconds
    only = ["-t", f"{seconds:.3f}"] if end else []

    def attempt(**options):
        arguments = recipe(fmt, quality, has, cut=cut, **options)
        if fmt == "gif" and end:
            arguments[1] = f"{min(seconds, GIF_SECONDS):.3f}"
            return run_ffmpeg(source, target, arguments, shown, start=start, **hooks), arguments
        return run_ffmpeg(source, target, [*only, *arguments], shown, start=start, **hooks), arguments

    limit = limit if fmt in LIMITED else None
    if not limit or source.stat().st_size <= limit:
        good, arguments = attempt()
        if not good and "h264_videotoolbox" in arguments:
            good, _ = attempt(software=True)
        if not good:
            raise Problem("The file couldn't be converted. Try another format.")

    if limit and (not target.exists() or target.stat().st_size > limit):
        if not seconds:
            raise Problem("The length of this file is unknown, so it can't be fitted to a size.")
        megabytes = f"{limit // 1_000_000} MB"
        budget = limit * 8 / 1000 / seconds * 0.94
        for _ in range(3):
            if fmt in AUDIO:
                kbps = int(min(budget, 320))
                least = 32
            else:
                kbps = int(min(budget - (0 if not has["audio"] else 64 if budget < 464 else 96), 20_000))
                least = 80
                if quality in ("same", "best"):
                    short = next((n for most, n in ((250, 360), (700, 480), (1800, 720), (4500, 1080)) if kbps < most), None)
                    if short and min(has["width"], has["height"]) > short:
                        quality = str(short)
            if kbps < least:
                raise Problem(f"This is too long to fit in {megabytes}. Cut it shorter or allow more.")
            good, _ = attempt(kbps=kbps)
            if not good:
                raise Problem("The file couldn't be converted. Try another format.")
            if target.stat().st_size <= limit:
                break
            budget *= limit / target.stat().st_size * 0.95
        else:
            raise Problem(f"This couldn't be made to fit in {megabytes}. Try a smaller size.")

    if fmt == "gif" and seconds > GIF_SECONDS:
        return f"A GIF keeps the first {GIF_SECONDS} seconds."
    if fmt in VIDEO and quality.isdigit() and has["height"] and int(quality) > min(has["width"], has["height"]) * 1.05:
        return "Made larger. That can't add detail the original didn't have."
    return ""


# ---------------------------------------------------------------- zip

def unique(name, taken):
    """name, or name (2), name (3)… when it's already used."""
    path, n, new = Path(name), 2, name
    while new.lower() in taken:
        new, n = f"{path.stem} ({n}){path.suffix}", n + 1
    taken.add(new.lower())
    return new


def pack(files, target, stopped, on_progress=lambda share: None):
    """files: (path, name) pairs."""
    taken = set()
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for index, (path, name) in enumerate(files):
            with open(path, "rb") as source, archive.open(unique(name, taken), "w", force_zip64=True) as entry:
                while block := source.read(1 << 20):
                    if stopped():
                        raise Stopped()
                    entry.write(block)
            on_progress((index + 1) / len(files))


def unpack(source, folder):
    """Both zipfile.extract and tar's "data" filter keep every file inside the folder."""
    folder.mkdir()
    room = shutil.disk_usage(folder).free - 1_000_000_000
    try:
        if zipfile.is_zipfile(source):
            with zipfile.ZipFile(source) as archive:
                if sum(i.file_size for i in archive.infolist()) > room:
                    raise Problem("There isn't enough space on this computer to unzip that.")
                for item in archive.infolist():
                    if not item.filename.startswith("__MACOSX/"):
                        archive.extract(item, folder)
        else:
            with tarfile.open(source) as archive:
                if sum(m.size for m in archive.getmembers()) > room:
                    raise Problem("There isn't enough space on this computer to unzip that.")
                archive.extractall(folder, filter="data")
    except RuntimeError:
        raise Problem("This zip has a password, so it can't be opened here.") from None
    except (zipfile.BadZipFile, tarfile.TarError, OSError):
        raise Problem("This archive is damaged, or holds something unsafe.") from None
