# Product backlog

Kept by Reo (Product Owner). Ordered by what the demo needs first. Owners and details for the
realignment items are in the last section of [DECISIONS.md](DECISIONS.md). Move an item to Done in the
same pull request that finishes it.

## Must have for the demo

| ID | Item | Owner | State |
|---|---|---|---|
| D-1 | Merge the open pull requests into `main`, then confirm CI passes there | Wei Yi | To do |
| D-2 | Make a development build and try voice and read aloud on a real phone | Thomas | To do |
| D-3 | Real email codes with the Supabase project | Ki Hurn | To check |
| D-4 | Settle the engine questions 1 to 5 and 9 in DECISIONS.md against the report | Yusri | To do |
| D-5 | Demo script, test plan and a fixed demo account | Wei Yi | To do |
| D-6 | Try the photo check on real bathroom and kitchen photos, and set the quality limits from them | Reo | To do |
| D-7 | Decide the demo's services: real verified ones, or demo data labelled as such | Ki Hurn | To do |
| D-8 | Rehearse the full script twice on the demo phone and Wi-Fi, and record a backup video | Everyone | To do |

## Should have

| ID | Item | Owner | State |
|---|---|---|---|
| B-1 | Photos upload first: the app gets private upload links, `POST /assessments` returns 202, and the app checks `GET /assessments/{id}` (design below) | Reo, Ki Hurn | To do |
| B-2 | Check the 4 new hazard codes against the realignment table | Reo | To check |
| B-3 | Remember home media consent, so the Safety tab stops asking on every visit | Reo, Ki Hurn | To do |
| B-4 | Rename `home_photo` to `home_media` in the API and app | Ki Hurn, Wei Yi | To do |
| S-1 | Rename the shared names in the realignment table (`/api/v1`, `/recommendations/latest`, profile fields, reason codes) in one pull request each | Ki Hurn, Yusri, Thomas | To do |
| S-2 | Bahasa Melayu phrases for the voice mapper | Yusri | To do |
| S-3 | Fluent check of the Malay text, including the new safety messages | Thomas | To do |
| S-4 | Clear answers and results when a different account signs in on the same phone | Wei Yi, Thomas | To do |
| S-5 | Sign-in tokens in the phone's secure store | Ki Hurn, Thomas | To do |

## Could have

| ID | Item | Owner |
|---|---|---|
| B-5 | Show the Home safety card only when the answers point to a risk at home (report decision 42) | Thomas, Reo |
| B-6 | A model trained on grab bars and handrails, so those rules stop relying on the caregiver alone | Reo |
| C-1 | Cost on the result cards | Ki Hurn, Thomas |
| C-2 | Server fallback for speech (Whisper) | Yusri, Ki Hurn |

## Planned for Capstone II

3D reconstruction, the curator console, map view, comparison, offline mode, feedback, data export and delete, room history and 30-day staleness.

## Done

| ID | Item | Owner |
|---|---|---|
| B-0a | Photo quality check: too small, too dark, too bright or blurry photos are left out, and the app says which and why | Reo |
| B-0b | Rules for things on the floor, sharp items and dim rooms, using YOLO and the photo check | Reo |
| B-0c | The 12 hazards in the contract and the database (4 codes to check, B-2) | Reo |
| B-0d | `python -m worker.try_photos` to try the detector on your own photos | Reo |

## B-1 design: upload first, then check

Agreed in the realignment. Needs the Supabase project, so build it with Ki Hurn.

1. `POST /v1/assessments/uploads` with the room and the number of photos. The API returns one signed upload link for each photo, into a private bucket, under `{account id}/{assessment id}/`.
2. The app uploads each photo straight to its link.
3. `POST /v1/assessments` with the assessment ID returns 202. The check runs in the background, as the caregiver, so row-level security still applies.
4. The app checks `GET /v1/assessments/{id}` every 2 seconds until the status is `completed`, `partial` or `failed`.

Before it is built:

- The consent text says photos are checked and then not kept. It must say how long they are kept, and a job must delete them when that time ends (`media_upload.retention_until`).
- The privacy wording needs the owner of the consent module to agree.
