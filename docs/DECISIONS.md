# Where the code interprets the brief

The report wins over the handover, and the handover wins over this code. Please check these against the report.

## Questions to settle

1. **Approving more types lowers other scores.** In the handover's worked example, category coverage only fits if it is the share of *all* approved types a service covers. So adding a type lowers services that do not offer it, for example from 73 to 66. Confirming a home concern never lowers a score, but approving the type it suggests can. Is that intended? (`scoring.py`, WC-01)
2. **Which capabilities count in need fit.** The handover does not list them. The code uses dementia training always, and personal care, secure space, nursing and stage when the answers call for them. This reproduces the worked example's scores, but some of that example's inputs had to be assumed. They are marked in `test_worked_example.py`.
3. **Nursing need excludes every type.** As written, MC-06 hides any service without nursing care, including memory clinics and grab bar fitters. To limit it, list the types in `nursing_rule_categories` in `ranking_config.json`.
4. **Pending answers.** "Applying" for an OKU card or "awaiting" a diagnosis sends a service to To check instead of excluding it.
5. **No referral letter excludes** services that need one, because MC-04 is a mandatory rule.
6. **The grab bar rule always fires.** The COCO model cannot recognise grab bars, so every photo with a toilet gives a possible NO_GRAB_BAR concern, even if a bar is there. The caregiver's confirmation is the real check. Be ready for this question in the demo.
7. **Voice needs a development build.** `expo-speech-recognition` does not run in Expo Go.
8. **Support contact.** `support_contact.json` uses Talian Kasih 15999. Call it to confirm before the demo.
9. **Unknown subsidy goes to To check** (Yusri to confirm). For a caregiver who chose "free only", a service that charges and has no stated subsidy used to be excluded. Nobody had said there is no subsidy, so it now goes to To check with a reason to ask. It is excluded only when a source says no. (`filters.py`, MC-07)
10. **Results always use the newest answers** (Wei Yi to confirm). If `POST /v1/recommendations` names an older profile version, maybe from another device, the API uses the caregiver's newest version and adds the service types it asks for. `profile_version_id` in the response says which version was used. (`recommendations/service.py`)
11. **Places to call.** Below the results, the app lists up to 10 places from official registers that nobody has verified. They fit the approved types and the distance, need a phone number and a description, and are sorted by distance. Only the nearest place is listed for each phone number. They have no score and never count as matches, so the engine and MC-01 are unchanged. (`directory/repository.py`, 0016)

## Added to the contracts

The handover's contracts did not cover these, so they were added:

| Addition | Why |
|---|---|
| `POST /v1/consents` | Consent had a table but no endpoint |
| `service` summary in each result | Cards need the name, type and checked date |
| `relaxed_distance_km` in the recommendation request | Applies a wider distance only after the caregiver agrees, without changing their answer |
| `command` in the voice response | Carries "repeat" and "back" |
| `service.also_provides` | The worked example has one service with two types, but the table had one |
| `UNKNOWN_CARE`, `UNKNOWN_SCHEDULE`, `UNKNOWN_SUBSIDY` | No reason code covered these unknowns |
| `to_call` in the results | Places to call that nobody has verified. Looked up each time, not saved with the run |
| Eligibility operator `unknown` | Marks a rule that exists but is not confirmed |
| `suggestions.json`, `rooms.json`, `ranking_config.json`, `support_contact.json` | Keep these values in one place |

## Smaller choices

- "Any language" and "Flexible" turn that criterion off instead of giving full marks.
- A question that was not shown is left out of the profile.
- Scores round .5 up.
- Dismissing a concern marks results outdated only if it had been confirmed, since nothing else changes a score.
- Photos are checked in memory and not stored yet, so `media_upload` is empty.
- Demo phone numbers are made up. Demo services store how many days ago they were checked, so they do not expire before the demo. In a database the date is fixed when `seed.sql` is loaded.
- Klang Valley here means Kuala Lumpur, Petaling, Klang, Gombak, Hulu Langat, Putrajaya and Cyberjaya postcodes.
