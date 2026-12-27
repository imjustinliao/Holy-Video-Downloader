# Holy Video Downloader

[![An angel from a fresco with a gold halo, beside a field for the link](site/card.png)](https://imjustinliao.github.io/Holy-Video-Downloader/)

Paste a link or drop your files. Save them in any format you need.

- **Download** video or sound from YouTube, Instagram, TikTok, X, Reddit and [many more](https://github.com/yt-dlp/yt-dlp/blob/master/supportedsites.md).
- **Convert** your own videos, sound and pictures, one or hundreds at a time.
- **Resize** from 25% to 4×, or to 480p, 720p, 1080p or 4K.
- **Cut** a piece out, or **fit** a file in 10, 25 or 100 MB.
- **Zip and unzip**, turn pictures into a PDF, a PDF into pictures, or a video into a still.

An experiment. Sites change often, so some links will fail on some days.

## Start

**Mac or Linux**, in Terminal:

```bash
curl -fsSL https://imjustinliao.github.io/Holy-Video-Downloader/start.sh | sh
```

**Windows**, in PowerShell:

```powershell
irm https://imjustinliao.github.io/Holy-Video-Downloader/start.ps1 | iex
```

It opens in your browser. Copy a link anywhere, press **Save**, and the video is saved. New here? Press the small print on the angel to try it with the first YouTube video. (Some browsers ask before they let the page read what you copied.) To use it from a phone, press “Use on your phone” on the computer and scan the code; both have to be on the same Wi-Fi. Files are saved in your Downloads folder. You paste the line once: after that the helper starts by itself when you sign in, and you can bookmark http://localhost:4873. To stop that, run the line with `| sh -s -- off` at the end (Windows: set `$env:HOLY_OFF = 1` first).

There is also a [browser extension](https://imjustinliao.github.io/Holy-Video-Downloader/guides/browser-extension/) for Chrome, Edge, Brave and Firefox: right-click to save.

## Use it from your AI

Ask Claude, Cursor, VS Code or any other app that speaks [MCP](https://modelcontextprotocol.io): *“Save this video as MP3”*, *“Cut 0:30 to 0:45 out of it”*, *“Make these three files fit in 25 MB”*. It works on its own, so the page doesn't have to be open.

It needs [uv](https://docs.astral.sh/uv/getting-started/installation/), which you already have if you have started the page before.

**Claude Code**, in Terminal:

```bash
claude mcp add --scope user holy-video-downloader -- uvx --refresh --from https://imjustinliao.github.io/Holy-Video-Downloader/app.tar.gz holy-agent
```

**Most other apps**, such as Claude Desktop and Cursor, in their MCP settings:

```json
{
  "mcpServers": {
    "holy-video-downloader": {
      "command": "uvx",
      "args": ["--refresh", "--from", "https://imjustinliao.github.io/Holy-Video-Downloader/app.tar.gz", "holy-agent"]
    }
  }
}
```

VS Code calls the first line `"servers"` instead of `"mcpServers"`. If an app says it can't find `uvx`, run `which uvx` (`where.exe uvx` on Windows) and use that full path as the command. It has to be an app on your computer: a chat in the browser can't reach it.

- It fetches the newest version each time it starts, because sites change often.
- Files go to your Downloads folder. To choose another, add `"env": {"HOLY_FOLDER": "/full/path"}` next to `"args"`.
- An agent can't use your sign-in unless you allow it, with `"env": {"HOLY_SIGNIN": "chrome"}` (or safari, firefox, edge, brave).
- An agent can read any file you could when you ask it to convert one, and it never changes the original.

## Formats

| | |
|---|---|
| Video | MP4, MOV, MKV, WebM, AVI, GIF (up to 30 seconds) |
| Audio | MP3, M4A, WAV, FLAC, OGG, Opus |
| Image | JPG, PNG, WebP, AVIF, ICO, PDF |
| Zip | pack anything, unpack ZIP and TAR |

It reads far more than it writes: anything ffmpeg can play, plus HEIC photos from an iPhone, TIFF, BMP and PDF. It doesn't convert documents such as Word files.

Making something larger doesn't add detail that wasn't there. Converted pictures leave out hidden details such as where a photo was taken.

MP4 and MOV are always made to play everywhere. Above 1080p that usually means converting, which takes a while.

## How it works

The website is only a page. The work is done by a small helper on your own computer: [yt-dlp](https://github.com/yt-dlp/yt-dlp) downloads, and [ffmpeg](https://ffmpeg.org), [Pillow](https://python-pillow.org) and [pdfium](https://pdfium.googlesource.com/pdfium/) convert. There is no server of ours, so nobody sees your links or your files.

- Only the helper's own page can talk to it. Requests from other websites are refused.
- Phone use is off until you turn it on. Then a phone needs the key in the code, which changes every time. It's plain HTTP on your own network, so don't turn it on over public Wi-Fi.
- Some posts are only shown to signed-in people. If you choose a browser when asked, yt-dlp reads that browser's cookies on your computer and sends them only to the site you are downloading from.
- It doesn't get around copy protection (DRM).
- The public website counts visits with Google Analytics. The page on your own computer doesn't, and your links and files are never sent.

Everything it adds is in `~/.holy-video-downloader`, plus [uv](https://docs.astral.sh/uv/), the tool that runs it, and one small auto-start entry. To remove it, turn the auto-start off (see [Start](#start)), then delete the folder.

## Make it yours

Fork it, change it, ship your own twist. The licence is MIT: do what you like, just keep the copyright line.

1. Fork this repo.
2. In your fork: Settings, Pages, set Source to "GitHub Actions". Then open the Actions tab and allow workflows.
3. Push a change. Your site goes up at `https://your-name.github.io/Holy-Video-Downloader/`, and its start line installs *your* version.

Fixes and ideas are welcome here too: open an issue or a pull request. Small ones are easiest to say yes to.

## Work on it

```bash
uv run --script helper/helper.py       # the player, at http://localhost:4873
uv run --script tests/test_helper.py   # the tests, which don't touch any real site
uv run --script tests/test_agent.py    # the same for the MCP server, helper/agent.py
```

Add `?public` to the address to see the page as GitHub Pages shows it.

## Please

Only save what you have the right to keep: your own work, work with an open licence, or what the site and your law allow.

Built by [Justin Liao](https://imjustinliao.com), on [X](https://x.com/imjustinliao) and [GitHub](https://github.com/imjustinliao).

The code is under the MIT licence. These parts have their own:

- **The angels** (`site/art`, and `site/card.png`) are by Melozzo da Forlì, about 1480. They are cut from a [photograph by Alvesgaspar](https://commons.wikimedia.org/wiki/File:Angels_Melozzo_(Pinacoteca_Vaticano)_1.jpg), so they stay under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
- **The paper** (`site/paper`) is made from a [blue sheet of the 1600s](https://clevelandart.org/art/2019.3) at the Cleveland Museum of Art, released under CC0.
- **The classics** (`site/classic`) are in the public domain, from Wikimedia Commons: [Hanno the elephant](https://commons.wikimedia.org/wiki/File:Raffaello_Sanzio_(school_of)_-_The_Elephant_Hanno_-_Google_Art_Project.jpg) by Raphael's workshop, [Scott's phonautograph](https://commons.wikimedia.org/wiki/File:Phonautograph_-_Scott_1859.jpg), [Roundhay Garden Scene](https://commons.wikimedia.org/wiki/File:Roundhay_Garden_Scene_(1888).webm) and [the view from Niépce's window](https://commons.wikimedia.org/wiki/File:View_from_the_Window_at_Le_Gras,_Joseph_Nic%C3%A9phore_Ni%C3%A9pce.jpg).
- **The site logos** (`site/sites.svg`) come from [Simple Icons](https://simpleicons.org), CC0. The marks belong to their owners, who have nothing to do with this project.
- **The typefaces** are [Jost](https://github.com/indestructible-type/Jost) and [Reenie Beanie](https://fonts.google.com/specimen/Reenie+Beanie), under the SIL Open Font License.

The launch film in `site/film` is shared under CC BY-SA 4.0, with the credits shown beside it on the site.
