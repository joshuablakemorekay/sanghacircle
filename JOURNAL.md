# Development Journal — SanghaCircle
A chronological log of key developments, decisions and learnings throughout this project.

---
## 26 October 2026 — Building SanghaCircle, from idea to live site

**Type:** Milestone

**TL;DR**
- Built and deployed a Facebook-style network for the Sangha in two days.
- Moved the database to Neon before Render's free one could expire.
- Ran an engineering pass: login limits, self-service delete, a faster feed, real migrations.

**What I built or did**
It started with one message:

> Communication is clearly an issue amongst the Sangha in the UK or Globally. Let's build a communication platform like Facebook—designed for the Sangha and call it SanghaCircle

Who is it for?

> I want it to include everyone: Monks, Nuns, Laywomen, Laymen, Even Wider society if they are interested and wish to be a part of this niche social networking platform.

It now has profiles, a feed with Sādhu/Mettā/Anumodanā reactions, circles, groups, events, messages, invite-only joining, a privacy policy and 15 UK Thai temples.

**Why I did it this way**
Free-text profile fields invite nonsense:

> It needs a dropdown providing all the different Buddhist traditions otherwise people will take the piss and put what they want.

So traditions and monasteries come from fixed, admin-approved lists.

**What I learned**
A free tier's limits are part of the architecture. I questioned the Render database:

> sounds like a nuisance. How about using neon database?

Neon fitted with no code change. Cloudflare's database would have meant a rewrite.

### How We Did It
1. Chose who it's for, the first features and invite-only joining.
2. Built the Flask app with tests, then deployed it to Render.
3. Locked the admin role to my email, so a stranger couldn't claim it first.
4. Moved the database to Neon. A screenshot showed the only Neon project was ThaiBridge's live database, so I made a separate one.
5. Added the tradition dropdown, the monastery picker and the starter temples.
6. Wrote the privacy policy, with explicit consent and account deletion.
7. Made the repo private until launch, and ran the engineering pass.

### Engineering Contribution
*Decisions made:*
- **Neon instead of Render's database or Cloudflare D1.** Render's free database expires after 30 days. D1 is built for Cloudflare Workers, not a Flask app.
- **Monasteries come from approved groups, not an imported directory.** Importing OpenStreetMap would have been big but messy. Linking to groups makes each monastery a real community.
- **Frankfurt, not London, for the database,** because the app server is in Frankfurt and every page makes several database calls.
- **Narrowed traditions to Theravada and forest traditions for launch,** with the repo kept private until the marketing campaign.

*Improvements made to generated code:*
- **Login limits** (10 tries in 15 minutes). This needed `ProxyFix`, or every visitor would share Render's proxy address and one person's typos would lock out everyone.
- **Self-service account deletion** with a password check, which the last admin can't use on themselves. It makes the privacy policy's promise real.
- **Feed loads in batches:** 49 queries down to 13 for 20 posts, measured. A test now stops this sliding back.
- **Hand-written column patching replaced with Alembic migrations.** The existing live database is adopted, not rebuilt. While doing this I found that Alembic's default logging setup would have switched off the app's error logs on Render, and fixed it.
- Earlier fixes: Neon dropping idle connections (`pool_pre_ping`), and stopping a stranger claiming admin on the fresh site.

*Accepted as-is vs engineered on:* Most first-draft code went in unchanged. My contribution was product direction, the decisions above, and review that led to about a dozen follow-up fixes. This entry also records honestly that my "Neon URL is saved" first attempt didn't take, and was diagnosed before the old database was deleted.

**References**
[Neon pricing](https://neon.com/pricing) · [Cloudflare D1](https://developers.cloudflare.com/d1/build-with-d1) · [Wikipedia: Buddhist temples in the UK](https://en.wikipedia.org/wiki/List_of_Buddhist_temples_in_the_United_Kingdom) · [Forest Sangha UK](https://www.forestsangha.org/monasteries/category/United+Kingdom)

---
## 7 December 2026 — Going public: temple names out, README and screenshots in

**Type:** Milestone

**TL;DR**
- Made the repo public, after checking 73 commits for secrets and stripping the trial temples' names.
- Rebuilt the README for portfolio readers, with screenshots from made-up demo data.

**What I built or did**
It started with a question:

> Should we make SanghaCircle public on repo now?

A scan found no passwords or keys, but the pilot docs named both trial temples. The abbots blessed a trial, not being named in public code, so:

> swap the temple names first

Then I went public, polished the README, and asked for screenshots:

> take the screenshots from the demo data

**Why I did it this way**
The live site is invite-only, so screenshots are the only way a reviewer can see it. Demo data on a throwaway database means no real member appears.

**What I learned**
Going public is a privacy decision as well as a code one. A clean secrets scan didn't mean the repo was ready to share.

### How We Did It
1. Scanned every commit for secrets, database addresses and personal details.
2. Replaced the temple names in the pilot docs and print pack, then made the repo public.
3. Rewrote the README: pitch, why, features, stack, run steps, lessons.
4. Seeded a scratch database, took three screenshots and cropped them.

### Engineering Contribution
*Decisions made:*
- **Kept the starter temple list unchanged.** It's a public directory and doesn't reveal the trial.
- **Didn't rewrite git history.** The names stay in old commits, which takes digging to find. Rewriting history would have broken every existing commit link.
- **Screenshots from seed data, not the live site,** so no real member is shown.

*Improvements made to generated code:* none. This session was docs and settings only.

*Accepted as-is vs engineered on:* I checked the README draft against the code. A made-up reason for building the app ("scattered chat groups") was replaced with my own words from day one.
