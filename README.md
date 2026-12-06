# YouTube Lite - a Kodi video add-on

A small Kodi add-on that browses YouTube and plays videos: trending, search
with paging, channels, playlists, and playback of any video URL or ID.

It needs **no API key, no sign-in and no extra Python packages**. It talks to
the same JSON endpoints the YouTube web and iOS clients use (InnerTube) with
`urllib` from the standard library, and hands the stream to Kodi's
`inputstream.adaptive` (DASH), or a single MP4 file when DASH is not offered.

## Layout

The add-on lives in `plugin.video.youtubelite/`, a folder named after the
add-on id, because that is the single top-level folder Kodi expects inside the
zip.

| Path | What it does |
| --- | --- |
| `plugin.video.youtubelite/addon.xml` | add-on manifest: id `plugin.video.youtubelite`, Kodi 19+ |
| `plugin.video.youtubelite/default.py` | entry point Kodi calls |
| `plugin.video.youtubelite/resources/lib/plugin.py` | routing, menu pages, listing, playback resolution |
| `plugin.video.youtubelite/resources/lib/innertube.py` | InnerTube client: `search`, `browse`, `player` |
| `plugin.video.youtubelite/resources/lib/extract.py` | walks a JSON answer and picks up videos, channels, playlists and the next-page token |
| `plugin.video.youtubelite/resources/lib/kodi.py` | Kodi API helpers and settings |
| `plugin.video.youtubelite/resources/settings.xml` | quality, client, language and region settings |
| `build.py` | packs the folder into `plugin.video.youtubelite.zip` |
| `.github/workflows/build-addon.yml` | builds the zip on GitHub and commits it back |

Menu: **Trending**, **Search**, **Open channel, playlist or video**, **Settings**.
The last one takes `https://www.youtube.com/watch?v=…`, `youtu.be/…`, a
`/channel/UC…`, a `list=…` playlist, a bare 11-character video id, a `UC…`
channel id, or any text (which becomes a search).

## Make the zip

Any of these produces `plugin.video.youtubelite.zip`, which holds the folder
`plugin.video.youtubelite/` with `addon.xml` directly inside it:

- **On a computer:** run `python3 build.py` in this folder.
- **On a phone:** in the Files app, long-press the `plugin.video.youtubelite`
  folder and choose **Compress**. The name of the zip does not matter to Kodi.
- **On GitHub:** the zip is built by `.github/workflows/build-addon.yml` on
  every push to `main` and committed back to the repository root, so it is at
  <https://github.com/saltytony0/plugin.video.youtubelite> as
  `plugin.video.youtubelite.zip` — open it and tap **Download raw file**.

## Install in Kodi

1. Get the zip onto the Kodi device: download it in its browser from
   <https://github.com/saltytony0/plugin.video.youtubelite>, or copy it over
   (a USB stick, a network share, the Downloader app on Fire TV).
2. In Kodi: **Add-ons → Install from zip file**, then pick the zip.
3. Allow add-ons from unknown sources first if Kodi asks
   (**Settings → System → Add-ons → Unknown sources**).
4. Open **Add-ons → Video add-ons → YouTube Lite**.

For development, copy `plugin.video.youtubelite/` to
`~/.kodi/addons/plugin.video.youtubelite` (or `%APPDATA%\Kodi\addons\...` on
Windows) instead, which lets you edit the files in place. Kodi's log
(**Settings → System → Logging**) shows anything the add-on reports, prefixed
`[YouTube Lite]`.

## Settings

- **Highest video quality**: caps progressive MP4 picks at 480p–2160p, or Best
  available. DASH playback adapts to the display instead.
- **YouTube client to ask for streams**: Auto (iOS, then Android VR, then Web),
  or one client only. If playback stops working, try another one here first.
- **Interface language** and **region**: used for titles and for trending
  (`GB`, `US`, `DE`, …).

## Known limits

- No sign-in, so no subscriptions, history or likes; private and
  members-only videos do not play.
- Age-restricted videos usually need a signed-in session and are reported as
  such instead of playing.
- YouTube's internal endpoints and renderer names change from time to time.
  When a page comes back empty, the fix is usually in `extract.py` (parsing)
  or the client versions in `innertube.py`.
- Live streams play only if a DASH/HLS manifest comes back for them.
