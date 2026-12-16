# Who does what next

The tap flow already works from sign in to results, so each person can start without waiting for the others.
Search the code for `TODO(` to find the marked places.

| Member | Start in | Next tasks |
|---|---|---|
| Thomas (Mok Tien Yuen) | `app/src/screens`, `components`, `i18n` | Apply the Figma colours in `theme.ts`. Build `VoiceButton` (steps are in the file). Read aloud with `expo-speech`. Have the BM text checked by a fluent speaker. |
| Yusri | `api/app/domain` | Check the engine against the report, starting with questions 1 to 5 in `DECISIONS.md`. Add more phrases for the voice mapper in `contracts/codes/options.json`. |
| Ki Hurn | `db`, `api/app/modules` | Create the Supabase project and connect it. Replace demo services with checked ones. |
| Wei Yi | `contracts`, `docs/ci.yml`, `app/src/api` | Move `docs/ci.yml` to `.github/workflows/ci.yml`. Put the repo on GitHub, protect `main` and confirm CI passes. Write the demo script and test plan. Choose the demo account. |
| Reo | `worker`, `api/app/modules/home`, `app/src/screens/SafetyCheck.tsx` | Try `CV_BACKEND=yolo` on real photos. Add the blur and brightness check. Upload photos to a private bucket. Keep the product backlog. |

## Demo checklist (handover section 14)

| Item | State |
|---|---|
| Sign in by email code and give consent | Works in developer mode. Real email codes need the Supabase project |
| Finish onboarding by tap | Works |
| At least 3 questions by voice, with read-back and fallback | Rules and answer mapper tested. Microphone not connected |
| Answers survive closing the app | Works in the browser. Check on a phone |
| Matches and To check, with scores and reasons | Works |
| B40-only service never shown to an M40 profile | Tested |
| Unknown wheelchair access goes to To check | Tested |
| Details checked date, Call and WhatsApp | Built. Check the buttons on a phone |
| Confirming a concern marks results outdated, and Refresh boosts | Tested, using sample detections |
| Engine tests pass in CI | Pass locally. CI runs once the repo is on GitHub |

A good demo profile is `contracts/fixtures/example_profile.json`. It gives Matches, one To check service and the B40 exclusion. To show the boost, approve Rehabilitation or Equipment before confirming the concern.
