# Unbound Frequency — Phase 1 Refine: implementation & verification

Last updated: **17 December 2026**. Scope: unified listening, mobile readability/navigation, artwork and discography validation, and private staff authentication.

## Status summary

- All **eight** public artist identities, their biographies and separate lore universes remain intact.
- All **eight artist artwork files** exist in `assets/`, including `assets/sons-of-ragnarok.webp` (188,438 bytes). File presence was confirmed through GitHub; a visually approved **album-specific** cover cannot be inferred from an artist image.
- Public `artists-data.js` retains the original released/developing artist status distinction. Necrostatic's Malachar → Kriminal and Mortessa → Deliria remain two people.
- `radio.html` is the canonical listening page; `listen.html` redirects to it. The old visualiser remains as `listen-legacy.html`.
- Radio supports artist filters, title search, verified HyperFollow links, release-specific streaming services where known and clearly labelled artist artwork. Full recordings are never hosted in GitHub.
- Site-wide readable body styles preserve the horror display identity; responsive navigation is attached to shared artist, Radio and feature headers, while the homepage retains its existing menu.

## Confirmed public HyperFollow destinations

| Artist | Title | Link |
|---|---|---|
| The Blackwood Institute | Ashcroft: The Ward 9 Files | https://distrokid.com/hyperfollow/theblackwoodinstitute/ashcroft-the-ward-9-files |
| The Blackwood Institute | The Hollow Saint | https://distrokid.com/hyperfollow/theblackwoodinstitute/the-hollow-saint |
| The Blackwood Institute | The Blackwood Manor Tapes | https://distrokid.com/hyperfollow/theblackwoodinstitute/the-blackwood-manor-tapes |
| The Unclaimed Show | The Seventh Curtain | https://distrokid.com/hyperfollow/theunclaimedshow/the-seventh-circle |
| The Unclaimed Show | No Refunds For The Dead | https://distrokid.com/hyperfollow/theunclaimedshow/no-refunds-for-the-dead |
| The Unclaimed Show | The Audience Is Missing | https://distrokid.com/hyperfollow/theunclaimedshow/the-audience-is-missing |

The **Seventh Curtain** URL has the older `the-seventh-circle` slug; the actual public page title was checked before retaining it. No URLs were inferred for Sons of Ragnarok or When The Demons Call.

## Additional storefront facts verified

| Artist | Release | Listed release date | Track count | Verification |
|---|---|---|---:|---|
| The Blackwood Institute | Ashcroft: The Ward 9 Files | 2026-11-10 | 6 | https://music.apple.com/us/album/ashcroft-the-ward-9-files/6829570874 |
| The Unclaimed Show | The Seventh Curtain | 2026-10-31 | 14 | https://music.apple.com/us/album/the-seventh-curtain/6828997613 |
| The Unclaimed Show | No Refunds For The Dead | 2026-10-29 | 6 | https://music.apple.com/us/album/no-refunds-for-the-dead/6828253982 |
| The Unclaimed Show | The Audience Is Missing | 2026-11-12 | 6 | https://music.apple.com/us/album/the-audience-is-missing/6829555975 |

These Apple Music pages establish **storefront track counts**, not a verified list of all individual song titles. The existing five track-by-track catalogue entries (39 named tracks in site data) remain intact. Date additions only apply where an official page supported the value. A complete all-artist DistroKid release/track master remains **unverified** without owner-side catalogue access.

### Artwork status

Artist images are shared as artist artwork across public release cards until distinct, approved album covers are available. Cards explicitly state this. The existence of an artist image **must not** be interpreted as approval of the album-specific cover. No images were generated or silently swapped during Phase 1.

## Supabase management and security

Private project: `pljvovvcfeacrncdhzev` (London region). The verified owner membership is attached to `jackthomasperks@gmail.com`. All six operational tables have RLS, and anonymous data access remains revoked.

- Management Hall uses `signInWithOtp` with explicit redirect URL `https://jayccreationzz.github.io/unbound-frequency/management.html`.
- The latest Management Hall revision adds **Check existing sign-in** so owners can retry session verification without requesting another email.
- It provides clearer handling for Supabase email rate limits; no secret keys are shipped to GitHub.
- A database membership check does **not** prove a complete browser sign-in. End-to-end verification still requires the owner to open a valid magic link in the same browser and see the dashboard.

## Tests and remaining checks

Source-level JavaScript syntax, repository presence, asset names, documented streaming links, Supabase RLS/ownership and Pages deployment can be checked automatically. True browser interaction, email delivery, device rendering and complete catalogue matching require additional access/testing.

Supabase security advisor may flag **Leaked Password Protection Disabled**: see https://supabase.com/docs/guides/auth/password-security#password-strength-and-leaked-password-protection. Authentication settings are not editable through this project's currently available Supabase connector; configure this manually where appropriate.

No credentials, unpublished recordings, private application submissions or owner notes have been added to this public repository.
