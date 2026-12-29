# Building Unbound Frequency HQ 3.0 on Windows

You need 64-bit Python 3.12.

## Run from source

```bat
py -3.12 -m pip install -r hq-windows\requirements.txt
py -3.12 hq-windows\unbound_hq.py
```

## Tests

```bat
py -3.12 -m unittest discover -s hq-windows -p "test_*.py" -v
```

## Packaged EXE

From `hq-windows`:

```bat
build.bat
```

Or:

```bat
py -3.12 branding.py
py -3.12 -m PyInstaller --noconfirm --clean hq.spec
```

The executable appears under `dist\Unbound-Frequency-HQ.exe`. The spec bundles `artwork` and the imageio-ffmpeg binary, and excludes unused Qt modules (WebEngine, 3D, Quick, Charts, Multimedia and similar).

## ffmpeg licence

Video export uses the FFmpeg binary shipped by `imageio-ffmpeg`. That binary is typically built with GPL components such as libx264. Redistributing the HQ EXE therefore redistributes FFmpeg. Keep the imageio-ffmpeg / FFmpeg licence notices with any public Windows build, and do not describe the EXE as containing only MIT/BSD code. HQ itself does not modify FFmpeg; it invokes the bundled executable.

## Cover-art migration

Before staff upload release covers, run `supabase/migrations/20261229_cover_art.sql` in the private Supabase SQL Editor. The migration adds `uf_managed_releases.cover_path` and the private `uf-private-covers` bucket with staff RLS.

## What changed in 2.6

- `aero.py` / `aero_shell.py`: Aero glass theme, dashboard and now-playing bar.
- `artwork/`: bundled artist images used when a release has no uploaded cover.
- `cover_art.py`: private cover validation, cache and fallbacks.
- `release_calendar.py`: month view, DistroKid lead time and startup reminders.
- `media_keys.py`: Windows media keys with in-app shortcut fallback.
- Full-screen visualiser styles live in `wav_visualizer.py`.
