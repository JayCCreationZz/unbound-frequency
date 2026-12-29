# UNBOUND FREQUENCY HQ 3.1 — Windows 10/11

## New in HQ 3.1 — visualiser and movable player

- The Qt visualiser runs at 60 fps with log-frequency bands, peak hold, beat pulses, cover-art colours and extra styles: terrain, ring, scope and starfield.
- Detach the visualiser into a frameless floating window (Ctrl+Shift+V or F8). Drag it, snap it to screen edges, keep it on top, lower opacity, or use picture-in-picture. Dock it back into the main area, a side strip, or a mini player above the now-playing bar.
- The packaged EXE no longer imports tkinter. Unused Qt Pdf/Qml/Quick/VirtualKeyboard binaries are stripped after Analysis.

## New in HQ 3.0 — Qt studio, stats and video export

- The desktop UI is rebuilt in PySide6. On Windows 10/11 HQ asks DWM for Mica/Acrylic glass and falls back to a solid Aero palette elsewhere.
- **Stats:** import a DistroKid Bank CSV/TSV (or the emailed zip). Rows are stored privately in `uf_distrokid_earnings` and deduped on re-import. The Stats page shows streams and earnings over time, top stores, tracks and countries, with artist and month filters. The dashboard shows a summary card.
- **Video export:** render any visualiser style to MP4 (H.264 + AAC) at 9:16 1080×1920 or 16:9 1920×1080, with an optional cover/title overlay and clip range. Export runs in the background and can be cancelled.
- Required SQL for this version: `supabase/migrations/20261229_cover_art.sql` and `supabase/migrations/20261229_distrokid_stats.sql`.
- ffmpeg is bundled through `imageio-ffmpeg`. That package redistributes an FFmpeg build; see BUILD.md for licence notes.

**A new native Windows edition, connected to your existing private Unbound Frequency Management Hall.** The original macOS HQ source was not available, so this is a new implementation rather than a byte-for-byte port.

## New in HQ 2.6 — Aero studio, covers, calendar and playback controls

- **Aero interface:** frosted-glass dashboard, sidebar, now-playing bar and Apple Music-style polish. Menus open from the top-right menu button or F10.
- **Release covers:** Owner and Editor can upload a JPG/PNG cover for each album from Artwork QA or the Release Planner. Covers stay in the private bucket `uf-private-covers`. Dashboard cards, the release shelf, now-playing bar and blurred background use the uploaded cover, then bundled artist art, then a generated fallback.
- **Required Supabase step:** run `supabase/migrations/20261229_cover_art.sql` once in the SQL Editor before uploading covers. Existing catalogue rows keep working without covers.
- **Full-screen visualiser:** F11 or the Full screen button; Esc leaves full screen. Styles: bars, waveform, radial, particles. Hide chrome for stream capture.
- **Release calendar:** Releases shows a month view of planned dates and DistroKid submission deadlines. Lead time defaults to 14 days and is configurable in the planner. HQ reminds you on startup; Windows toast notifications are used when available.
- **Playback keys:** Space play/pause, Left/Right previous/next, Up/Down volume. On Windows, hardware media keys control HQ even when another window is focused.

The updater treats 2.6.0 as newer than 2.5.0, so installing this build will not be offered a downgrade to the previous UI.

## New in HQ 2.5 — Reactive WAV Studio

Windows HQ now includes an **actual local WAV player and audio-reactive visualiser**.

- **Open WAV Studio** from the HQ toolbar, Dashboard quick actions or Tools menu.
- **Before uploading:** choose a WAV in the Upload Centre file queue and click **VISUALISE WAV**.
- **Private recordings:** select an existing WAV in Track Vault and click **WAV VISUALISER**. HQ authorises the request through the signed-in Supabase staff session, downloads the WAV into a temporary private file, and removes that temporary file when the visualiser closes.
- **Waveform:** a full-track amplitude overview with a moving playhead, contrasting already-played audio.
- **Reactive spectrum:** 40 logarithmic frequency bands driven by the *actual WAV's decoded samples* at the current playback position. The bars move with changing frequencies and loudness. The panel also marks sub-bass, bass, mids and treble.
- **Playback:** Start, Pause/Resume, Restart, Stop, volume, stereo/mono information, sample rate and time counter.
- Analysis is **bounded-memory** and only samples small sections of large tracks; it does not load entire studio masters into Python arrays.
- The visualiser is **not** an AI-generated or simulated animation. Frequency data comes from the selected WAV. It does not record audio from the Windows microphone or system output.
- Local WAV files are never uploaded; private vault WAVs remain in Supabase Storage except for the temporary file used for local listening. No music is made public.
- The first Windows playback test still requires a working computer audio device. The CI suite tests WAV decoding, spectrum data, window construction and Windows packaging, but cannot confirm how it sounds on your headphones or speakers.

**Formats:** WAV for reactive playback. Other accepted upload formats (MP3, FLAC, AIFF, M4A) retain their existing upload and private-preview functionality.

## New in HQ 2.4 — Built-in Update Checker

- In Windows HQ, choose **CHECK UPDATES** in the top toolbar or **Tools → Check for HQ updates**.
- The application reads GitHub's **latest successful Windows CI build that still has a downloadable artifact**. Failed runs and expired artifacts are excluded.
- Official GitHub Actions builds now contain their **exact 40-character commit SHA and application version**. The app compares this with the available artifact instead of guessing from a version label.
- If an update exists, HQ shows the installed and latest build IDs, the official artifact name, and the SHA-256 digest **for the ZIP artifact** when GitHub supplies one.
- Choose **Yes** to open the exact GitHub Actions run in your browser. Sign in to GitHub if asked, then select **Artifacts → Unbound-Frequency-HQ-Windows**.
- Close HQ, extract the download and replace your old `.exe`. No Git, PowerShell, or Python installation is required **for normal packaged EXE updates**.
- Updates are **never auto-installed**. This prevents an unverified download from replacing or running executable code. Local source builds without a stamped commit report that the current version is unknown.
- The app's Supabase authentication and all protected music data remain unchanged.

## What's new in HQ 2.3

**A calmer, more professional dark desktop interface** with the established UF monogram, consistent purple/accent colours, and restrained typography. This is a Windows UI refinement, not a public website redesign.

- **Branded application** — official-style UF taskbar icon, Windows EXE icon, and matching header identity.
- **Quick Switch (Ctrl+K)** — search for any of the nine HQ sections without hunting through navigation.
- **Refined data tables** — alternating row shades, sortable column headers, horizontal scrolling, better column padding, and stable selected-row handling after refresh.
- **Better workflow buttons** — predictable primary and secondary actions, aligned in a grid that avoids clipping on typical laptop screens.
- **Professional edit dialogs** — scrollable forms for long records, fixed Save/Cancel controls, consistent input styling and Escape to dismiss.
- **Private workspace protection** — no publish-on-upload action or bundled service credentials; authenticated staff permissions are still enforced by Supabase.
- **Windows GUI checks** — CI tests login scaffolding, sidebar navigation, sorting, the quick switcher, the edit dialog, and icon generation.

**Controls:** Ctrl+1–9 opens each module, Ctrl+K opens Quick Switch, and double-clicking a recording in Track Vault opens a temporary private preview. Use File → Sign Out when finished.

## What's new in HQ 2.1

- **Control-room shell:** fixed sidebar rather than nine cramped horizontal tabs; high-contrast dark-purple branding.
- **Clear button hierarchy:** purple primary actions, secondary actions and quiet utility buttons with hover and focus states.
- **Quick navigation:** Ctrl+1 through Ctrl+9, with persistent section highlights.
- **Dashboard:** live artist, release, track and review count cards, with one-click next actions.
- **Guided upload workflow:** choose artist/release, queue multiple files, remove one or clear all, confirm the private destination before uploading and track batch progress.
- **After upload:** automatically open Track Vault to review the newly uploaded private drafts.
- **Review workflow:** double-click a Track Vault row for a temporary private preview, or choose review/approval status.
- **Release preparation guard:** warns about missing or unapproved masters before exporting a *draft* DistroKid checklist.
- **Failure recovery:** preserves upload queue and restores the upload action when a background operation fails.

HQ retains its staff-only database policies, artist identities and separate lore. No audio is automatically released or uploaded to the public website.

## Studio features

| Module | Included |
|---|---|
| Dashboard | Artist roster, albums, private track counts and reviews |
| Upload Centre | Multiple WAV, FLAC, MP3, AIFF and M4A uploads, associate with artist/release |
| Private Track Vault | Filter by artist/title and approval stage; play through expiring signed URLs |
| Artist Manager | Add artists manually, then review and update internal genre, status and notes |
| Release Planner | Add albums manually for an existing or newly added artist, then edit production stages and dates |
| Applications | Read private applicant queue, update review status and notes |
| Tasks | Create and update work items, priorities, deadlines and statuses |
| DistroKid Release Prep | Download local release metadata manifest, view approval status |
| Artwork QA | Inspect local album cover JPG/PNG, validate 3000×3000 dimensions, and upload a private cover to a release |

**Publishing remains separate:** HQ uploads do not automatically send audio to DistroKid or post tracks publicly. Public listening continues on official streaming services.

## Add artists and albums manually

Owner and Editor accounts can add private catalogue records from Windows HQ. Reviewers can read the roster but cannot create artists or albums. These records stay in the private Supabase Management Hall; they are **not** published to the public website.

**Add an artist**
1. Open **Artists** (Ctrl+4) or choose **Tools → Add artist**.
2. Click **ADD ARTIST**.
3. Enter the artist name. Leave **Slug** blank to generate one from the name, or type a lowercase hyphenated slug.
4. Optionally add genre, status (`development` by default), a public HTTPS profile URL and private notes.
5. Click **SAVE CHANGES**. HQ writes the artist to `uf_managed_artists` and refreshes the roster, dashboard counts, Upload Centre artist list and album artist dropdown.

**Add an album**
1. Open **Releases** (Ctrl+5) or choose **Tools → Add album**. You can also select an artist on the Artists page and click **ADD ALBUM FOR SELECTED**.
2. Click **ADD ALBUM**.
3. Choose an existing artist, or choose **＋ Add a new artist…** to create the artist first. After that artist is saved, HQ reopens the album form with the new artist selected.
4. Enter the album title. Release type defaults to **album**; you can also choose single, EP or other.
5. Optionally set production stage, planned date, distributor, streaming URL and private notes.
6. Click **SAVE CHANGES**. HQ writes the release to `uf_managed_releases` and refreshes the Release Planner, Upload Centre album list and DistroKid Release Prep selector.

If the roster is empty, **ADD ALBUM** offers to add an artist first. Duplicate artist names/slugs and duplicate album titles for the same artist are rejected before saving.

## Official GitHub Releases (recommended for Windows EXE downloads)

The official Windows HQ release page is:
https://github.com/JayCCreationZz/unbound-frequency/releases/latest

- **v2.4.0** is the first published GitHub Release and includes a directly downloadable `Unbound-Frequency-HQ.exe` and `SHA256SUMS.txt`.
- GitHub Releases are a stable, versioned distribution location. Unlike temporary GitHub Actions artifacts, published release assets are not subject to normal Actions artifact expiry.
- Download the EXE, exit any running HQ instance, replace the old executable, and launch it. The private Supabase catalogue is unchanged.
- To publish a NEW version in the future, open **Actions → Publish Unbound Frequency HQ Windows Release → Run workflow** and enter an unused semantic version tag such as `v2.5.0`. The workflow builds the Windows EXE, runs offline tests and uploads it with its checksum.
- Never reuse an existing release version. GitHub Actions uses repository-scoped write permission to publish the release. The executable is not code-signed; the SHA256SUMS checksum verifies download integrity, not publisher identity or safety.
- GitHub Releases are for Windows application binaries. Music releases and public distribution remain separate from this workflow.

## Get the latest Windows executable

1. Go to [Build Windows HQ](https://github.com/JayCCreationZz/unbound-frequency/actions/workflows/build-windows-hq.yml).
2. Choose the most recent **successful** workflow run from `main`.
3. Under **Artifacts**, download `Unbound-Frequency-HQ-Windows`.
4. Unzip to obtain `Unbound-Frequency-HQ.exe`. On Windows 10/11, run the portable app.

Older build artifacts do not include the new studio tabs. Windows SmartScreen may flag a new unsigned application. Verify the repository and artifact before running.

## Owner and staff sign-in

Use the existing Supabase staff email and password already authorised in the Management Hall. No new user account is needed. If you cannot sign in, open [Management Hall](https://jayccreationzz.github.io/unbound-frequency/management.html) and change your Windows HQ password from its authenticated profile section.

The app does not persist passwords or API sessions on disk. A public `sb_publishable_` key is bundled, but the database/Storage RLS policies enforce staff permissions. Owner and editor upload; reviewer can read and review only the records allowed by database policy.

## Local development on Windows 10

From the project root in PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r hq-windows\requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s hq-windows -p "test_*.py" -v
.\.venv\Scripts\python.exe hq-windows\unbound_hq.py
```

To compile locally:

```powershell
.\.venv\Scripts\python.exe hq-windows\branding.py
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --onefile --windowed --name Unbound-Frequency-HQ --icon hq-windows\uf-hq.ico --add-data "hq-windows\artwork;artwork" --collect-submodules tusclient --collect-all soundfile --collect-submodules pygame hq-windows\unbound_hq.py
```

The executable appears under `dist\Unbound-Frequency-HQ.exe`.

## Security and practical limits

- Master audio is stored only in the **private** Supabase bucket `uf-private-masters`; upload actions create drafts. Download links expire after two minutes.
- TUS uses 6 MiB upload chunks but remains subject to the project's upload-size and storage quotas. Large WAV masters may require a paid storage tier or alternative object store.
- Artwork QA can inspect dimensions locally and, for Owner/Editor accounts, upload a private cover to `uf-private-covers`. Uploading a cover does not publish it to the website or DistroKid.
- Cover uploads need the SQL in `supabase/migrations/20261229_cover_art.sql`. Until that migration is applied, HQ keeps using bundled artist artwork.
- DistroKid release manifests contain only project/track metadata (no Supabase passwords or signed audio links).
- The applicant queue is distinct from the public Formspree inbox. Formspree has not been automatically synchronised.
- The Python desktop UI and its first live upload still require interactive testing on Windows. A green Windows CI build proves tests pass and an EXE was packaged, not that every Supabase operation has been used end to end.
- Automatic DistroKid distribution and native DAW waveform editing are **not implemented**.
- Supabase's anonymous permissions and RLS policies remain in place. Do not disable them.

## Development history

Original minimal Windows client: one track upload and basic catalogue playback.
HQ 2.0: nine-tab management studio with batch uploads, internal production workflow, review tools and local artwork validation.\nHQ 2.1: professional navigation shell, dashboard cards, guided uploads, improved action controls and review workflow.

Retain each band's separate lore and identities. The Blackwood Institute, The Unclaimed Show, Sons of Ragnarok and When The Demons Call are released; Saint Monroe, Necrostatic, Punjab Di Garj and The Gallows Saints remain in development.
