# Unbound Frequency HQ — Windows Edition (Portable EXE)

This is a **new Windows implementation**, not a compiled conversion of the original macOS HQ source (which was not present in the repository or available files). It connects to the **existing** Unbound Frequency Supabase Management Hall and shares the artist and release records.

## Current features

- Native Windows desktop interface (Python/Tkinter, packaged as a portable `.exe`).
- Staff login using Supabase Auth email and password; RLS checks membership on the backend.
- Read the **eight official/developing artists** from the same database as the web Management Hall.
- Select an artist and release, then upload `.wav`, `.flac`, `.mp3`, `.aiff`, `.aif` or `.m4a` files.
- Upload via **6 MiB TUS chunks** to the private bucket `uf-private-masters` (not to public GitHub Pages).
- Store track title, associated artist/release, original filename, format and file size.
- Browse private track records. Open a 120-second signed listening link.
- Records begin in **draft**; uploading **never** submits to DistroKid or makes music public.
- Owner/editor can upload; reviewer has read access only. Roles are enforced by database policies.

## Download the Windows EXE

1. Go to **GitHub → Actions → Build Unbound Frequency HQ for Windows**.
2. Open the most recent **successful** run.
3. Under **Artifacts**, download **Unbound-Frequency-HQ-Windows**.
4. Extract `Unbound-Frequency-HQ.exe` from the ZIP on Windows 10/11.
5. Open it. Windows SmartScreen may warn about an unsigned independent app; inspect the GitHub source before proceeding.

Executable builds run on `windows-latest`, since PyInstaller **cannot cross-compile** a Windows executable on Linux. The build workflow pins Python dependencies and outputs a single portable EXE.

## Owner login

The Windows application uses **email + password** rather than the browser-only Magic Link flow. Your verified Supabase owner account already exists; if it was created using magic links, first establish a password while authenticated in the Management Hall, or through a properly configured Supabase password recovery flow. Never share passwords or magic-link tokens in chat. Passwords and session tokens are never written to disk by this app.

Login: your authorised Supabase staff email.

The project URL and `sb_publishable_` API key in this source are intentionally **public**. Access to track metadata and masters is controlled by Supabase Row Level Security and private Storage policies. A desktop executable does not hide API keys.

## Upload limits and storage costs

Supabase has project-level upload-size and storage quotas; WAV masters can easily exceed the configured per-file limit. **TUS chunking alone does not bypass plan limits**. Confirm the account's maximum file size and quota before importing large discographies. Audio files remain private, with only signed, expiring preview links exposed when requested.

## Implementation notes

- Supabase migration: `unbound_hq_windows_private_track_vault`.
- New private table: `public.uf_master_tracks`.
- New private bucket: `uf-private-masters`, not public.
- Existing Management Hall roles are preserved; no service-role credentials embedded.
- This is **v0.1**. Audio player is handled by the browser via a short-lived signed URL; waveform editing, artwork validation and DistroKid API publication are not included.
- DistroKid release submission remains a separate, manual, authorised process.
- The app currently requires an internet connection. It does not yet perform offline editing or persistent resumable sessions across app restarts.

## Local development

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\activate
pip install -r hq-windows\requirements.txt
python hq-windows\unbound_hq.py
```

Build locally on Windows with `pyinstaller --onefile --windowed --name Unbound-Frequency-HQ hq-windows/unbound_hq.py`.

## QA checklist

- Confirm only an authenticated staff account can read the artist and track lists.
- Confirm a non-staff account cannot read or upload.
- Check upload of a small test track, track metadata and signed playback.
- Verify no test audio is accidentally published on GitHub Pages.
- Confirm errors for unsupported files and missing permission are clear.
- Check the Windows Actions build and run the EXE on a genuine Windows 10/11 machine.

**Do not treat a successful CI build as proof that Supabase login, real audio uploads and Windows display were end-to-end tested.** Those require a live authorised account, suitable test file and Windows desktop.
