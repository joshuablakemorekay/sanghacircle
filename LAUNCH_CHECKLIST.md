# Launch Checklist — SanghaCircle

Everything that must be done before SanghaCircle is promoted to the public.

## Legal

- [ ] **Pay the ICO data protection fee** (tier 1, £52 a year, or £47 by direct debit).
  - Re-check first, as explained in the SMOALD note `To Do\ICO Data Protection Fee.txt`. Only real people's data counts, not code.
  - Self-assessment done on 26 October 2026: the result was "you need to pay". Not yet on the register.
  - Pay at https://ico.org.uk/for-organisations/data-protection-fee/ before launch, or before ThaiBridge AI takes real payments, whichever comes first.
  - The fee covers me as a sole trader, so one payment covers SanghaCircle, ThaiBridge AI and SMOALD.
  - Afterwards, check that "Joshua Kay" shows up at https://ico.org.uk/ESDWebPages/Search.

- [ ] **Ask my Senior Advisor about the ICO fee** using `SMOALD\To Do\ICO Fee - Note for my Senior Advisor.txt`, then pay or record why not.
- [x] Terms of use and community guidelines live at `/terms`, agreed to at sign-up.
- [ ] **Read and sign off** the Online Safety Act assessments in `docs/online-safety/`:
  - [ ] `illegal-content-risk-assessment.md`
  - [ ] `children-access-assessment.md`
- [ ] **Read and sign off** the data protection documents in `docs/data-protection/`. They're needed because members' religion is "special category" data:
  - [ ] `dpia.md` (tick each measure in Step 6)
  - [ ] `record-of-processing.md`

## Temple pilot

- [ ] Ask the abbot to bless the trial at the temple.
- [x] Test every feature on my phone with a test account, then delete it.
  - Done 30 November 2026: a full test of a local copy (fixed three bugs), then a check on my iPhone of the live site, logged in as joshua@smoald.com (admin).
- [ ] Create the trial invite code on the admin page and add it to `docs/pilot/how-to-join.md`.
- [ ] Start a "SanghaCircle feedback" group.
- Everything is collected in `SMOALD\sanghacircle\SanghaCircle Pilot Launch Pack.pdf` (OneDrive).

## Site setup

- [ ] Change `ADMIN_EMAIL` on Render to joshuablakemorekay@gmail.com, then sign up with it to claim admin.
- [x] Confirm the name "Wat Mahathat UK" in `starter_monasteries.py`. Confirmed correct on 30 November 2026.
- [x] Add password reset by email, so members who forget their password aren't locked out.
  - Live since 13 November 2026. A real reset email reached joshua@smoald.com and its link opened the reset form.

## Opening to more temples

- [x] Temple admins: each temple's admins let in their own people and make their own invite codes ("My temple" page). Built 30 November 2026.
- [x] Temple invite codes: joining with one sets that temple as the person's home.
- [x] Monk, nun and novice confirmation: shown as "not yet confirmed" until a site admin or their temple admin checks them.
- [x] "Change my password" on the Edit profile page.
- [ ] After deploying, confirm any existing monastics on the admin page (everyone starts unconfirmed).
- [ ] For each new temple: approve its monastery group, appoint its temple admin (from the temple's page, "Make admin"), and give them `docs/pilot/temple-admin-guide.md`.
- Slow first load: the free Render plan sleeps when idle, so the first visit can take up to a minute. Kept free on purpose (keeping it awake would use up the free hours that Design a Life and Samsara Online need). The join guide warns people.

## Going public

- [ ] Make the GitHub repo public when the marketing campaign is ready.
