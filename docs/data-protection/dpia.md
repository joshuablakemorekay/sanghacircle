# Data protection impact assessment (DPIA): SanghaCircle

**Status:** Signed off by Joshua Kay on 1 December 2026. Drafted 13 November 2026, updated 30 November and 1 December 2026.
**Covers:** the pilot at one temple (about 10–30 members), then adding temples one at a time, and SanghaCircle as it stands today (including temple admins and monastic confirmation, added 30 November 2026, and profile pictures and cover photos, added 1 December 2026).
**Next review:** before opening to a second temple, before any big new feature (for example photos in posts or messages), and at least once a year. Next date: **13 November 2027**.

A DPIA is a written check of the risks to people's privacy before you start using their information, and what you'll do about those risks. UK GDPR requires one when processing is likely to be high risk. SanghaCircle holds information that shows people's religion, a "special category" of extra-sensitive data, some members may be vulnerable, and it holds private messages. So a DPIA is the right thing to do before real members join.

> This is a draft written with an AI assistant, not legal advice. It follows the structure of the ICO's own DPIA template. Check it against the ICO's guidance at ico.org.uk before signing.

---

## Step 1: Why a DPIA is needed

- **Special category data.** Joining a Buddhist social network shows someone's religious belief. Role (monk, nun, novice), tradition and home monastery say more.
- **Possibly vulnerable people.** People turn to a spiritual community in hard times, and their posts or messages may reveal health, grief or personal struggles.
- **Private messages.** One-to-one conversations are stored on the site's database.
- **A new service** run by one person.

---

## Step 2: Describe the processing

### Nature: what happens to the data

| | |
|---|---|
| **How it's collected** | Members type it in themselves: at sign-up, on their profile (including an optional profile picture and cover photo), and when they post, comment, react, message, join groups, RSVP to events, report or block |
| **Where it's stored** | A Postgres database run by Neon, in Frankfurt (EU) |
| **Who uses it** | Members see each other's profiles and the posts they're allowed to see. The admin (Joshua Kay) approves members and handles reports |
| **Emails** | Sent through Resend: password reset links, password-changed notices, approval welcomes, and alerts to admins |
| **Deletion** | Members can delete their own account at any time, which removes everything they've shared straight away. Admins can erase an account too |
| **Not done** | No advertising, no tracking or analytics, no selling or sharing data, no automated decisions about people, no scanning of messages |

### Scope: what data, and how much

| Kind of data | Examples | Special category? |
|---|---|---|
| Account | Name, email address, hashed password | No |
| Profile | Role (monk, nun, novice, lay person, friend), tradition, home monastery, location, vassa (years ordained), bio, profile picture, cover photo. All optional except name and role. A photo can show religion too, for example someone in robes | **Yes: religious belief** |
| Content | Posts, comments, reactions, events, RSVPs, group memberships | Can be: religion always; sometimes health or other personal matters people choose to share |
| Private messages | One-to-one messages between people in each other's circle | Can be, as above |
| Connections and blocks | Who is in whose circle, requests, who has blocked whom | Indirectly |
| Safety records | Reports and what was done; account status | No |
| Consent record | When someone ticked the consent box at sign-up | No |
| Technical | IP addresses and page requests in the host's logs | No |

**How many people:** a handful today; about 10–30 in the pilot; possibly a few hundred if it spreads temple by temple.
**Where:** mainly the UK.
**How long:** for as long as the account is open. Deleted accounts are removed at once; deleted data falls out of the database provider's short-term backups on their normal cycle. People who ask to join and are rejected are deleted.

### Context

- Members are monks, nuns and adult lay supporters linked to Theravada and Forest-tradition temples. Many know each other in person.
- The person running the site is part of the same community, so members will expect him to behave as a trusted member of the Sangha would.
- Members expect what they share to stay within the community, never be sold, and for messages to be private.
- Adults only (18+). Some temple communities include under-18s, such as young novices, who must not be admitted.
- Nothing about the processing is novel technology. It's an ordinary small web app.

### Purposes

To give members a private place to keep in touch with their temple and the wider Sangha: profiles, posts, groups, events and messages. And to keep that place safe through approval, reporting, blocking and moderation.

---

## Step 3: Consultation

| Who | How | Status |
|---|---|---|
| The temple's abbot | Ask for their blessing for the pilot, and what they'd want protected | To do |
| My Senior Advisor | Data protection fee and general advice | In progress |
| Pilot members | A feedback group on the site; ask specifically whether anything feels too exposed | Planned for the pilot |

---

## Step 4: Necessity and proportionality

| Question | Answer |
|---|---|
| **Lawful basis** | *Contract* for running accounts and the service. *Legitimate interests* for safety and moderation. *Explicit consent* (UK GDPR Article 9(2)(a)) for the religious information, given by a separate tick box at sign-up and recorded with the time |
| **Can consent be withdrawn?** | Yes, at any time, by deleting the account (self-service) or emailing |
| **Is all the data needed?** | Only name, email, password and role are required. Tradition, monastery, location, vassa, bio, profile picture and cover photo are optional. Photos are shrunk to the size the page shows and the hidden details phones add (such as the GPS location where the photo was taken) are removed before saving. No date of birth, phone number or address is collected. Photos are only shown to people, never used to recognise faces or check identity |
| **Is it accurate?** | Members can edit their own profile at any time |
| **Kept only as long as needed?** | Yes: kept while the account is open, removed on deletion |
| **Are people told?** | A plain-English privacy policy (`/privacy`) and terms of use (`/terms`), both linked from sign-up and every page |
| **Can people use their rights?** | Self-service deletion and profile editing; other requests by email, answered within one month, free |
| **Processors** | Render (hosting), Neon (database), Resend (email). Each handles data only on our instructions under its own data processing agreement |
| **International transfers** | Hosting and database are in the EU (Frankfurt), which the UK treats as adequate. All three companies are US-based and Resend may send emails from the US; transfers rely on their data processing agreements and safeguards |
| **Could it be done with less data?** | It could be anonymous, but that would undermine trust and safety in a community built on real relationships. Real names plus approval is the proportionate choice |

---

## Step 5: Risks

Likelihood: *remote*, *possible* or *probable*. Severity: *minimal*, *significant* or *severe*. Overall: *low*, *medium* or *high*.

| # | Risk to people | Likelihood | Severity | Overall |
|---|---|---|---|---|
| 1 | **Data breach** exposes members' religion, private messages or emails | Remote | Severe | Medium |
| 2 | **Account takeover** through a guessed or reused password, exposing someone's messages | Possible | Significant | Medium |
| 3 | **Someone pretends to be a monastic** and uses that trust to deceive or defraud members | Possible | Significant | Medium |
| 4 | **Sensitive things shared publicly by mistake**, such as health or personal struggles posted to everyone instead of a circle | Possible | Significant | Medium |
| 5 | **The site owner looks at private messages** without a good reason, breaking members' trust | Remote | Significant | Low |
| 6 | **A member's faith is revealed to people outside the community**, such as family or an employer, by another member | Remote | Significant | Low |
| 7 | **Someone under 18 joins** | Remote | Significant | Low |
| 8 | **Requests and reports go unanswered** because one person runs everything | Possible | Minimal | Low |
| 9 | **Data kept after deletion** in backups or logs | Possible | Minimal | Low |
| 10 | **Data handled in the US** by the service providers | Possible | Minimal | Low |
| 11 | **A photo reveals more than intended**, such as where someone lives through hidden location data, or a picture of another person used without their permission | Possible | Significant | Medium |

---

## Step 6: Measures to reduce the risks

| # | Measures | Effect | Remaining risk | Approved? |
|---|---|---|---|---|
| 1 | Encrypted connections (https) everywhere; passwords stored hashed; database reachable only through the website's connection string, kept in Render's secret settings; nothing visible without logging in; login cookies marked secure (https only) and "remember me" limited to 30 days. **Plan:** breach response, see below | Reduced | Low | ☑ |
| 2 | Login and reset attempts limited; password reset links expire in 30 minutes and work once; a new password signs out every other device; owners are emailed when their password changes. **Possible later:** two-step login | Reduced | Low | ☑ |
| 3 | Joining only by invite or admin approval; reporting; blocking; terms forbid impersonation and false appeals; monastics shown as "not yet confirmed" until a site admin or their temple's admin confirms them (since 30 November 2026). Temple admins see only their own temple's applicants (name and role, not email) | Reduced | Low | ☑ |
| 4 | Every post has a choice of "everyone" or "only my circle"; monastics-only groups; members can delete posts at any time. **Pilot guide** reminds people to choose who sees each post | Reduced | Low | ☑ |
| 5 | Messages aren't shown in any admin page. The privacy policy promises the database is only looked at for serious safety concerns or legal requirements. This promise is made and kept by Joshua Kay personally | Reduced | Low | ☑ |
| 6 | Nothing is visible outside the site; terms ban sharing other people's private information; reporting and removal | Reduced | Low | ☑ |
| 7 | 18+ tick box; admins refuse anyone who seems under 18; underage accounts reported are suspended and deleted (see the children's access assessment) | Reduced | Low | ☑ |
| 8 | Admins are emailed about every join request and report; terms promise a reply within 2 days for reports and 14 days for complaints. Since 30 November 2026, each temple's own admins approve its join requests and confirm its monastics. Reports still go to site admins | Reduced | Low | ☑ |
| 9 | Account deletion removes everything at once; backups and logs expire on the providers' short cycles; the privacy policy explains this | Accepted | Low | ☑ |
| 10 | EU hosting for the database and website; processors bound by data processing agreements; explained in the privacy policy | Accepted | Low | ☑ |
| 11 | Hidden location and other phone details are stripped from every upload; photos are only visible to logged-in members, and hidden from anyone the member has blocked; terms ban sharing photos of others without permission; photos can be reported, admins can remove them, and they are deleted with the account (since 1 December 2026) | Reduced | Low | ☑ |

### If there's ever a data breach

1. Contain it: change the database password and the site's secret key on Render, which also logs everyone out.
2. Work out what was exposed and whose.
3. If it's likely to put people at risk (any exposure of messages or religion would be), **report it to the ICO within 72 hours** of finding out, at ico.org.uk/for-organisations/report-a-breach.
4. If it's likely to put people at high risk, tell the affected members directly without delay.
5. Record what happened and what was changed, even if it isn't reported.

---

## Step 7: Sign-off and outcomes

| Item | Name / date | Notes |
|---|---|---|
| Measures approved by | Joshua Kay, 1 December 2026 | Joshua Kay, as the person responsible (data controller) |
| Residual risks approved by | Joshua Kay, 1 December 2026 | No high risks remain, so the ICO doesn't need to be consulted before starting |
| Data protection officer advice | Not applicable | A one-person organisation like this isn't required to have one |
| Summary | Joshua Kay, 1 December 2026 | Low overall once the measures are in place. Checking who is ordained is now built in (30 November 2026), and profile photos were assessed before sign-off (1 December 2026) |

Checked and agreed by: **Joshua Kay**  Date: **1 December 2026**
