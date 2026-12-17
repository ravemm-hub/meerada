# Meerada — promotion kit (17.12.2026)

Ready-to-post drafts for **Search AI** (meerada.app) and the **Meerada app**. Nothing here has
been posted: every post goes out from the founder's own accounts, after he reads it.

## 0. Before the first post — three gates (otherwise launch traffic hits dead ends)

| # | Gate | Why it matters | Who | Time |
|---|---|---|---|---|
| 1 | **Engine keys on Render** (OPENAI_API_KEY, ANTHROPIC_API_KEY; Render dashboard → meerada-llmanager → Environment) | A visitor's *new* question today gets "not measured yet". With keys it answers live (cap $5/day, 3 live searches per visitor per day) | Founder | 3 min |
| 2 | **Analytics** — goatcounter.com/signup, site code `meerada` (free, no cookies) | The pages already call it; today every page logs an error and we see zero traffic | Founder | 2 min |
| 3 | **Mail for hello@meerada.app** — GoDaddy DNS has no MX record, so the address on the site bounces. Free fix: improvmx.com → alias hello@ → rave.mm@gmail.com, add its 2 MX + 1 TXT records in GoDaddy | Every page, sign-up error and outreach draft points there | Founder | 5 min |
| 4 | Google Search Console — add `https://meerada.app/`, HTML-tag method; paste the tag to Claude | Google indexing + query data. (Bing/IndexNow already notified: 100 URLs, 17.12) | Founder | 3 min |

Already done 17.12: sign-up alert (every sign-up → message in the Claude 🛠️ thread in the app),
share image for Search AI, sitemap rebuilt (11 main pages + 80 international question pages),
hidden half-built products (noindex + no links), the app page says Meera.

---

## 1. Product Hunt — Search AI

**Name:** Meerada Search AI
**Tagline (≤60):** Search the AIs, not the web — every AI engine at once
**Topics:** Artificial Intelligence · Search · SEO · Marketing
**Description (≤260):**
Ask one question; ChatGPT, Claude, Gemini and Perplexity answer at once. See what they agree on, where
they differ, which pages they read — with Google's list beside it. Businesses see whether they're in the
AI answer and what to fix first. Free.

**First comment (maker):**
> Hi PH 👋 I built Search AI because my customers stopped googling — they ask ChatGPT.
> So I measured what the AI engines actually recommend, next to Google, for the same questions,
> repeatedly. The gap shocked me: for "an immigration law firm in London", none of Google's top 10
> appeared in any AI answer. Same for wealth managers in Singapore.
> What you get: one question → every engine at once → agreement, differences, sources, and the old
> Google beside it. If you run a business, put in your site and see where you're missing among the pages
> the AI reads. Free during launch, no card. I'd love your hardest questions.

**Gallery:** 1) og-search.png 2) a result page (London immigration) 3) the "where you are missing"
box 4) the agreement line.

## 2. Hacker News — Show HN

**Title:** Show HN: Search AI – rank results by what the AI engines answer, next to Google
**Text:**
> We ask ChatGPT (web search), a reasoning ChatGPT variant and Claude the same question several times,
> extract the businesses/products each names, and rank by agreement (engine weight × share of runs ×
> 1/√position). Next to it: Google Maps' list for the same query, read on a date.
> Findings so far, 218 questions / ~1,600 answers: for local and professional services the overlap is
> small — 79% of 221 Google-listed businesses were never named by any engine. For "immigration law firm
> London", 0 of Google's top 10.
> We also fetch the pages the engines cited and check whether a given business is on them — that's the
> actual lever ("not on those pages → not in the answer").
> Caveats: API answers can differ from the consumer apps; small n per question; Gemini/Perplexity are
> being added. Raw data: meerada.app/visibility_state.json. Engine (Apache-2.0): github.com/ravemm-hub/meerada.

*(HN dislikes superlatives: no "the only". Post Tue–Thu, 14:00–16:00 UTC.)*

## 3. LinkedIn (founder's voice)

> I stopped trusting Google rankings this month.
> We asked ChatGPT, Claude and other AI engines the questions customers actually ask — "an immigration
> law firm in London", "a wealth manager in Singapore", "a dermatology clinic in Berlin" — many times,
> and compared their answers with Google's top results.
> London immigration law: 0 of Google's top 10 appear in any AI answer.
> Singapore wealth management: 0 of 10.
> The AI doesn't rank listings. It reads a handful of pages and names what those pages name.
> If you're not on those pages, you're not in the answer — however well you rank on Google.
> We built Search AI to show it, question by question: meerada.app
> Businesses can check themselves free and see what to fix first.

## 4. X / Threads (5 posts)

1. Google ranks pages. The AIs rank… something else. We measured it. 🧵
2. Same question to ChatGPT, Claude & co, many times, next to Google's top 10 for it.
   "Immigration law firm in London": 0 of Google's 10 appear in any AI answer.
3. Why: the engines read a small set of pages per question and name what those pages name. No page → no name.
4. So we built Search AI: one question, every engine at once — agreement, differences, sources, Google beside it. meerada.app
5. Run a business? Put in your site; it shows the pages the AI reads where you're missing. Free, no card.

## 5. Reddit (read each sub's self-promotion rules first; post as the maker, answer every comment)

- **r/SEO** (weekly self-promo thread only): the data post — "We compared Google's top 10 with what
  ChatGPT/Claude recommend for 218 questions. 79% of Google-listed businesses never appear." Link to
  raw data, tool in the comments only if asked.
- **r/SideProject**, **r/InternetIsBeautiful** (tool, no signup needed — it qualifies), **r/artificial**.

## 6. AI-tool directories (free listings; each needs an account = founder)

There's An AI For That · Futurepedia · Toolify · AI Tool Hunt · Future Tools · TopAI.tools · AlternativeTo
(as an alternative to Perplexity / Google). Text: the PH tagline + description above; image og-search.png.

---

## 7. The Meerada app

**One-liner:** Go out. With people. Today. Walks, runs, padel, yoga, coffee — real activities near you with
real people, and Meera, the AI that sets it up.
**Links:** App Store apps.apple.com/app/id6780445573 · Google Play play.google.com/store/apps/details?id=com.tryber.social · meerada.app/tribes.html

- **Product Hunt** (separate launch, ≥1 week after Search AI): tagline "Meet people by doing things —
  with an AI that plans it"; first comment = why (lonely cities, feeds full of strangers), what's in it
  (Meera, step leagues, pop-up parties), free.
- **Instagram / TikTok** (the app's audience lives there): 15-second screen recordings — a walk group
  filling up, a step-league leaderboard, asking Meera "find me a run tomorrow 7am". English + local
  language captions (international first).
- **Local communities**: run clubs, padel groups, expat groups — one post per city with a real Go Out
  already created there (never an empty city).
- Megaphone agent (docs/MARKETING-PLAN.md) still queue-only until channel tokens exist.

## 8. What we measure after each post
Visits (GoatCounter), Search AI searches (API logs), sign-ups (alert thread + search_claims),
app installs (store consoles). One line per post in this file: date · channel · visits · sign-ups.

## 9. Post log
| date | channel | what | link | visits | sign-ups |
|---|---|---|---|---|---|
| 17.12.2026 | LinkedIn (Rave Maymon, Anyone) | §3 post, link preview = og-search.png | https://www.linkedin.com/feed/update/urn:li:activity:7539339451383119872/ | — (no analytics yet) | 0 |
| 17.12.2026 | — | the LinkedIn post above was **deleted by the founder**: nothing goes out from his personal accounts (rule). Posting paused until a Meerada brand profile exists (maybe next week, founder's call) | — | — | — |

Not posted 17.12 (founder said "post without the gates"): X, Hacker News and Product Hunt are not signed in
in his Chrome (sign in once, then Claude posts §4, §2, §1); Reddit is blocked for the browser extension, so
§5 is posted by hand. Before the posts the site's claim was corrected: ChatGPT and Claude answer today,
Gemini and Perplexity next (home, company, share image).
