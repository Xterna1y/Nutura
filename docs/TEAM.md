# Who does what next

The tap flow already works from sign in to results, so each person can start without waiting for the others.
Search the code for `TODO(` to find the marked places.

| Member | Start in | Next tasks |
|---|---|---|
| Thomas (Mok Tien Yuen) | `app/src/screens`, `components`, `i18n` | Apply the Figma colours in `theme.ts`. Build `VoiceButton` (steps are in the file). Read aloud with `expo-speech`. Have the BM text checked by a fluent speaker. |
| Yusri | `api/app/domain` | Check the engine against the report, starting with questions 1 to 5 and 9 in `DECISIONS.md`. Add more phrases for the voice mapper in `contracts/codes/options.json`. |
| Ki Hurn | `db` (start with `db/README.md`), `api/app/modules` | Run migrations 0012 to 0014 on the live database together with the new API code. Approve more of the 163 draft services. Check the 15 verified services again before 24 June 2027. |
| Wei Yi | `contracts`, `.github/workflows/ci.yml`, `app/src/api` | Protect `main` on GitHub and confirm CI passes. Confirm question 10 in `DECISIONS.md`. Write the demo script and test plan. Choose the demo account. |
| Reo | `worker`, `api/app/modules/home`, `app/src/screens/SafetyCheck.tsx` | Try `CV_BACKEND=yolo` on real photos. Add the blur and brightness check. Upload photos to a private bucket. Keep the product backlog. |

## Demo checklist (handover section 14)

| Item | State |
|---|---|
| Sign in by email code and give consent | Works in developer mode. Try a real email code with the Supabase project (README, "Connect Supabase") |
| Finish onboarding by tap | Works |
| At least 3 questions by voice, with read-back and fallback | Rules and answer mapper tested. Microphone not connected |
| Answers survive closing the app | Works in the browser. Check on a phone |
| Matches and To check, with scores and reasons | Works |
| B40-only service never shown to an M40 profile | Tested with the demo services. No real service has this rule |
| Unknown wheelchair access goes to To check | Tested |
| Details checked date, Call and WhatsApp | Built. Check the buttons on a phone |
| Confirming a concern marks results outdated, and Refresh boosts | Tested, using sample detections |
| Engine tests pass in CI | CI runs them on every pull request. Check the latest run on GitHub |

A good demo profile is `contracts/fixtures/example_profile.json`. With the demo services it gives Matches, one To check service and the B40 exclusion. With the real services the results differ, so try them before the demo. To show the boost, approve Rehabilitation or Equipment before confirming the concern.
