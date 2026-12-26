# Where the code interprets the brief

The report wins over the handover, and the handover wins over this code. Please check these against the report.

## Questions to settle

1. **Approving more types lowers other scores.** In the handover's worked example, category coverage only fits if it is the share of *all* approved types a service covers. So adding a type lowers services that do not offer it, for example from 73 to 66. Confirming a home concern never lowers a score, but approving the type it suggests can. **Settled 23 Dec 2026: keep.** The score shows how much of what they asked for is covered. (`scoring.py`, WC-01)
2. **Which capabilities count in need fit.** The handover does not list them. The code uses dementia training always, and personal care, secure space, nursing and stage when the answers call for them. This reproduces the worked example's scores, but some of that example's inputs had to be assumed. They are marked in `test_worked_example.py`. **Settled 23 Dec 2026: keep.**
3. **Nursing need covers hands-on care only (changed 23 Dec 2026, team to confirm).** MC-06 now hides services without nursing care only for home care, day care, respite and nursing homes. Before, it also hid memory clinics, rehab and grab bar fitters. The list is `nursing_rule_categories` in `ranking_config.json`; `null` brings back the old behaviour. Figure 4.2 and report section 4.8 need a matching note. The config version stays at 1 because no evaluation has used it yet.
4. **Pending answers.** "Applying" for an OKU card or "awaiting" a diagnosis sends a service to To check instead of excluding it. **Settled 23 Dec 2026: keep.**
5. **No referral letter sends a service to To check.** **Changed 23 Dec 2026.** Before, it hid services that need one. A letter is something the family can still get, so they should know the service exists. Figure 4.2 and report section 4.8 need a matching note.
6. **The grab bar rule always fires.** The COCO model cannot recognise grab bars, so every photo with a toilet gives a possible NO_GRAB_BAR concern, even if a bar is there. The caregiver's confirmation is the real check. Be ready for this question in the demo.
7. **Voice needs a development build.** `expo-speech-recognition` does not run in Expo Go. The app hides voice there and works by tap.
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

- The home boost code is `BOOST_HOME_CONCERN`, to match the team's diagrams.
- After a widened search, a service past the chosen distance gets `RELAXED_DISTANCE` only, never `MATCHED_DISTANCE`.
- The voice mapper always tries English and Malay together. A bare "tidak" inside a longer sentence is checked with the caregiver, because it can also mean "not".
- "Any language" and "Flexible" turn that criterion off instead of giving full marks.
- A question that was not shown is left out of the profile.
- Scores round .5 up.
- Dismissing a concern marks results outdated only if it had been confirmed, since nothing else changes a score.
- Photos are checked in memory and not stored yet, so `media_upload` is empty.
- Demo phone numbers are made up. Demo services store how many days ago they were checked, so they do not expire before the demo. In a database the date is fixed when `seed.sql` is loaded.
- Klang Valley here means Kuala Lumpur, Petaling, Klang, Gombak, Hulu Langat, Putrajaya and Cyberjaya postcodes.

## Changed to follow the report (20 December 2026)

The report's Chapters 3 and 4 decided these after the handover was written. The code now follows the report.

| What | Before | Now | Report decision |
|---|---|---|---|
| Question order | Part A (A1 to A6), then Part B (B1 to B15) | Q1 to Q21 in four steps: help needed, the person, daily life, diagnosis and eligibility. A break for you (Q20) and getting to appointments (Q21) are optional and come last | 32, 33 |
| Question wording | Handover wording | The wording in the report's screens, in English and Bahasa Melayu | The report's screens |
| Income | B40, M40, T20 | `RM5000_OR_LESS`, `RM5001_10000`, `OVER_RM10000`. RM5,000 is the JKM allowance limit; the RM10,000 cut has no source yet | 44 |
| New answers | | Q10 "Yes, all day" (`ALL_DAY`). Q14 and Q15 "Prefer not to say" | The report's screens |
| Referral letter (Q15) | Asked when a diagnosis is "Yes" or "Waiting" | Also asked when a memory clinic is chosen at Q1, because public specialist care needs a referral | 33 (skip rules) |
| Voice timing | 8 s with no speech, stop 2.25 s after speech | 5 s with no speech, stop 2 s after the last word. 10 s maximum is unchanged | 36 |
| Main button | 48 high | 58 high, about 9 mm. Other targets stay at 48 or more | 47 |
| Colours | Placeholders | The design system colours | Design system figure |

Conditions in `options.json` can now use `has` (a multi-choice answer includes one of these codes) and `any_of` (at least one condition holds). Both evaluators support them.

Still different from the report: the report lets the caregiver type an area name or a postcode at Q5. The code still takes a 5-digit postcode, because an area name needs a location for the whole area in the directory.

## Realignment of 21 December 2026

The team realignment document is the master reference. Where it differs from anything above, it wins. This section was written on 24 December 2026.

### Changed in the app

| Point | Now |
|---|---|
| Voice (FR-06 to FR-08, clash 13) | `VoiceButton` works with `expo-speech-recognition`. It saves an answer only after "Yes, save it" or a choice from the closest 2 or 3. A spoken answer to a "choose all" question is added to the answers already ticked, except that Flexible, Any and Suggest replace the others, as they do by tap |
| Read aloud (FR-36) | A Listen button on the introduction, questions, review, results and service details. A spoken answer is also read back aloud, unless a screen reader is on |
| Explanation text (clash 8) | The sentences moved from `contracts/codes/reasons.json` to `en.json` and `ms.json`. The contract file keeps the code and its kind. A code with no sentence shows "See the provider details", never the code |
| `BOOST_HOME_CONCERN` (clash 8) | The app shows the same sentence for this name and for today's `HOME_CONCERN`, so the API can change at any time |
| Reason headings | "Fits your answers", "Does not fit" and "To check with the provider" |
| Wider search (decision 11) | A service beyond the distance the caregiver chose is listed under "Does not fit". Its distance is no longer shown as a fit. Refresh and Add a type keep the wider distance until the app restarts |
| Home safety (clash 23) | A card on Home opens the Safety tab |
| Consent name (clash 25) | The text says "home media consent" |
| Language switch (FR-04) | EN and BM side by side with the one in use filled, as in the report's screens. It is at the top right of every screen: in the header where there is one, and otherwise added by `Screen` (`components/ui.tsx`) |
| Stop for now (FR-05, report decision 30) | In the header of every question, beside the language switch. It goes to Home, and "Continue answering" there opens the first required question without an answer |
| Next without an answer | Next is never switched off on a question. It is outlined until there is an answer, and pressing it early shows and announces "Choose an answer first." On questions that have it, the hint adds that "Not sure" is fine |
| Service details (FR-18) | A card lists who can use the service, cost, days and times, staff languages and step-free access. Unknown details stay under "To check with the provider" |
| Reasons on a result card | One that fits and one that does not, or one to check when nothing fails (report 4.5.6). "To check" cards still lead with what is not confirmed |
| Short distances | Two places in the same postcode show "In your postcode area", on the card and in the reason |
| Source and website (FR-16, FR-18) | The details card links to the website and to the page the details came from, when the record has them |
| Spoken income | Q19 has number ranges like Q3, so "four thousand" reads back as RM5,000 or less |
| Screen readers on iPhone | iOS ignores live regions, so `Notice` announces itself there, including what a spoken answer will save |
| Older drafts | An answer draft saved before the income bands changed is dropped, because the API rejects B40, M40 and T20 |
| Consent | The caregiver confirms that they help care for the person and may share the details, and is asked to ask the person first (report 4.4.6) |
| Chosen tab | A bold label and a 4 px line above it, not colour alone. The longest Malay label gets a slightly wider tab |
| Notices | Errors and warnings share one style: cream, a brown outline and brown text. Red is kept for delete and withdraw, which the app does not have yet |
| Result card | Ends with "See details" and a chevron. The whole card is still the one button |
| "Does not fit" mark | A dash and not a cross, because the service still matches with one weaker point |
| Voice example | "For example:" with the first option of the question, under the speak button and while listening |
| Changed answers | Saving them keeps the old results, marked outdated, until the caregiver taps Refresh. Refresh then uses the new answers. The first results still start by themselves (report D8) |
| Safety tab icon | A list and not a tick, which could suggest a certified home |
| Text setting | Titles grow less than body text, "Stop for now" grows a little, and the tab labels and the language switch do not grow, because their bars have a fixed height |

Already right: types are approved before ranking, results start by themselves after the review, results stay outdated until the caregiver refreshes, the headings are Matches and To check, and budget, language and schedule reasons follow the answer and not the score.

### How voice works for now

- **On the phone only.** The app always asks for on-device recognition. If the phone cannot do it, the caregiver taps. This needs Android 13 or later, or an iPhone that has the language offline. The first try on Android asks the system to download the language, and voice should work after that. None of this has been tried on a real phone yet.
- **Not in Expo Go or the browser.** The speech module is missing there, so the voice button is hidden and everything works by tap. Read aloud uses a module that Expo Go includes. It uses the app's language, but a phone with no Malay voice installed reads with its own default voice.
- **English only.** The answer mapper has no Bahasa Melayu phrases, so every Malay answer would fail twice. FR-06 is not met for BM until they are added. Q5 (postcode) is tap only, because the mapper does not read postcodes yet.
- **Microphone permission.** `expo-image-picker` was set to block the microphone for the whole Android app. That setting had to change for voice to work.

### Agreed, not built: server fallback for speech

The contract from the realignment document:

- If the phone returns no text, the app sends a short clip to `POST /api/v1/voice/interpret` in the same attempt, with the question ID and the language.
- Whisper turns it into text. The API deletes the clip at once and stores no audio (NFR-15).
- The answer is the same as for text: the top options with their confidence.
- Only when this also gives nothing does the attempt count as failed.

Today `/v1/voice/interpret` accepts text only and the handover leaves Whisper for Capstone II, so the app has no client for it. It goes in `settle()` in `app/src/domain/listen.ts`. When it is built, add to `voice.note` that a short clip may be sent and is deleted at once.

### What each owner still has to change

Change a shared name in the contracts, the API and the app in one pull request.

| Owner | Where | Today | Agreed |
|---|---|---|---|
| Ki Hurn, Wei Yi | `api/app/main.py`, `app/src/api/client.ts` | `/v1` | `/api/v1` |
| Ki Hurn, Wei Yi | `api/app/modules/profile/schemas.py`, `home/service.py`, `client.ts`, `SafetyCheck.tsx` | `home_photo` in the API and app. The database already says `home_media` | `home_media`, with status `given` or `withdrawn` |
| Ki Hurn | Recommendations router, `client.ts` | `GET /recommendations/current` | `GET /recommendations/latest` |
| Ki Hurn | Profile router and tables | Drafts are kept on the phone only | `GET` and `PUT /profile/draft` |
| Ki Hurn, Yusri | Recommendations router | Suggested types come back inside each run | `GET /categories/suggested` as well |
| Ki Hurn, Thomas | `api/app/domain/profile.py`, `options.json` | `distance_limit_km`, `citizenship`, `oku_status`, `stage`, `budget_band` | `max_distance_km`, `residency_status`, `oku_card`, `dementia_stage`, `budget_amount` with a unit. The database already uses these names |
| Ki Hurn, Thomas | `care_profile_version`, `options.json` Q14 | `YES`, `AWAITING`, `WORRIED`, `NOT_SURE`, `NOT_DISCLOSED` | KH 4.2 has yes, waiting, no, unknown. Agree where "No, but I am worried" and "Prefer not to say" go |
| Ki Hurn, Thomas | `app/src/lib/auth.ts` | Supabase sign-in tokens are kept in AsyncStorage | The phone's secure store (NFR-13, KH 4.7). Needed before real accounts are used |
| Yusri | `engine/reasons.py`, `engine/pipeline.py`, `reasons.json`, `suggestions.json` | `HOME_CONCERN` | `BOOST_HOME_CONCERN` |
| Yusri, Thomas | `engine/scoring.py`, `reasons.json`, `en.json`, `ms.json` | `MATCHED_...`, `UNMET_BUDGET` | `MATCH_...`, `UNMET_COST` (YU 4.4). The language files use the code as the key, so rename them together |
| Yusri | `ranking_config.json`, `engine/boost.py` | 0.08 for each concern, 0.16 at most | 0.10 strong, 0.05 slight, 0.15 at most (proposed) |
| Yusri | `mapper/interpret.py` | "More than three thousand" at Q3 reads back as RM1,501 to RM3,000, because a number wins over "more than" and "less than" | The band above or below |
| Wei Yi, Thomas | `app/src/state/session.ts` | When a sign-in expires, answers and results stay on the phone, so the next person to sign in there could see them | Clear them when a different account signs in |
| Yusri | `mapper/interpret.py`, `options.json` | English phrases, no postcodes | English and Bahasa Melayu, numbers and postcodes (YU 4.6) |
| Yusri, Ki Hurn | `/voice/interpret` | Text only | Text, or a short clip through Whisper |
| Reo, Ki Hurn | Home router, `worker`, `SafetyCheck.tsx` | `POST /assessments` receives the photos and answers at once | Upload links first, then `POST /assessments` returns 202 and the app checks `GET /assessments/{id}` |
| Reo | `concerns.json` | 12 hazards. The 4 new codes (`SLIPPERY_FLOOR`, `UNSECURED_EXIT`, `ITEMS_IN_REACH`, `FIRE_RISK`) were named without the table to hand | Check the codes and their service types against the realignment table |
| Ki Hurn, Thomas | `ServiceSummary` in `directory/schemas.py`, then `ServiceCard.tsx` | The result list has no cost, so the cards cannot show it. The details screen does | `cost_min`, `cost_max` and `cost_unit` in the summary. `domain/facts.ts` already turns them into words |

Waiting for the team, so not in the code: the behaviour question (decision 2), the OKU card in FR-11 (decision 3), the budget unit at Q3 (decision 4) and the Discover screen (decision 6).

Waiting for wording, so not on the consent screen:

- That a short speech clip may be sent to the server. The server fallback is not built.
- That photos need a separate home media consent, which the Safety tab asks for (report decision 62).
- That details are not shared with providers. The owner of the consent module has to agree the wording.

### Not built in the app yet

- **Directions (FR-34).** Google Maps opens the address, without a route from the caregiver's area.
- **Service descriptions in Bahasa Melayu.** The directory has them in English only.
- **Area names at Q5**, as explained above.
- **The Home card for the home safety check** always shows. The report shows it only when the answers point to a risk at home (decision 42).

### Bahasa Melayu text that needs a fluent check

None of this has been checked by a fluent speaker. New or changed in `ms.json`: `question.stop`, `question.first...`, `consent.person`, `home.resume`, `review.kept`, `question.step...`, `question.optional`, `common.language`, `service.website`, `service.source`, `results.details`, `results.widenNote`, `reason.MATCHED_DISTANCE_near`, the words in the new service details card, `voice`, `listen`, `home.safetyTitle`, `home.safetyBody`, `service.why`, `service.check`, `service.fits`, `service.unmet`, `service.limits`, `results.matches`, `results.toCheck`, `reason.UNKNOWN_CODE` and `safety.consent` ("kebenaran media rumah"). The Malay questions and answers in `contracts/codes/options.json` need the same check.

## Home safety photo check (25 December 2026)

- **The photo check runs on the server, not the phone.** The handover put the blur and brightness check in the app. Expo Go cannot read a photo's pixels without extra native code, so `worker/quality.py` checks each photo instead, and the app shows the result under each thumbnail.
- **What is left out.** A photo under 240 pixels on its short side, too dark (average brightness under 40 of 255), too bright (over 235) or clearly blurred. If every photo is left out and nothing is reported by hand, the API returns 422 and names each photo. Otherwise the check goes ahead with the rest, and the status is `partial`.
- **The limits were set on a few test photos only.** Plain tiled walls look less sharp than they are, so slightly soft photos are used, with a note. Try real phone photos with `python -m worker.try_photos` and change the numbers at the top of `worker/quality.py`.
- **New rules.** A bag, suitcase, ball or toy near the bottom of the photo gives a possible `TRIP_CLUTTER`. A knife or scissors gives a possible `ITEMS_IN_REACH`. A dim photo gives a possible `LOW_LIGHT`, but phones brighten dark rooms by themselves, so the caregiver's answer matters more.
- **People in photos.** When YOLO sees a person, the app asks for photos without people next time. Photos are still not kept.
- **New hazards are reported by hand.** The detector cannot see a slippery floor, an exit door or a fire risk, so `found_by` is `manual` for those in `hazard_class`.
- **Live database.** The new hazards are in `0008_reference_data.sql`, the one migration that changes later. Run it again on Supabase before the new API code, or saving a new hazard fails.
