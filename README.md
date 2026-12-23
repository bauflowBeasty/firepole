# Firepole

Firepole downloads videos from YouTube, TikTok, Instagram, X, Facebook, Reddit and many other
sites. Paste a link, press Download, and the video lands in your Videos folder.

![Firepole main window](docs/screenshot.png)

## Download

1. Open the [Releases](../../releases/latest) page.
2. Download `Firepole-<version>-win64.zip`.
3. Unzip it anywhere, for example on a USB stick, and run `Firepole.exe`.

There is nothing to install. The zip already contains everything Firepole needs, including
yt-dlp and FFmpeg. Firepole runs on Windows 10 and 11 (64-bit).

Windows SmartScreen may warn you the first time because the app is not signed. Choose
**More info**, then **Run anyway**.

## Features

- A download queue with a progress bar, speed and time left for every video.
- Best quality by default, or pick 4K, 1440p, 1080p, 720p, 480p or audio only (MP3) for each link.
- Pause and resume any download, or the whole queue.
- Download several videos at once, with a limit you choose, or one at a time.
- A speed limit for the whole queue.
- Schedule a download for a later date and time.
- A default download folder, plus a different folder for any single video.
- Keeps running next to the clock when you close the window, or quits completely. You decide.
- Unfinished downloads continue the next time you open Firepole.
- Updates its download engine from Settings when a site changes.
- English and Spanish.

## Usage

1. Copy the address of a video in your browser.
2. Paste it into the link field. Choose a quality if you want something other than the default.
3. Press **Download**, or the clock button to schedule it.

Finished videos appear under **Finished**. Use **Show in folder** to open the file's location.

If a site stops working, open **Settings** and press **Update download engine**.

## Supported sites

Firepole uses [yt-dlp](https://github.com/yt-dlp/yt-dlp), so it works with
[every site yt-dlp supports](https://github.com/yt-dlp/yt-dlp/blob/master/supportedsites.md).
Private videos, and videos that need you to sign in, are not supported.

## Run from source

You need Python 3.15 and Git.

```powershell
git clone <repository-url>
cd firepole
python -m venv .venv
.venv\Scripts\activate
pip install -e .[dev]
python scripts/fetch_tools.py
python scripts/build_translations.py
python -m firepole
```

`fetch_tools.py` downloads pinned versions of yt-dlp and FFmpeg into `tools/` and checks their
SHA-256 checksums. The folder is not tracked by Git. To move to newer tools, change the versions
at the top of the script.

## Build the portable zip

```powershell
python scripts/build.py
```

The result is `dist/Firepole-<version>-win64.zip`. The script fetches the tools if `tools/` is
missing, compiles the translations, runs PyInstaller and zips the result.

## Release process

1. Update `__version__` in `src/firepole/__init__.py`.
2. Commit, then tag the commit with the same version: `git tag v0.2.0`.
3. Push the tag: `git push origin v0.2.0`.

GitHub Actions checks that the tag matches the version, runs the tests, builds the zip and
publishes it on the Releases page.

## Contributing

Read [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) for the architecture, coding rules and the
checks every pull request must pass. All changes go through a pull request.

## Legal note

Only download videos you have the right to download: your own, those under a free license, or
those whose owner allows it. Many sites forbid downloading in their terms of service. You are
responsible for how you use Firepole.

## License

Firepole is free software under the [GNU General Public License v3.0](LICENSE).

It is built on:

- [yt-dlp](https://github.com/yt-dlp/yt-dlp) (Unlicense) for downloading.
- [FFmpeg](https://ffmpeg.org) (GPL) for merging video and audio and converting to MP3.
- [PySide6](https://doc.qt.io/qtforpython-6/) (LGPL) for the interface.
- [QFluentWidgets](https://qfluentwidgets.com) (GPL-3.0) for the Windows 11 style controls.
