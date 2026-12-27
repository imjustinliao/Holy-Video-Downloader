# Holy Video Downloader: gets the newest version and turns the helper on.
# Everything it adds lives in ~/.holy-video-downloader, plus uv (the tool that
# runs it) in ~/.local/bin if you don't have uv yet.
$ErrorActionPreference = 'Stop'

$from = if ($env:HOLY_FROM) { $env:HOLY_FROM } else { 'https://imjustinliao.github.io/Holy-Video-Downloader' }
$dir = if ($env:HOLY_HOME) { $env:HOLY_HOME } else { Join-Path $HOME '.holy-video-downloader' }

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    $bin = Join-Path $HOME '.local\bin'
    if (-not (Test-Path (Join-Path $bin 'uv.exe'))) {
        Write-Host 'Getting uv, the tool that runs the helper...'
        powershell -NoProfile -ExecutionPolicy Bypass -Command 'irm https://astral.sh/uv/install.ps1 | iex'
    }
    $env:Path = "$bin;$env:Path"
}

New-Item -ItemType Directory -Force $dir | Out-Null
Write-Host 'Getting the newest version...'
$pack = Join-Path $dir 'app.tar.gz'
Invoke-WebRequest -UseBasicParsing "$from/app.tar.gz" -OutFile $pack
# Stop a helper that is already running from this folder, so the new one can start.
Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
    Where-Object { $_.ProcessId -ne $PID -and $_.CommandLine -like "*$dir*helper.py*" } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
foreach ($old in 'helper', 'site') {
    $path = Join-Path $dir $old
    if (Test-Path $path) { Remove-Item -Recurse -Force $path }
}
& "$env:SystemRoot\System32\tar.exe" -xzf $pack -C $dir
if ($LASTEXITCODE -ne 0) { throw 'The download could not be unpacked.' }
Remove-Item $pack

# Sites change often, so yt-dlp is brought up to date at every start.
$options = if ($env:HOLY_NO_OPEN) { @('--no-open') } else { @() }
$helper = Join-Path $dir 'helper\helper.py'
# $env:HOLY_OFF = 1 before the line turns the auto-start off again.
if ($env:HOLY_OFF) { uv run -q --script $helper --autostart off; return }
if ($env:HOLY_AUTOSTART -ne '0') {
    uv run --upgrade --script $helper --autostart on @options
    if ($LASTEXITCODE -eq 0) { return }
    Write-Host "It can't start by itself here, so keep this window open."
}
uv run --upgrade --script $helper @options
