# Unbound Frequency — Management Hall setup

## Current live setup — 15 December 2026

- **Supabase project created and healthy:** `pljvovvcfeacrncdhzev` (London `eu-west-2`).
- **Database schema installed:** 6 tables, Row Level Security enabled on all, no anonymous SELECT or INSERT privileges.
- **GitHub site connected:** `management-config.js` now contains the project URL and *publishable* key only (no secret credentials).
- **Initial private planning catalogue imported:** 8 public artist identities and 17 publicly known release/project records. Release kinds are intentionally `other` pending classification. No private applicant information has been imported.
- **Owner login pending:** Supabase Auth has no users and the staff role table is empty. No one can yet enter the private dashboard.

**Next required owner setup:**
1. Open [Authentication > Users](https://supabase.com/dashboard/project/pljvovvcfeacrncdhzev/auth/users) and invite **jackthomasperks@gmail.com** as the label owner login. The separate application notification inbox (theblackwoodinstitute@gmail.com) does not receive owner permissions.
2. Under Authentication > URL Configuration, set Site URL to `https://jayccreationzz.github.io/unbound-frequency/` and permit `https://jayccreationzz.github.io/unbound-frequency/management.html` as a redirect URL.
3. Once the invited user exists, add that exact Supabase Auth user's UUID to `public.uf_staff` with the role `owner` using the SQL command below. Do not grant owner based on an unverified or mistaken email address.
4. Test sign-in and staff access on `management.html`; then test that nonstaff accounts cannot read any private records.

The remaining sections document the architecture and provide instructions for future fresh deployments. **Do not run the schema again on this installed project** without reviewing the existing policies and audit triggers.

---


**Security status:** The public management interface is committed, but **the private backend is NOT ACTIVE** until you complete the steps below. GitHub Pages is static hosting and is not a secure store for sensitive records.

## 1. Create the private Supabase backend

Go to https://supabase.com/dashboard/projects and create a project owned by Unbound Frequency. Set a strong database password and keep it private. Use the **project URL** and the **publishable/anon key** in the browser only. **Never add a service-role key, sb_secret key, database password, Formspree secret, or staff credentials to this repository.**

## 2. Install the schema and access rules

In Supabase > SQL Editor, run the complete contents of:
`supabase/management-schema.sql`

The schema creates:
- `uf_staff` — owner, editor, reviewer membership (self-readable, no client-side membership editing)
- `uf_managed_artists` — private artist planning
- `uf_managed_releases` — production stages, private notes and optional `cover_path`
- `uf_artist_applications` — private recruitment review data
- `uf_management_tasks` — assignments and deadlines
- `uf_management_audit` — owner-only mutation metadata

Every private table uses Row Level Security. The schema intentionally grants **no anonymous access**. It grants authenticated access only under enforced staff role policies. The membership helper is defined outside exposed API schemas to avoid RLS recursion. Only a trusted owner in SQL Editor should be able to add staff roles.

**Note:** This SQL is intended for a fresh project. It creates audit triggers and policies; if you rerun it after successful setup, first review the existing schema to avoid duplicate trigger/policy errors. Back up the project before structural changes.

Existing projects that already ran `management-schema.sql` should apply `supabase/migrations/20261229_cover_art.sql` and, for HQ 3.0 stats, `supabase/migrations/20261229_distrokid_stats.sql` once. That migration adds `cover_path` and the private Storage bucket `uf-private-covers` used by Windows HQ 2.6. Do not make the bucket public.

## 3. Create and authorise the owner's login

In Supabase > Authentication > Users, invite your chosen owner email. The label currently uses `theblackwoodinstitute@gmail.com` as its application inbox, but the management login may be different.

After the invitation has created the Supabase Auth user and the address has been verified, run the following SQL in the private SQL Editor using the confirmed owner's email:

```sql
insert into public.uf_staff (user_id, role)
select id, 'owner' from auth.users
where email = 'jackthomasperks@gmail.com'
on conflict (user_id) do update set role = 'owner';
```

Check that exactly **one** staff membership was added. Do not enable public staff signups. Add editors/reviewers through the SQL Editor only, with the same technique and the intended role; verify each invite recipient.

## 4. Configure allowed sign-in redirects

In Supabase > Authentication > URL Configuration:
- Site URL: `https://jayccreationzz.github.io/unbound-frequency/`
- Additional Redirect URL: `https://jayccreationzz.github.io/unbound-frequency/management.html`

The hub uses `signInWithOtp(..., { shouldCreateUser:false })`. It does not create accounts for unknown email addresses.

Enable account security features supported by your plan, including MFA where feasible. Do not share a staff sign-in link.

## 5. Connect the static front end

Edit `management-config.js` in GitHub. Enter only:

```js
window.UF_SUPABASE_URL = "https://YOUR-PROJECT-ID.supabase.co";
window.UF_SUPABASE_PUBLISHABLE_KEY = "sb_publishable_YOUR-PUBLIC-KEY";
```

The **publishable key is not secret**; RLS is the actual data-protection boundary. Do not disable RLS to make the interface work. The two configuration values are intentionally blank at initial commit.

Then open:
`https://jayccreationzz.github.io/unbound-frequency/management.html`

Request a link for your invited staff address and follow it to sign in.

## 6. Use the management sections

- **Overview:** status and workload counts.
- **Artists:** add or edit records; authorised owners/editors can import the eight existing public artist identities. Private notes remain in Supabase.
- **Releases:** plan release type, production stage, date, distributor, notes. Private records do **not** automatically publish on the public website.
- **Applications:** open Formspree in its own authenticated dashboard, review submissions, and optionally enter selected applications into the private review queue. Automatic Formspree synchronisation is **not enabled** because webhooks/API tokens must be handled in a secure server/Edge Function.
- **Tasks:** staff work items, status, priority and due dates.
- **Audit:** owner-only action metadata. It does not contain message content or private notes.

### Roles

| Role | Read | Add/change | Delete |
|---|---|---|---|
| Owner | All | Artists, releases, applications, tasks | Records; reads audit |
| Editor | Artists, releases, applications, tasks | All four operational tables | None |
| Reviewer | Artists, releases, applications, tasks | Applications and tasks | None |
| Not on staff list | None | None | None |

Read/write rules are enforced by Supabase PostgreSQL RLS, not by browser button visibility.

## 7. Compliance and security checklist

- Finish the legal controller identity, privacy contact and data retention schedule before using the hub for real applicant data.
- Confirm Supabase Data Processing Agreement, data region and applicable transfer safeguards.
- Supabase Auth stores session tokens in browser storage for persistent sign-in. The public site has no user account requirement.
- Limit who can access submissions and periodically remove records no longer needed.
- Do not copy applicant personal data into public GitHub, project issues, JavaScript, or unprotected screenshots.
- Restrict permissions to the minimum each staff user needs; revoke staff immediately when they leave.
- Test every role with separate test users and confirm anonymous users cannot read even one record.
- For automatic Formspree integration, build a signed/verified server-side webhook or Edge Function using secrets stored **only** in secure provider settings.

## Source documentation

- https://supabase.com/docs/guides/database/postgres/row-level-security
- https://supabase.com/docs/guides/auth/managing-user-data
- https://supabase.com/docs/reference/javascript/auth-signinwithotp

This dashboard will not contain real private data until the operator completes the Supabase setup. No live login or row-level-security checks have been performed against a real project yet.
