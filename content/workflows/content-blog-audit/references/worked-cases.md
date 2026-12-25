# Two worked cases

The companies, posts and numbers are invented. The suggestions are what the script gives for these numbers.

## Case 1: a blog with search data

**Fernleaf Payroll** sells payroll software to firms with under 50 staff. The blog at `https://fernleaf.example/blog/` has 62 posts and exists to bring in trial sign-ups. The team exported the last 3 months from Search Console with the 3 months before beside them, filtered to `/blog/`, plus the Top linked pages file.

The file held 58 rows, well under 1,000. So the posts missing from it had no impressions, and their zeros are real.

Six of the 62 posts:

| Post | Clicks before | Clicks now | Impressions | Position | Words | Suggested |
|---|---|---|---|---|---|---|
| Payroll calendar 2025 | 1,240 | 610 | 14,800 | 7.2 | 1,310 | refresh |
| What is gross pay? | 1,860 | 1,980 | 31,000 | 2.8 | 1,240 | keep |
| Gross pay vs net pay | 90 | 95 | 6,200 | 9.1 | 680 | merge into "What is gross pay?" |
| Overtime rules explained | 25 | 22 | 5,400 | 5.6 | 1,450 | retitle |
| Our new office | 0 | 0 | 0 | | 90 | remove |
| First payroll checklist | 0 | 0 | 0 | | 210 | remove |

What the agent did with each, after reading them:

**Payroll calendar 2025: refresh, priority 1.** Agreed. Clicks fell by 51%, and the reason is on the page: the dates are last year's. The note says to put in the new year's dates, take the year out of the address if it is there, and check the bank holiday table. The comparison was with the previous period, and calendars have a season, so the report says that part of the fall may be the time of year.

**What is gross pay?: keep.** Agreed. It is the blog's strongest post.

**Gross pay vs net pay: suggested merge, decided expand, priority 2.** Overruled. The titles share the words "gross" and "pay", which is all the rule can see. The reader of this one wants the difference between the two, with an example payslip. The longer post never mentions net pay. Merging would lose a page that answers a question of its own, shown 6,200 times. Its answer is thin on examples, so it gets two.

**Overtime rules explained: retitle, priority 1.** Agreed. The post is sound and up to date, and position 5.6 is already good. But 0.4% of the people who saw it clicked, against a middle value of 2.1% for the blog's posts at positions 4 to 10. Its title tag was "Overtime rules explained", and the post is about overtime for salaried staff, which neither the title nor the description says. A new title takes ten minutes, so it goes first.

**Our new office: remove, priority 3.** Agreed. 90 words from seven years ago. Nothing on the site answers the same need, and the linked pages file does not list it, so the user was asked to check that no press page points to it. The note says no page fits, so the address will answer 410.

**First payroll checklist: remove with a redirect, priority 2.** Agreed, with care. It has no clicks and 210 words. It also has 19 links from 6 other sites, which came from a small business association's resource pages. Deleting it would waste them. The post "How to run your first payroll" covers every point, so `redirect_to` holds that address.

The first draft of the decisions file was refused:

```
blog-audit-out/03_decisions.json is not ready. 2 problems:
  - https://fernleaf.example/blog/gross-pay-vs-net-pay/: the action (expand) differs from the suggestion (merge), so it needs a note saying why
  - https://fernleaf.example/blog/our-new-office/: remove with no redirect_to needs a note saying why no other page fits
Nothing was written.
```

How the report opened:

> Two posts brought in most of the clicks, and one of them is losing them. "Payroll calendar 2025" went from 1,240 clicks to 610 while its dates went out of date. Update it first. Second, give "Overtime rules explained" a title that says who it is for: it is seen as often as its neighbours and clicked a fifth as much.

## Case 2: a blog with no search data

**Harbourline Kayaks** rents out kayaks and runs tours. Its blog at `https://harbourline.example/blog/` has 23 posts. Nobody has access to Search Console, and the person who built the site has left.

The audit ran on the pages alone. The summary's first line says so, and the report repeats it above everything else:

> **This audit has no search data.** It cannot say which posts bring visitors, which are losing them, or which have none. The decisions below rest on the pages alone.

Five of the 23 posts:

| Post | Words | Last touched | Suggested | Reason given |
|---|---|---|---|---|
| What size kayak do I need? | 840 | 1,240 days ago | refresh | Traffic is not known. Old |
| Kayak size chart | 260 | 1,900 days ago | merge into the post above | Shared title words: kayak, size |
| How to carry a kayak on a car roof | 910 | 300 days ago | keep | No rule asks for a change |
| Summer 2022 tours | 140 | 1,660 days ago | review | Traffic is not known. Short, old, and names 2022 |
| Drysuit care | 220 | 200 days ago | review | Traffic is not known. Short |

Nothing was suggested for removal. With no traffic numbers the script never suggests it, because a short old post may be the one that brings people in.

What the agent did:

**What size kayak do I need?: refresh, priority 1.** Agreed. Two of the boats it recommends are no longer rented out.

**Kayak size chart: merge, priority 2.** Agreed. It is a table that belongs in the sizing post, and the sizing post has none. The address redirects there.

**Summer 2022 tours: suggested review, decided remove, priority 3.** The script asked for a reader, and a reader settles it: this is a price list for a season that is over. The current tours page answers the same need, so it redirects there. Because the traffic is not known, the note asks the owner to look at the page's visits, if the website host keeps any, before switching it over. The tours page lies outside `/blog/`, so the crawl was run again with `--whole-site`: `finalize` accepts a redirect only to a page it has seen working.

**Drysuit care: suggested review, decided keep.** Overruled. 220 words, and all of them useful: how to rinse, dry and store a rental suit. The owner sends it to every customer who rents one. It does its job without a single search.

Under "Open questions" the report listed:

- Who can grant access to Search Console? With it, this audit can be run again in an hour, and the decisions on old posts may change.
- Do other sites link to "Summer 2022 tours" or "Kayak size chart"? Not known without the linked pages export.
