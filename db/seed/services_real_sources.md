# Approval shortlist for services_real.csv

Checked online on 24 December 2026. Nobody was phoned. Each row was checked against live pages by a second, separate checker. The exact pages are in the `notes` column of the CSV.

Ki Hurn approved the 15 ready rows on 24 December 2026, so they are `verified` with that date. The 5 on hold stay `unverified`. Only Ki Hurn can change a row's status.

**A row is ready when** all of these are true.

- There is a dated sign of activity in the last three months.
- Its phone, category and any price are on the provider's own site or Facebook page.
- It has a postcode.
- No filled field has an unresolved conflict.

An active business does not prove that a price or clinic time is current. The app should say "checked online on 24 Dec 2026, please call to confirm".

## Approved (15)

| Place | Category | Latest sign | Known limits |
|---|---|---|---|
| ADFM Daycare Centre | DAY_CARE | ADFM site post, 16 Dec 2026 | RM70 a day. Referral rule and staff dementia training not stated |
| Noble Care Mid Valley (respite stays) | RESPITE | Branch page updated 24 Nov 2026 | Dementia training and stages are claims for the whole group. No price |
| Amazing Grace Retirement Home (Section 14) | RESPITE | FAQ page, 7 Dec 2026 | RM180 a day is the group rate. Section 14 is not named for respite |
| The Mansion Gasing 136 | NURSING_HOME | Company Facebook post, 24 Dec 2026 | RM4,000 to RM7,000 covers The Mansion homes in general. JKM register says 135A, not 136 |
| Care Concierge At-Home Care | HOME_CARE | Company Facebook post, 24 Dec 2026 | Price shown is basic care. Dementia package starts from RM10,800 a month |
| NVC Group Home Care | HOME_CARE | Facebook post, 24 Dec 2026 | No price |
| UMMC Memory Clinic | MEMORY_CLINIC | Hospital news, 18 Dec 2026 | Hospital is active. The clinic time is from a page last updated 6 Nov 2024. No fee |
| SJMC Memory Clinic | MEMORY_CLINIC | Hospital Facebook post, 24 Dec 2026 | No consultation fee or clinic days |
| Hospital Kuala Lumpur Memory Clinic | MEMORY_CLINIC | Hospital Facebook post, 30 Nov 2026 | Hospital is active. Clinic times match on two pages, the newer from Aug 2026. No fee shown |
| Kinesio Rehab Home Physiotherapy | REHAB | Facebook post, 23 Dec 2026 | Home visit price is by quote. Its map point is wrong, see below |
| Homelink Physio Home Visits | REHAB | Site blog, 16 Nov 2026 | RM195 is the first visit in the Kuala Lumpur area only |
| ADFM Dementia Helpline | NGO_SUPPORT | ADFM site post, 16 Dec 2026 | Helpline only. The support network itself is paused |
| Pearlcare Mobility Service | PATIENT_TRANSPORT | Facebook post, 8 Nov 2026 | Coverage and languages are from Facebook only. No price |
| iElder USJ Showroom | EQUIPMENT_HOME_MOD | Site blog, 24 Dec 2026 | RM49 to RM1,300. No fitting service stated for ordinary grab bars |
| Neolee Rehab Supply (Cheras showroom) | EQUIPMENT_HOME_MOD | Contact page updated 21 Nov 2026 | RM25 to RM329. Facebook shows a different phone, the site number is used |

## On hold (5)

| Place | Category | Latest sign | Why |
|---|---|---|---|
| Genting Dementia Care Centre | DAY_CARE | Star article, 15 Jul 2025 | No recent sign that it is open |
| KindNest Care Centre | NURSING_HOME | Website changed 9 Jul 2026 | No dated sign in the last three months. Details match on two sources |
| Lifelink Seribu Kasih | NGO_SUPPORT | Facebook post, 17 Nov 2026 | Active, but no postcode |
| OKYouGo Wheelchair Van | PATIENT_TRANSPORT | Facebook post, 21 Jun 2026 | No postcode, and no dated sign in the last three months |
| Jaga.Care Home Safety Setup | EQUIPMENT_HOME_MOD | Website changed 9 May 2026 | No postcode, company name, address or Malaysian phone. No one else mentions it |

## Problem in the app's own data

`postcode_centroids.csv` puts 47650 near central Petaling Jaya, about 16 km from Putra Heights, where Kinesio Rehab is. Distances from that postcode will be wrong until it is fixed.
