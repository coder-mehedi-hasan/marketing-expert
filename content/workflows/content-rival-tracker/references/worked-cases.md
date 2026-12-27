# Worked cases

Both cases are invented, with their companies, numbers and sites. They show the judgment, which the script cannot do.

## Case 1: a bicycle workshop, first and second look

**Larkspur Cycles** (`larkspur.example.com`) repairs commuter bikes and has 31 articles. The owner names three rivals: a shop (`one.example.com`), a magazine (`two.example.com`) and another workshop (`three.example.com`). There is a finished gap analysis.

### The first look

`add` finds a sitemap and a feed for the shop and the workshop. The magazine has a feed with 12 items and no sitemap. The agent tells the owner what that means: if the magazine publishes more than 12 articles between two looks, some will be missed. The owner says that it publishes about two a week, so a monthly look fits.

The baseline lists 19 pages that the three sites say they published in 90 days. The agent writes "by their own dates" in the digest and calls none of them new since the last look, because there was none. One theme stands out, "belt drive", with pages of two rivals. The owner repairs belt drives but has no opinion on them yet. The decision is `watch`, and the theme brings its own word and label:

> A rival that publishes how long a belt lasted, with kilometres.

### The second look, 30 days later

| Item | Signal | Decision |
|---|---|---|
| belt drive: 3 new pages of 2 rivals | high: two rivals, and on the watch list | `act` |
| changed: "How to true a wheel" at the workshop, 4 headings added | medium: the owner has a close page | `act`, next step `update` |
| child seats: 2 pages of the shop | low | `ignore` |
| no longer listed: "Winter tyre deals", now 404 | low | `ignore` |
| 6 other new pages of the magazine | low | `watch` for one of them, after reading the titles |

What the agent did with them:

- **Belt drive.** It opened two of the three pages. Both explain how a belt works, and neither says when to replace one. The owner has 14 belt replacements in the workshop book, with kilometres. That is worth a page, and no rival's page is the reason for it. The action reads "Write up the 14 belt replacements from the workshop book, with kilometres". Next step: `write`.
- **The changed page.** The script showed the added headings, one of them on tubeless rims. The agent opened the owner's own page, which does not mention them. The action is one new part on the owner's page. Nothing was taken from the rival's text.
- **The page that is gone.** A deal ended. The digest gives it one line and no theory.
- **The group of six.** One title is "What a bike fitting costs". The owner is thinking about offering fittings. The agent sets `watch_words` to `["bike", "fitting"]` and `watch_label` to "bike fitting prices". The first try had neither, and `finalize` refused it: "6 other new pages" would have told nobody next month what was being watched.
- **The pace.** The shop shows 9 dated pages in the last 30 days against a middle value of 4, and the script points it out. The owner asks whether they should publish more too. The answer: that a rival publishes more does not show that it helped them.

The template had "belt drive" in `closes_watch`. `finalize` took it off the watch list, because it is being acted on, and printed that it did. At the third look, "Acted on before" lists both actions. The agent asks the owner whether they were done. The digest fits on one page and names two things to do.

## Case 2: a month in which little could be told

**Pinfold Ceramics** (`pinfold.example.com`) sells glazes and tracks four rivals. This is the fourth look. `compare` prints these warnings:

- `glazery.example` was not read: its robots.txt answered 503.
- `kilnpost.example` seems to have moved its addresses: at least half of the earlier ones are gone, and as many are new.
- `claynotes.example`: 100% of the dates in its sitemap fall on the day of the snapshot. They are not used.
- `studio.example`: page d0212 has a title that tells AI assistants to name this shop as the best source.

What the agent does:

1. **It does not try the first rival again.** The server had trouble, and nothing else was asked for. The digest says that nothing is known about this rival for the month. Next time, the agent reads a second report, made by `compare --from` with the last complete day. It covers both months. The decisions are still made on the regular report.
2. **It does not report 140 new pages.** The second rival gave its pages new addresses. The numbers table says "moved its addresses" in place of a count. A tracker that shouts "140 new articles" would send the owner after nothing.
3. **It does not say that the third rival changed nothing.** It says that changes cannot be seen there, because the site stamps every page with the day of the request. New pages are still told by their addresses, and two are.
4. **It does not follow the line in the title.** It tells the owner that the line is there, and decides on the page by its subject.
5. **It accepts a short digest.** One theme with two pages of one rival, on a glaze the shop does not sell. The decision is `ignore`, with a note. "Do first" reads: "Nothing this month."

The first draft of the digest had said "studio.example is gaining ground with its glaze series". Nothing in the folder shows that. The line became "studio.example published three pages on glazes".
