# Unbound Frequency — Interactive features (December 2026)

These features are added to the existing public GitHub Pages repository without replacing the eight-artist roster, canon, streaming links, biographies, legal pages or form integration.

| URL | Purpose | Implementation |
|---|---|---|
| `frequency-machine.html` | Discover verified published tracks by artist/sound | Live client-side random selector; external streaming link |
| `record-collection.html` | Flip album artworks, see known tracks, save favourites | Browser-only localStorage key `uf-records-v1` |
| `promo-studio.html` | Generate social artwork in 3 formats, export PNG | In-browser Canvas; uses existing site art |
| `transmissions.html` | Solve eight artist-specific lore questions | User-controlled browser-only progress `uf-transmissions-v1` |
| `launch-centre.html` | Browse known release dates and TBA projects | Countdown/calendar downloads only after a confirmed future date |
| `management.html` | Safe owner gateway to provider sign-in pages | **Not** a secure management dashboard. Private operations stay in their providers. |

Core modules: `experience-discovery.js`, `experience-promo.js`, `experience-operations.js`, `experiences.css`. Their data source is `artists-data.js`. The public homepage links to all six pages.

## Artist / catalogue policy
The four published artists remain TBI, TUS, SOR and WTDC. Saint Monroe, Necrostatic, Punjab Di Garj and The Gallows Saints remain developing artists. Their universes are independent. Necrostatic's transformations are Malachar → Kriminal and Mortessa → Deliria.

Only verified, recorded catalogue tracks are recommended. No future release dates, track titles or streaming links are invented.

## Privacy
The favourites and transmissions buttons store non-sensitive preferences locally in the visitor's own browser only after direct use. Cookie and privacy notices have been updated. These features do not create public accounts or copy data to the label.

## Operational limitations
- GitHub Pages is public static hosting. Do **not** put contracts, applicant data, passwords or unreleased recordings in it.
- Management needs a separate authenticated private application/backend before any private dashboard can go live.
- PNG studio exports are generated in the user's browser, using the artist images already hosted on the same origin.
- A release countdown and calendar download appear only after a verified future date has been added to the catalogue.
- All full songs play on their official streaming platforms, not from the public GitHub repo.

## Review
Open the six pages from the home page and verify mobile layout, fav/save interactions, lore code puzzles, PNG downloads, external account links, and release status. GitHub Pages deployment must complete before changes appear publicly.
