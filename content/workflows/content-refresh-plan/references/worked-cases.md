# Two worked cases

Both companies are invented, and so are their numbers. The diagnoses, suggestions and dates are what the script gives for these numbers on 1 December 2026.

## Case 1: six pages, five different answers

**Marlpit Garden Tools** sells hand tools. Its guides at `https://marlpit.example/guides/` bring in people who go on to buy. The user gave two exports, filtered to `/guides/`: the last 3 months against the 3 months before, and against the same months last year. They can spend 4 hours a week.

The file had 8 pages. The script picked 6:

| Page | Clicks before | Now | Last year | Position | Impressions | Diagnosis | Suggested |
|---|---|---|---|---|---|---|---|
| Best secateurs for 2024 | 720 | 310 | 690 | 4.8 to 9.1 | 14,800 to 12,400 | `lost_position` | update |
| How to sharpen secateurs | 340 | 190 | 310 | 5.2 to 5.4 | 8,500 to 8,200 | `fewer_clicks_same_place` | retitle |
| Choosing a compost bin | 85 | 0 | 70 | 7.9 to none | 2,600 to 0 | `gone` | investigate |
| How to make leaf mould | 21 | 14 | 64 | 7.4 last year to 13.2 | 1,500 last year to 410 | `lost_position`, as a `slow_decline` | update |
| Cleaning garden tools | 60 | 66 | 41 | 12.1 to 11.6 | 3,600 to 3,900 | none, `within_reach` | expand |
| Watering a garden in a dry summer | 980 | 420 | 400 | 4.3 to 4.1 | 21,500 to 9,800 | `fewer_searches` | leave |

The watering guide lost more clicks than any other, 560 of them, and stands last. It is level with last year, so none of that loss counts towards the order. "How to identify your soil" has 2,100 clicks and is not falling. It was listed as a page to protect.

The leaf mould guide would have been missed without last year's file. Between the two recent periods it lost 7 clicks, under the threshold of 10. Against the same months last year it went from 64 to 14, and that is the comparison its reason gives.

After step 1 the agent asked for the searches. The user had a file with pages and queries, which covered all but two of the picked pages: the compost bin and leaf mould guides.

What the agent decided, having read each page:

**Best secateurs: update, priority 1, 6 hours.** Agreed. The title says 2024, a price is dated March 2024, and the link to the Wren 5 in the shop answers 404. The main search "best secateurs" fell from 390 clicks to 130. "Best secateurs for small hands" held its place at 4.1 with 70 clicks. The brief lists it under "What must stay" and says that most of its words are under the heading "Best for small hands: Wren 5". That section stays. The changes:

- Check that the Wren 5 and the Oxbow Pro are still sold. Replace any that is not, and mend the link to the shop.
- Check every price, and say in the first paragraph when they were checked.
- Add a section on ratchet secateurs: who they suit, and one pair the shop sells.

The address has no year in it and stays. `change_date` is true, because the picks and prices change.

**How to sharpen secateurs: retitle, priority 1, half an hour.** Agreed. It is shown as often as before, in the same place, and its CTR went from 4.0% to 2.3%. The page is recent and correct. The new title says what the reader needs: "How to sharpen secateurs in ten minutes with one file".

**How to make leaf mould: update, priority 2, an hour and a half.** Agreed. Nobody has touched it since October 2022, and it still talks about the heap of that year. The change asks the workshop what became of it. The user was asked for its searches as well, because the brief cannot name any yet.

**Choosing a compost bin: investigate.** The page carries noindex. Somebody has to say whether that was meant before anyone edits a word.

**Cleaning garden tools: expand, priority 2, 2 hours.** Agreed. It is shown 980 times for "vinegar rust garden tools" and never mentions vinegar. A short section on it belongs there. The agent did not make up the soaking time. The change asks the workshop for it.

**Watering a garden: leave.** Agreed. The 3 months before were June to August, when people look this up. The page has slightly more clicks than in the same autumn months a year ago, so nothing suggests that it got worse.

The first plan was refused:

```
refresh-out/03_plan.json is not ready. 2 problems:
  - https://marlpit.example/guides/sharpen-secateurs/: change_date must be false for retitle. Google names changing a page's date when its content has not substantially changed as a sign of content made for search engines (its page on helpful content)
  - https://marlpit.example/guides/compost-bins/: investigate needs a note saying what to find out
Nothing was written.
```

With both put right, the schedule came out at 10 hours in 3 weeks:

| Week | Page | Action | Hours | Look again on |
|---|---|---|---|---|
| 1 (7 to 13 December) | How to sharpen secateurs | retitle | 0.5 | 24 January 2027 |
| 1 to 2 (7 to 20 December) | Best secateurs | update | 6 | 31 January 2027 |
| 2 (14 to 20 December) | How to make leaf mould | update | 1.5 | 31 January 2027 |
| 3 (21 to 27 December) | Cleaning garden tools | expand | 2 | 7 February 2027 |

The retitle goes first because it takes less than an hour. The update of 6 hours starts in the 3.5 hours left of week 1 and runs into week 2.

How the report opened:

> Two things take minutes. Ask whoever runs the site whether noindex on "Choosing a compost bin" was meant: the page went from 85 clicks to none. Then give "How to sharpen secateurs" its new title.
>
> The first page to rework is "Best secateurs for 2024". It fell from 720 clicks to 310 after dropping from position 4.8 to 9.1, and one of its picks links to a page that no longer exists. The largest fall on the site, the watering guide, needs no work: it had about the same number of clicks a year ago.

## Case 2: one period, and a page that answers the wrong question

**Cobalt Ledger** makes invoicing software. Its help pages are at `https://cobalt.example/help/`. The user sent a single Pages export of the last 3 months, with 4 pages in it.

With one period, nothing can be said about decline. The script says so and picks only pages within reach:

| Page | Clicks | Impressions | Position | Suggested |
|---|---|---|---|---|
| Late payment letters | 38 | 5,200 | 12.4 | expand |
| Invoice numbers explained | 95 | 2,600 | 8.8 | expand |

"What is an invoice?", with 640 clicks, was left alone as the strongest page. The reason adds that nobody knows whether it is losing clicks.

The agent asked for a second period and for the searches of both pages. The user sent the searches of the first page only:

| Search | Impressions | Clicks | Position | Mark |
|---|---|---|---|---|
| late payment letter template | 2,900 | 14 | 12.8 | Not all of its words are on the page |
| overdue invoice email | 1,100 | 5 | 14.1 | Not all of its words are on the page |
| late payment interest | 600 | 16 | 6.2 | No heading names it |

**Late payment letters: suggested expand, decided rewrite, priority 1, 5 hours.** Overruled. The script saw missing words. The reader saw more: the page explains the law on interest, and most people who find it want a letter they can send today. A template added at the end would leave them scrolling past the law. The changes put a letter to copy first, then an email version, then the law in brief. The part on interest stays under a heading that names it, because "late payment interest" is the search the page does best on. The note says all this.

**Invoice numbers explained: suggested expand, decided leave.** Overruled. The suggestion came with the reason "Its searches are not known". The page answers its question fully, and nothing on it is out of date. Adding a section without knowing what people look for would be guessing. The note says to export its searches and decide then.

The top of the report said:

> **Only one period was given.** This plan cannot say which pages are losing clicks. It covers pages that already appear just short of the top results.

And under "Open questions":

- Can you export the same report compared with the previous period and with last year? Then pages that are falling can be found as well.
- What do people search for when they find "Invoice numbers explained"?
