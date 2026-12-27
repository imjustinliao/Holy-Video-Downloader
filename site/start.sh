#!/bin/sh
# Holy Video Downloader: gets the newest version and turns the helper on.
# Everything it adds lives in ~/.holy-video-downloader, plus uv (the tool that
# runs it) in ~/.local/bin if you don't have uv yet.
set -eu

FROM="${HOLY_FROM:-https://imjustinliao.github.io/Holy-Video-Downloader}"
HOME_DIR="${HOLY_HOME:-$HOME/.holy-video-downloader}"

if ! command -v uv >/dev/null 2>&1; then
  if [ ! -x "$HOME/.local/bin/uv" ]; then
    echo "Getting uv, the tool that runs the helper..."
    curl -LsSf https://astral.sh/uv/install.sh | sh
  fi
  PATH="$HOME/.local/bin:$PATH"
fi

mkdir -p "$HOME_DIR"
echo "Getting the newest version..."
curl -fsSL "$FROM/app.tar.gz" -o "$HOME_DIR/app.tar.gz"
rm -rf "$HOME_DIR/helper" "$HOME_DIR/site"
tar -xzf "$HOME_DIR/app.tar.gz" -C "$HOME_DIR"
rm -f "$HOME_DIR/app.tar.gz"

# Sites change often, so yt-dlp is brought up to date at every start.
HELPER="$HOME_DIR/helper/helper.py"

# "sh -s -- off" turns the auto-start off again.
if [ "${1:-}" = "off" ]; then
  exec uv run -q --script "$HELPER" --autostart off
fi
if [ "${HOLY_AUTOSTART:-1}" = "1" ]; then
  uv run --upgrade --script "$HELPER" --autostart on "$@" && exit 0
  echo "It can't start by itself here, so keep this window open."
fi
exec uv run --upgrade --script "$HELPER" "$@"
