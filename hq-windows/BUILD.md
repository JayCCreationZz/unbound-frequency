# Building Unbound Frequency HQ 2.6 on Windows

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

From the repository root:

```bat
py -3.12 hq-windows\branding.py
py -3.12 -m PyInstaller --noconfirm --clean --onefile --windowed --name Unbound-Frequency-HQ --icon hq-windows\uf-hq.ico --add-data "hq-windows\artwork;artwork" --collect-submodules tusclient --collect-all soundfile --collect-submodules pygame hq-windows\unbound_hq.py
```

The executable appears under `dist\Unbound-Frequency-HQ.exe`. Bundle the `artwork` folder so roster fallback covers are available offline.

## Cover-art migration

Before staff upload release covers, run `supabase/migrations/20261229_cover_art.sql` in the private Supabase SQL Editor. The migration adds `uf_managed_releases.cover_path` and the private `uf-private-covers` bucket with staff RLS.

## What changed in 2.6

- `aero.py` / `aero_shell.py`: Aero glass theme, dashboard and now-playing bar.
- `artwork/`: bundled artist images used when a release has no uploaded cover.
- `cover_art.py`: private cover validation, cache and fallbacks.
- `release_calendar.py`: month view, DistroKid lead time and startup reminders.
- `media_keys.py`: Windows media keys with in-app shortcut fallback.
- Full-screen visualiser styles live in `wav_visualizer.py`.
