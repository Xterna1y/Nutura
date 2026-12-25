# Where the code interprets the brief

The report wins over the handover, and the handover wins over this code. Please check these against the report.

## Questions to settle

1. **Approving more types lowers other scores.** In the handover's worked example, category coverage only fits if it is the share of *all* approved types a service covers. So adding a type lowers services that do not offer it, for example from 73 to 66. Confirming a home concern never lowers a score, but approving the type it suggests can. **Settled 23 Dec 2026: keep.** The score shows how much of what they asked for is covered. (`scoring.py`, WC-01)
2. **Which capabilities count in need fit.** The handover does not list them. The code uses dementia training always, and personal care, secure space, nursing and stage when the answers call for them. This reproduces the worked example's scores, but some of that example's inputs had to be assumed. They are marked in `test_worked_example.py`. **Settled 23 Dec 2026: keep.**
3. **Nursing need covers hands-on care only (changed 23 Dec 2026, team to confirm).** MC-06 now hides services without nursing care only for home care, day care, respite and nursing homes. Before, it also hid memory clinics, rehab and grab bar fitters. The list is `nursing_rule_categories` in `ranking_config.json`; `null` brings back the old behaviour. Figure 4.2 and report section 4.8 need a matching note. The config version stays at 1 because no evaluation has used it yet.
4. **Pending answers.** "Applying" for an OKU card or "awaiting" a diagnosis sends a service to To check instead of excluding it. **Settled 23 Dec 2026: keep.**
5. **No referral letter sends a service to To check.** **Changed 23 Dec 2026.** Before, it hid services that need one. A letter is something the family can still get, so they should know the service exists. Figure 4.2 and report section 4.8 need a matching note.
6. **The grab bar rule always fires.** The COCO model cannot recognise grab bars, so every photo with a toilet gives a possible NO_GRAB_BAR concern, even if a bar is there. The caregiver's confirmation is the real check. Be ready for this question in the demo.
7. **Voice needs a development build.** `expo-speech-recognition` does not run in Expo Go.
8. **Support contact.** `support_contact.json` uses Talian Kasih 15999. Call it to confirm before the demo.

## Added to the contracts

The handover's contracts did not cover these, so they were added:

| Addition | Why |
|---|---|
| `POST /v1/consents` | Consent had a table but no endpoint |
| `service` summary in each result | Cards need the name, type and checked date |
| `relaxed_distance_km` in the recommendation request | Applies a wider distance only after the caregiver agrees, without changing their answer |
| `command` in the voice response | Carries "repeat" and "back" |
| `service.also_provides` | The worked example has one service with two types, but the table had one |
| `UNKNOWN_CARE`, `UNKNOWN_SCHEDULE` | No reason code covered these unknowns |
| Eligibility operator `unknown` | Marks a rule that exists but is not confirmed |
| `suggestions.json`, `rooms.json`, `ranking_config.json`, `support_contact.json` | Keep these values in one place |

## Smaller choices

- The home boost code is `BOOST_HOME_CONCERN`, to match the team's diagrams.
- After a widened search, a service past the chosen distance gets `RELAXED_DISTANCE` only, never `MATCHED_DISTANCE`.
- The voice mapper always tries English and Malay together. A bare "tidak" inside a longer sentence is checked with the caregiver, because it can also mean "not".
- "Any language" and "Flexible" turn that criterion off instead of giving full marks.
- A question that was not shown is left out of the profile.
- Scores round .5 up.
- Dismissing a concern marks results outdated only if it had been confirmed, since nothing else changes a score.
- Photos are checked in memory and not stored yet, so `media_asset` is empty.
- Demo phone numbers are made up. Demo services store how many days ago they were checked, so they do not expire before the demo.
- Klang Valley here means Kuala Lumpur, Petaling, Klang, Gombak, Hulu Langat, Putrajaya and Cyberjaya postcodes.
