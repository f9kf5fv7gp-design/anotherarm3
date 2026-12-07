# Another ARM V4 — Swiss civic observatory

A standalone full-stack **private staging** application. Python 3.10+ and its standard library; no package installation needed.

## Launch on Mac
1. Extract this ZIP to Downloads. It contains a new folder named `another-arm-v4`.
2. Stop the previous server using Control-C in its Terminal window.
3. Open Terminal and run:

   ```bash
   cd ~/Downloads/another-arm-v4
   /opt/homebrew/bin/python3 server.py
   ```

   Or use `python3 server.py` if your Python supports secure password hashing.
4. Enter an admin password of at least 16 characters when prompted.
5. Visit http://localhost:8000 and http://localhost:8000/admin.

This edition supports scrypt and a PBKDF2-HMAC-SHA256 fallback on Python builds without scrypt. If neither is available, use Homebrew Python.

## Keep your existing fictional database
The new folder is separate; extraction does not overwrite existing records. To use the previous V2 test database, stop the old server, then start V4 pointing to that database:
```bash
cd ~/Downloads/another-arm-v4
/opt/homebrew/bin/python3 server.py --db "$HOME/Downloads/another-arm/data/arm-v2.sqlite3"
```
The server adds new tables for staff accounts, sessions and petition history; existing reports, Compass sessions, votes and published petitions are retained. The migration is idempotent. Make a backup of your fictional test database before migration; don't include real or sensitive records.

## Public demo snapshot
Observed Dec 7, 2026 in the original Another ARM demonstration (map, data observatory, accountability and petitions).
- 30 original named circles, public aggregate centre coordinates, 658 displayed test reports (651 original examples and 7 public test submissions).
- Exact displayed per-circle category and verification count margins; monthly totals recovered from plotted chart points and verified to sum to 658.
- 15 original fictional notice states, counts and fictional authority names; 40% reported demo response rate.
- One existing public test petition, including its public title, description, area and two baseline signatures.
- Original dates and titles are preserved where applicable; a generic fictional notice response summary is used instead of copying full notices.
- Imported figures live separately from the local database; no raw incidents, admin records, real private records or receipt hashes were imported. No attempt was made to access the original admin interface.
- Map is a coordinate-based geographic projection, not a street basemap. Search links are not verified refuge locations. Counts cannot establish real incidence or danger. Imported category/status margins cannot be cross-filtered or precisely split by circle/month without underlying records.

## Working backend
Consent-based stepwise fictional Compass storage (including abandoned sessions), persistent reports, private tracking receipts, admin authentication, review and deletion, audit log, immediate fictional-submission map/statistics updates, moderated preset petitions, persistent cookie-deduplicated votes. Imported signatures are historical baseline examples, not newly cast votes. Legacy five generic area codes remain accepted for existing data; the new report interface uses the original 30 circle IDs.

## Tests
Run `python3 -m unittest -v test_server.py test_gate.py test_v4.V4Checks`. Optional JavaScript markup smoke test with Node: run the server, then `node test_render.js http://127.0.0.1:8000`. Optional browser test requires Playwright and Chromium. Browser rendering was not verified in the build environment.

## Deployment limits
Local/private staging only. This is not a production crisis service. Real incident submissions are disabled; no names, narratives or uploads are accepted. The directory and medical/legal content are not independently verified, and the original Kannada content is not migrated. One-vote-per-cookie is bypassable; Staff identities and optional authenticator MFA are implemented; encryption at rest, independently audited security, stronger vote verification and operational safeguards still require further work. Keep the entire staging instance protected by host-level access controls if remotely hosted. Before any live survivor service, an accountable adult-led organization should arrange specialist safeguarding, legal/privacy review, encrypted data/backups, retention/deletion policy, incident response and independent security testing.

## Private Render demonstration — deployment for an eligible adult-managed account
This edition includes a Render Blueprint (`render.yaml`) for a paid web service and 1 GB persistent disk. Review the provider's terms, account eligibility and price before creating any paid service. Do not upload the local database, password files or other private records. Use a private Git repository (upload the contents of this directory, with render.yaml at its root). In the Render dashboard create a Blueprint and link that repository. The configuration prompts for two separate passwords:
- STAGING_PASSWORD: unique high-entropy password of at least 24 characters. Browser credential username: pilot. It gates all pages, assets and APIs except the minimal health endpoint.
- ADMIN_PASSWORD: separate unique password of at least 16 characters for /admin (username: owner).
Set secrets through the Render dashboard only, never in source or chat. The service starts with HTTPS-secure cookies and refuses to bind publicly without the staging password. A persistent disk is mounted at /var/data; only the test database under it survives deployments. The service is not suitable for real incident submissions or public survivor support. The cloud app's behavior has not been verified on a live Render instance. The Python HTTP server is a staging server, not production-grade. Keep the staging password private and rotate both credentials if exposed.


## Immediate fictional reporting update
Every stored fictional test submission immediately contributes to the map, report overview (/reports), and data observatory (/explore). All three review states count as submissions, with separate status counts; neither approval nor rejection changes the submission total. Deletion removes it. The imported baseline remains 658. Identifiers, receipt codes and Compass records are never in these aggregate endpoints. Open aggregate pages refresh every 15 seconds (except while selecting a filter); navigating to them fetches the latest counts. The public-facing design and private access gate are retained. This immediate single-record counting is strictly for the password-protected fictional demo, not real reports. The legacy approved-only aggregate remains available separately in /api/stats.

## V4 features and security

- Circle dossiers: original coordinates, historical category and verification margins, live test count and current review status, related notices and published petitions. All 30 circles have a dossier.
- Advanced statistics: filter local fictional submissions by circle, category, review status and UTC month, and compare circles. Historical imported margins stay visibly separate because their joint distribution is not available.
- Petition moderation: fixed fictional proposals can be submitted for a specific circle, then approved or rejected by authorized staff. Open petitions accept one vote per cookie. Staff may move open petitions to review, resolve them from review or close them. Public timelines omit private pending/rejected events.
- Transparency: select a UTC month, preview aggregates, download CSV or printable HTML (use the browser print-to-PDF option). These reports reflect the current state of records, not immutable month-end snapshots. No personal records, receipts or Compass data are in exports.
- Consent academy: six non-graphic lessons and practice questions. Progress is only stored in the current browser and can be reset.
- Staff accounts: the existing administrator password signs in as `owner`. Create pseudonymous moderator or analyst accounts on /admin, with unique passwords of 16–256 characters. Moderators can review reports and petitions; analysts see aggregate data only. Owner can also manage accounts, delete records and view Compass sessions and the audit trail. Named actor aliases appear in audit actions.
- Optional TOTP authenticator protection: enter the displayed setup key manually into an authenticator, then enter a fresh six-digit code to enable MFA. Save the single-use recovery code securely; repeated authenticator codes are rejected. Owner can revoke non-owner sessions and reset their passwords/MFA. The owner account itself cannot be disabled by another staff member. Protect the owner's recovery code; if lost, owner recovery requires a trusted operator with database access. TOTP keys are stored in the private SQLite database; do not expose or share it.
- Staff passwords are salted and hashed; sessions expire after one hour. Existing legacy admin sessions no longer authorize access: sign in again.

## Updating an existing Render staging service

1. Have the adult manager stop traffic and back up the existing **fictional** SQLite database to restricted storage before updating.
2. Replace application files in the same private Git repository with the contents of the V4 folder (not the enclosing directory). Do not commit a database or credentials.
3. Retain the existing web service and persistent disk, and its existing DB_PATH (/var/data/arm.sqlite3 for the supplied Blueprint). Do not delete or recreate the service/disk.
4. Deploy the new commit. At /admin, sign in as owner with your existing ADMIN_PASSWORD. The outer staging gate is still pilot with STAGING_PASSWORD.
5. Check one fictional submission, dossier, moderation action and export, then enable MFA for each staff alias. Change any exposed secrets in the private deployment environment.

Local API and markup tests are included. Neither a browser visual check nor a live Render deployment has been performed. This is a demonstration staging build only.

## Integrated phone interface

The same web service serves both the original desktop UI and a dedicated phone interface. There is no mobile deployment, separate account, second database, or change to the reporting API. The switch uses viewport width and touch/hover capabilities, not device fingerprinting: at 767 CSS pixels or below, or touch-only screens up to 1024 CSS pixels wide, phone presentation is enabled automatically. Wider non-touch desktop layouts keep the existing CSS.

The phone shell has a sticky compact header, persistent four-tab bottom navigation (Help / Map / Action / Learn), grouped service directories for Map and Action, contextual section navigation, large touch controls, searchable circle dossiers, map scale controls, card-formatted tables and safe-area padding. It preserves the existing status warnings, fictional-data restrictions and staging access protection. It does not store reports offline or introduce a service worker. All report, Compass, petition, statistics, academy and admin interactions use the existing implementation. The same URL can be opened on both devices. Resizing does not reload the page or discard a typed form.

To upgrade, replace the application files at the same repository root and redeploy the same Render service, retaining the persistent disk and DB_PATH. Every report, receipt, petition and accountability feature is grouped under Action, which also links to the restricted administration login. Circle dossiers, statistics, monthly reports and methodology are grouped under Map. The new gated assets are public/mobile.js and public/mobile.css; the small updates to index.html, app.js and server.py connect them. No database migration is required for this interface change. No password or real data should be uploaded.

Verification: the unchanged desktop stylesheet was compared byte-for-byte, backend and page-markup tests pass, and an isolated Node phone controller simulation checks detection, navigation, search and zoom. Run `node test_mobile.js` for that simulation. Optional real-browser checks: install Playwright and its Chromium locally, then run `python3 test_mobile.py`. Phone layout and Safari/Android touch behavior must still be verified on a real browser; Chromium's executable is absent in the build environment.
