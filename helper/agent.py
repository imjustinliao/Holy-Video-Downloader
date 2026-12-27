"""The same helper, for AI agents instead of people.

It speaks MCP, the standard plug for agents, over stdin and stdout. An app such as
Claude, Cursor or VS Code starts it and stops it. It opens no port and no page.
"""

import os
import threading
import uuid
from pathlib import Path
from typing import Annotated, Literal

import anyio
import convert
import helper
from convert import Problem
from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field

# Many apps give up on a call after a minute. A longer job answers before that, and is asked about again.
PATIENCE = 45
# Only the person can turn this on, in the app's settings: an agent can't choose to use someone's sign-in.
SIGNIN = os.environ.get("HOLY_SIGNIN") or None

server = MCPServer(
    "Holy Video Downloader",
    instructions="Saves video, sound or a cover picture from a link, and converts files on this computer. "
                 "Results go to the person's Downloads folder and the full path comes back. "
                 "If a job is still working when a tool answers, call check_job with its id until it is done. "
                 "Only save what the person has the right to keep.",
)

Quality = Annotated[
    Literal["best", "same", "480", "720", "1080", "2160", "320", "192", "128", "25", "50", "200", "400"],
    Field(description="Video: 480, 720, 1080 or 2160 (the short side in pixels). Sound: 320, 192 or 128 (kbps). "
                      "Pictures: 25, 50, 200 or 400 (percent). Leave it at best to keep the original."),
]
Start = Annotated[str | None, Field(description="Where the cut starts, like 1:30. Video and sound only.")]
End = Annotated[str | None, Field(description="Where the cut ends, like 2:05. Video and sound only.")]
Fit = Annotated[Literal[10, 20, 25, 50, 100] | None, Field(description="Make the file fit in this many MB.")]
LinkFormat = Literal[convert.VIDEO + convert.AUDIO + convert.IMAGE]
FileFormat = Literal[convert.VIDEO + convert.AUDIO + convert.IMAGE + ("zip", "unzip")]


class Link(BaseModel):
    title: str
    site: str
    seconds: float | None


class Result(BaseModel):
    id: str
    state: Literal["downloading", "converting", "done", "stopped"]
    percent: int
    path: Annotated[str | None, Field(description="The finished file, or a folder when there are several.")]
    note: str


def asked(url):
    try:
        return helper.read_request({"url": url, "signin": SIGNIN})
    except Problem as problem:
        raise ToolError(str(problem)) from None


def advice(problem):
    if problem.code == "signin" and not SIGNIN:
        return f"{problem} The person can allow it by setting HOLY_SIGNIN to their browser in this server's settings."
    return str(problem)


async def begin(body, ctx, files=()):
    fmt, quality = body["format"], body["quality"]
    fits = helper.QUALITY[helper.kind_of(fmt)]
    if quality not in fits:
        raise ToolError(f"{fmt} can't have quality {quality}. Choose one of: {', '.join(fits)}.")
    # read_want knows files by an id, as the page does. These are the person's own files, so the ids
    # are taken out again at once: forgetting a file the usual way would delete it.
    ids = {uuid.uuid4().hex: file for file in files}
    helper.Files.known.update(ids)
    try:
        want = helper.read_want({**body, "files": list(ids), "signin": SIGNIN})
    except Problem as problem:
        raise ToolError(str(problem)) from None
    finally:
        for id_ in ids:
            del helper.Files.known[id_]
    job = helper.Job(want)
    helper.JOBS[job.id] = job
    threading.Thread(target=job.run, daemon=True).start()
    try:
        return await follow(job, ctx)
    except anyio.get_cancelled_exc_class():
        job.stop()  # whoever asked has walked away
        raise


async def follow(job, ctx):
    """Wait for the job, but never longer than an app would."""
    told = 0
    with anyio.move_on_after(PATIENCE):
        while job.state in ("downloading", "converting"):
            # Downloading is the first half and converting the second, because progress may only ever rise.
            half = job.percent / 2 + (50 if job.state == "converting" and job.url else 0)
            now = round(half if job.url else job.percent)
            if now > told:
                told = now
                await ctx.report_progress(told, 100, job.state)
            await anyio.sleep(0.2)
    if job.state == "failed":
        raise ToolError(advice(Problem(job.note, job.code)))
    return Result(id=job.id, state=job.state, percent=round(job.percent),
                  path=str(job.file) if job.file else None, note=job.note)


def find(id):
    job = helper.JOBS.get(id)
    if not job:
        raise ToolError("No job with that id. Jobs are forgotten when the app restarts.")
    return job


@server.tool(title="Look at a link", annotations=ToolAnnotations(read_only_hint=True, open_world_hint=True))
def look_at_link(url: str) -> Link:
    """See the title, site and length of the video behind a link, without saving anything."""
    try:
        return Link(**{k: v for k, v in helper.look(*asked(url)).items() if k in Link.model_fields})
    except Problem as problem:
        raise ToolError(advice(problem)) from None


@server.tool(title="Save from a link",
             annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False, open_world_hint=True))
async def save_link(url: str, ctx: Context, format: LinkFormat = "mp4", quality: Quality = "best",
                    start: Start = None, end: End = None, fit_mb: Fit = None) -> Result:
    """Save a video from YouTube, Instagram, TikTok, X, Reddit and many other sites.

    A sound format (mp3, m4a, wav...) saves only the sound. A picture format (jpg, png...) saves the
    cover picture. Saves one video, never a whole playlist. Copy-protected videos can't be saved.
    """
    return await begin({"url": url, "format": format, "quality": quality, "start": start, "end": end,
                        "limit": fit_mb}, ctx)


@server.tool(title="Convert files",
             annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False, open_world_hint=False))
async def convert_files(
    paths: Annotated[list[str], Field(min_length=1, max_length=500, description="Full paths on this computer.")],
    format: FileFormat, ctx: Context, quality: Quality = "same",
    start: Start = None, end: End = None, fit_mb: Fit = None) -> Result:
    """Convert, resize, cut, shrink, zip or unzip files that are on this computer.

    The originals are never changed. A video can become sound or a still picture, pictures can become one
    PDF, and a PDF can become pictures.
    """
    files = await anyio.to_thread.run_sync(read_files, paths, format)
    form = {"zip": "pack", "unzip": "unpack"}.get(format, format)
    return await begin({"format": form, "quality": quality, "start": start, "end": end, "limit": fit_mb}, ctx, files)


def read_files(paths, format):
    row = format if format in ("zip", "unzip") else helper.kind_of(format)
    files = []
    for given in paths:
        path = Path(given).expanduser()
        if not path.is_absolute() or not path.is_file():
            raise ToolError(f"There is no file at {given}. Give the full path to a file, not a folder.")
        try:
            about = convert.describe(path, path.name)
        except OSError:
            raise ToolError(f"{given} can't be read. This app may need permission to open that folder.") from None
        if row not in about["offers"]:
            raise ToolError(f"{path.name} can't become {format}. It can become: {', '.join(about['offers'])}.")
        files.append({"path": path, "name": path.name, "kind": about["kind"]})
    return files


@server.tool(title="Check a job", annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False))
async def check_job(id: str, ctx: Context) -> Result:
    """Wait for a job that was still working. Answers when it is done, or after 45 seconds with how far it is."""
    return await follow(find(id), ctx)


@server.tool(title="Stop a job",
             annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False, open_world_hint=False))
async def stop_job(id: str, ctx: Context) -> Result:
    """Stop a job that is still working. Nothing half finished is kept."""
    job = find(id)
    job.stop()
    return await follow(job, ctx)


def main():
    try:
        server.run()
    finally:
        for job in helper.JOBS.values():
            job.stop()
        helper.Files.clear()


if __name__ == "__main__":
    main()
