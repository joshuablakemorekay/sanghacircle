# Launch Checklist — SanghaCircle

Everything that must be done before SanghaCircle is promoted to the public.

## Legal

- [x] **Pay the ICO data protection fee.** Paid on 6 December 2026, by direct debit (tier 1, £47 a year, renews automatically).
  - Registered as an individual / sole trader, Joshua Kay, trading as SMOALD. One fee covers SanghaCircle, Jaiway and SMOALD.
  - Self-assessment done on 26 October 2026: the result was "you need to pay".
  - [ ] When the confirmation email arrives with the registration reference, check that "Joshua Kay" shows up at https://ico.org.uk/ESDWebPages/Search and download the certificate.

- [x] ~~Ask my Senior Advisor about the ICO fee~~. No longer needed: I paid it myself on 6 December 2026.
- [x] Terms of use and community guidelines live at `/terms`, agreed to at sign-up.
- [x] **Read and sign off** the Online Safety Act assessments in `docs/online-safety/` (signed off 1 December 2026):
  - [x] `illegal-content-risk-assessment.md`
  - [x] `children-access-assessment.md`
- [x] **Read and sign off** the data protection documents in `docs/data-protection/` (signed off 1 December 2026). They're needed because members' religion is "special category" data:
  - [x] `dpia.md`
  - [x] `record-of-processing.md`

## Temple pilot

The trial runs at two temples: **Wat Mahathat UK** and **Wat Buddhapadipa**. I look after both as site admin for now.

- [x] Ask the abbots to bless the trial. Both temples gave their blessing (confirmed 3 December 2026).
- [x] Test every feature on my phone with a test account, then delete it.
  - Done 30 November 2026: a full test of a local copy (fixed three bugs), then a check on my iPhone of the live site, logged in as joshua@smoald.com (admin).
- [x] Make one invite code per temple (6 December 2026), from each temple's "Look after this temple" page, 50 uses each.
  - The codes are **never written in this repo** or posted online. They're hand-written on the printed flyers.
  - Tested on my phone the same day: the Wat Mahathat UK code let a test account straight in with the right home temple. The test account was then deleted.
  - An earlier Wat Mahathat UK code with the note "Trial" was made by mistake. It was never shared. (There's no way to switch a code off yet.)
- [x] Start a "SanghaCircle feedback" group (1 December 2026).
- [x] Print the join flyers: A5 landscape, two per A4 sheet, ink-saving design, one version per temple (6 December 2026). The wording matches `docs/pilot/how-to-join.md`. The flyer builder is kept in OneDrive `SMOALD\sanghacircle\builders\flyer\`.
- [ ] Write each temple's code on its flyers and hand them out in person.
- [ ] Confirm the monks, nuns and novices I know as they join.
- [ ] **Before I leave for Thailand on 9 January 2027:** make a trusted member at each temple a temple admin ("Make admin" on the temple's page), so someone can help while I'm away (9 January to 10 February 2027).
- Everything else for the pilot is collected in `SMOALD\sanghacircle\SanghaCircle Pilot Launch Pack.pdf` (OneDrive).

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
