# Unbound Frequency — Phase 1 Verification & Asset Register

Last checked: **16 December 2026**. This audit describes what was independently checked and what still needs official source material. It does not certify that the label's complete DistroKid catalogue has been imported.

## Existing artist roster — preserved

| Artist | Status | Repository art |
| --- | --- | --- |
| The Blackwood Institute | Official | `assets/the-blackwood-institute.webp` |
| The Unclaimed Show | Official | `assets/the-unclaimed-show.webp` |
| Sons of Ragnarok | Official | **Missing approved original.** `assets/sons-of-ragnarok.webp` not in repository. |
| When The Demons Call | Official | `assets/when-the-demons-call.webp` |
| Saint Monroe | Development | `assets/saint-monroe.webp` |
| Necrostatic | Development | `assets/necrostatic.webp` |
| Punjab Di Garj | Development | `assets/punjab-di-garj.webp` |
| The Gallows Saints | Development | `assets/the-gallows-saints.webp` |

All seven present images were confirmed in the GitHub repository tree; no files were replaced or restyled during this phase. The missing Sons of Ragnarok artwork must be the **previously approved original**, not a generated replacement or an unapproved alternative. Existing cards show an explicit pending message instead of pretending substitute art is official. Upload the approved image to `assets/sons-of-ragnarok.webp` and change the corresponding `art` field in `artists-data.js` only after the uploaded file exists.

## Verified DistroKid HyperFollow pages

| Artist | Release | Page |
| --- | --- | --- |
| The Blackwood Institute | The Hollow Saint | https://distrokid.com/hyperfollow/theblackwoodinstitute/the-hollow-saint |
| The Blackwood Institute | Ashcroft: The Ward 9 Files | https://distrokid.com/hyperfollow/theblackwoodinstitute/ashcroft-the-ward-9-files |
| The Blackwood Institute | The Blackwood Manor Tapes | https://distrokid.com/hyperfollow/theblackwoodinstitute/the-blackwood-manor-tapes |
| The Unclaimed Show | No Refunds For The Dead | https://distrokid.com/hyperfollow/theunclaimedshow/no-refunds-for-the-dead |
| The Unclaimed Show | The Seventh Curtain | https://distrokid.com/hyperfollow/theunclaimedshow/the-seventh-circle |
| The Unclaimed Show | The Audience Is Missing | https://distrokid.com/hyperfollow/theunclaimedshow/the-audience-is-missing |

The public page title and artist matched in each case. The **Seventh Curtain** public URL uses `the-seventh-circle`; this is intentional and was checked against the displayed page title. DistroKid HyperFollow can contain previews and outbound streaming links; it is not a generic full-album embed API.

The DistroKid page for **Ashcroft: The Ward 9 Files** states **10 November 2026**. Other release dates were not inferred from URL slugs.

## Current catalogue completeness

- **Eight** artists remain in `window.UF_ARTISTS`.
- **Twenty-two** artist catalogue entries after merging five newly verified DistroKid-only titles; one previously known title received its DistroKid link.
- **Five** existing releases have track-by-track listings in the website data, comprising **39** previously storefront-verified tracks. Those tracks were retained, not recreated.
- Releases without full track metadata are explicitly labelled as pending; no fabricated tracklists, release dates or pre-save links.
- Songs by Sons of Ragnarok and When The Demons Call retain their existing Amazon Music discovery links; **no matching HyperFollow release page was independently identified** during this phase.
- The Supabase private management database was reconciled to the 22 public catalogue records without importing private applicant data or overwriting private artist notes.

### Verification limitations and follow-ups

The complete release list requires reviewing the owner's DistroKid **My Music / HyperFollow dashboard**. Public search results are not a reliable exhaustive catalogue, particularly for recent or hidden releases. To finish the original-asset and full-discography objective, supply the previously approved Sons of Ragnarok cover file and review the full artist-by-artist DistroKid listings.

## Canon and preservation rules

Keep all eight music universes separate; no crossovers. Necrostatic's Malachar → Kriminal and Mortessa → Deliria are transformations of **two** band members, not extra people. The Gallows Saints motto remains *Four names. Four souls. Not for sale.* Do not rewrite user-approved artist artwork, identities or biographies to make entries look complete.

## Listening and mobile behaviour

- The canonical listening URL is `radio.html`; old `listen.html` redirects there.
- The original experimental listening code is preserved in `listen-legacy.html` for archival/reference purposes.
- Released artist pages deep-link to `radio.html?artist=<slug>#distrokid-stations`.
- The site has mobile navigation on the shared `uf-top` pages, while the homepage retains its existing independent menu.
- Horror-brush display typography is preserved for headings and artist identity; explanatory prose, form labels and track details are tuned for readability.
