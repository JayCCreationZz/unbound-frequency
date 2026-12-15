# Unbound Frequency — content and features guide

The existing GitHub Pages site is retained. The label expansion is additive.

## Public pages
- `artists.html` — eight artists, four official and four in development.
- `artists/*.html` — eight dedicated artist URLs, biographies and lore.
- `radio.html` — four artist channels with a Web Audio API preview visualiser.
- `listen.html` — original listening stations and music platform links.
- `releases.html` — discography/project archive and release date status.
- `news.html` — label announcement hub, currently with evergreen editorial content.
- `lore.html` — interactive, separate artist lore archives.
- `press.html` — download text-format artist EPKs.
- `merch.html` — conceptual merchandise gallery (not an online shop).
- `newsletter.html` — opt-in newsletter preparation page (not collecting addresses).
- `join.html` — existing artist applications via Formspree.
- `privacy.html`, `cookies.html` — legal notices.

## Shared files
- `artists-data.js`: the editorial source of truth for artist bios, releases, image paths, official music links and lore.
- `label-expansion.js`: page rendering, archive interaction, filters, download EPKs and sharing.
- `label-expansion.css`: new page layouts; `full-horror-type.css` preserves the requested type styling.
- `radio-player.js`: audio player and real frequency analyser, only for audio provided with distribution rights.
- `application-config.js`: Formspree endpoint, not a secret. Do not store credentials in GitHub.
- `sitemap.xml`: public URL list.

## Completing the catalogue
The current catalogue includes established release/project names, not complete verified tracklists. Before publishing a release date, tracklist, store URL, ISRC or pre-save link:
1. Confirm against the artist's actual release metadata or DistroKid.
2. Add the relevant record under that artist's `catalog` array in `artists-data.js`.
3. Distinguish officially distributed music from projects created but not published.
4. Do not conflate the separate musical universes.

## Radio
Add a legally shareable MP3 preview to:
`audio/the-blackwood-institute.mp3`, `audio/the-unclaimed-show.mp3`,
`audio/sons-of-ragnarok.mp3`, or `audio/when-the-demons-call.mp3`.
The player does not bypass DRM or attempt to capture Spotify, Apple Music or Amazon Music playback.
No audio preview files have been committed by this expansion.

## Newsletter
Not active. Before collecting addresses, connect a dedicated mailing service with:
- explicit opt-in and consent records;
- privacy notice and controller contact details;
- unsubscribe controls and working deletion process;
- a separate dedicated list, never the artist-application Formspree inbox.
Don't change the disabled form into a working one without these elements.

## Applications
Artist applications use `https://formspree.io/f/mqpbbrae`.
Confirm the destination and notification settings in the Formspree dashboard.
Maintain spam filtering, secure access, appropriate retention and an updated privacy notice.
Never publish private applications or visitor email addresses in this repository.

## Commerce
Merchandise is a showcase, not a checkout. Do not add prices or make sales until the operator confirms inventory, fulfilment, returns, tax and payment processing.

## Legal and branding
Unbound Frequency's legal operator and a dedicated privacy contact remain outstanding in `privacy.html`.
Existing artist biography canon, including Malachar→Kriminal and Mortessa→Deliria, is preserved.
The current horror typography remains in sitewide CSS, but can be reduced on long text if readability requires it.

## Domain
These URLs assume `https://jayccreationzz.github.io/unbound-frequency/`.
If the site moves to a custom domain, update canonical URLs, Open Graph tags, EPK URLs and sitemap.
