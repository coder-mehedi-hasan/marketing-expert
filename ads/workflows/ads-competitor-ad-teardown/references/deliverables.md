# Deliverables

- [The report](#the-report)
- [Which file is for whom](#which-file-is-for-whom)
- [The file you fill in](#the-file-you-fill-in)
- [The columns](#the-columns)

## The report

Write `ad-teardown.md` into the run folder. Take the numbers from `05_teardown.md`, and copy its tables as they are. For an advertiser with more than ten ads, keep the rows that the report speaks of and point to `ads.csv` for the rest. Leave out "What changed since last time" on a first run. Without ads of the user's own or with fewer than two rivals with ads, leave out "Where your ads differ from most" and say why under "Limits". Keep every other section.

```text
# Competitor ad teardown for [name]

[Date]. [n] ads of [n] advertisers, looked at in [library] ([n] advertisers) and [library] ([n] advertisers) on [dates], from [where].

**Start with this:** [one action, for example: "Put the 20% offer of ad B2 on the page it leads to."]

## In short

[Three to five sentences. What the rivals lead with, what they offer, what stands out for this user. What was not looked at. No forecast, and no word on which ads work]

## What this teardown can and cannot show

[The points from 05_teardown.md, shortened if you like, with none left out. It shows no spend, no clicks and no sales, and no estimate of them or of reach. A figure that a library itself publishes, such as reach or times shown, is copied as shown. A long run is no proof]

## Each advertiser's ads

[A short part for each: how many ads, active or not, new and long-running, the formats. Then the table. For more than ten ads: the rows this report speaks of, and "every ad is in ads.csv"]

## What repeats

[The same headline, body or offer in several ads. A burst of new ads]

## Angles side by side

[The table with what each label means. Say that the labels are your judgment, and name a doubtful one]

## Offers

[Each offer in the advertiser's words, with the number of ads]

## Where the ads lead

[The addresses, which are home pages, which pages were read, and whether they hold what the ad promises]

## Where your ads differ from most

[The findings D, in plain words, each with its counts. A difference is not a fault]

## Moves

| # | Move | Kind | Why | Rests on | First step | Watch |
|---|---|---|---|---|---|---|

## What changed since last time

[From changes.csv. An ad that is not in this look has not necessarily stopped]

## Limits

[What you found for each point of "Check before you use it", and which are still open. Who looked at each library, how, when, from where and with which filters, from "Who looked and when". Which rows rest on typed text. What was not looked at and why]

## Open questions

[What only the owner knows, and what you assumed because no answer came]
```

## Which file is for whom

| File | Written by | For |
|---|---|---|
| `ad-teardown.md` | You | The owner |
| `ads.csv` | finalize | The owner: every ad, one row each |
| `advertisers.csv`, `angles.csv`, `offers.csv`, `landings.csv` | finalize | The owner, for sorting and filtering |
| `findings.csv`, `moves.csv` | finalize | The owner and whoever does the work |
| `changes.csv` | finalize, on a later run | The owner |
| `05_teardown.md`, `05_teardown.json` | finalize | You, for the report |
| `02_found.md` | start, look, landing | You, before you fill in the rows |
| `03_ads.json` | start, then you | finalize, and the next run |
| `01_run.json`, `looks/`, `04_landings.json`, `landings/` | start, look, landing | Checking. Not for publishing: treat the texts as the advertisers' property. Google's terms say so for its Center |

"Check before you use it" in `05_teardown.md`, and `cautions` in `05_teardown.json`, hold the same list: one line that counts the looks, then the points to settle. Each look has its own line under "Who looked and when". "Where the ads lead" lists the hosts that the ads show. Finding P7 counts only ads with a full address.

Keep the run folder. The next run needs `01_run.json` and `03_ads.json`.

## The file you fill in

`03_ads.json` is the only file you edit. Fields other than those below are refused.

| Field | What to write |
|---|---|
| `run` | Leave it. It ties the file to its run |
| `market` | One line on who buys, and where |
| `angle_labels` | A list of `{"label": "...", "means": "..."}`. `means` says in one line what an ad with this label leads with. `other`, for an ad that fits no label, has to stand here too |
| `sources` | One entry for each advertiser and library, see below |
| `moves` | At most ten, see below |
| `notes` | One text: your reasons, and what you found for each point to check |

An entry in `sources`:

| Field | What to write |
|---|---|
| `advertiser`, `role`, `library` | Leave them |
| `listed_as` | The advertiser's name as the library shows it |
| `marker` | Optional: a line that stands once in every ad, with `#` for digits, as "Lines that repeat with other digits" in `02_found.md` shows it, such as `Library ID: #` or `Ad # of #`. Both examples are invented: copy what the saved page shows |
| `stated_count`, `stated_count_as_shown` | The number of ads that the library states, and its words. Else null and empty |
| `nothing_found` | The library's own words when it shows no ad. Then there are no rows |
| `skip` | A reason to leave the source out. Its rows are then neither checked nor counted |
| `ads` | The rows |

A row in `ads`:

| Field | What to write |
|---|---|
| `ad` | A short key of your own, used once for each advertiser |
| `view` | The label of the view the row comes from |
| `library_id` | The library's own number for the ad, copied. Else empty |
| `status`, `status_words` | `active`, `inactive` or `not shown`, and the library's words, if it has any |
| `started`, `started_as_shown` | The date as `2026-12-31`, or null, and the words that hold it |
| `ended`, `ended_as_shown` | The last date the library gives: an end date or a "last shown" date |
| `format` | `image`, `video`, `carousel`, `text`, `other` or `not said` |
| `versions`, `versions_as_shown` | How many versions the library counts, and its words. Else null and empty |
| `headline`, `body` | Copied. `body` may be one unbroken part of the text |
| `cta` | The words on the button |
| `offer_kind` | `none`, `discount`, `free trial`, `free shipping`, `bundle`, `gift`, `guarantee`, `financing` or `other` |
| `offer_as_shown` | The words of the offer. Empty for `none` |
| `angle` | One of your labels. Empty for an ad without readable words |
| `proof_as_shown` | What the ad gives as proof, such as a rating |
| `landing_as_shown` | The target as the library shows it. It can be a bare host |
| `landing_url` | The full address, when the text or its links hold one |
| `published` | A list of `{"what": "...", "as_shown": "..."}` for figures the library publishes. `what` is `spend`, `impressions`, `reach`, `recipients`, `times shown` or `audience size`. `as_shown` is the line as the library shows it |
| `note` | Anything else. A figure in it has to stand in the view. An ad without words needs one |
| `carried` | Written by the tool on a later run. Leave it |

A move:

| Field | What to write |
|---|---|
| `move` | What to do, in one sentence |
| `kind` | `fix`, `test` or `ask` |
| `why` | The reason, with figures only from what it rests on |
| `rests_on` | A list of codes (`"D1"`), ads (`"Tarn / A1"`) or advertisers (`"Tarn"`) |
| `first_step` | What somebody does this week |
| `watch` | What to look at in the user's own account while it runs. A `test` needs it |

## The columns

Sheets are CSV files that spreadsheet programs open. A cell that starts with `=`, `+`, `-` or `@` has an apostrophe in front, as a precaution, so that no text from an ad runs as a formula. An empty cell means not known, not said or none.

**`ads.csv`**, one row for each ad:

| Column | What it holds |
|---|---|
| `advertiser`, `role`, `library`, `view`, `ad`, `library_id` | Which ad. `role` is `own` or `rival` |
| `status`, `started`, `ended` | As in your file |
| `days_running` | Worked out, see `method.md`. Empty when it is not known |
| `running` | `new`, `long`, `between` or `unknown` |
| `format`, `versions`, `headline`, `body`, `button_words`, `offer_kind`, `offer_as_shown`, `angle`, `proof`, `target_as_shown` | As in your file. `button_words` is `cta`, `proof` is `proof_as_shown`, `target_as_shown` is `landing_as_shown` |
| `address` | `landing_url` without tracking parameters |
| `page_state` | What became of the landing page |
| `offer_on_the_page` | `word for word`, `its figures`, `not on it: 30`, or `not word for word` for an offer without figures. Empty when the page was not read |
| `published` | Figures of the library, as shown. The kind stands in front when the words do not begin with it |
| `seen_in`, `how`, `seen_on` | Who saw the view, copied or typed, and the day |
| `carried` | `yes` for a row that came from the last run |
| `note` | As in your file |

**`advertisers.csv`**, one row for each advertiser and library, and one with `library` "all libraries":

| Column | What it holds |
|---|---|
| `advertiser`, `role`, `library`, `looked_at` | `looked_at` is empty on the row for all libraries |
| `ads`, `active`, `inactive`, `status_not_shown`, `without_words` | Counts |
| `formats`, `button_words`, `offers` | Counts by kind: `image: 5; video: 2`. In `offers`, `none` counts the ads without one |
| `angles`, `main_angle` | The share of each angle among the ads with words, and the one with the most ads |
| `new`, `long` | How many ads are new, and how many have run long |
| `oldest_active_ad`, `oldest_active_started`, `oldest_active_days`, `median_days_active` | Of the active ads with a start date |
| `with_versions` | Ads with two versions or more |
| `library_count`, `marker_count` | What the library states, and how often the marker stands in the text |
| `nothing_found`, `left_out` | From your file |

**`angles.csv`**: `angle`, `means`, `ads` (the share for each advertiser: `Tarn: 7 of 18; Fell: 2 of 9`), `rivals` (how many use it), `rivals_with_it`, `you`.

**`offers.csv`**: `advertiser`, `role`, `kind`, `words`, `ads`, `ad_keys`.

**`landings.csv`**, one row for each advertiser and address:

| Column | What it holds |
|---|---|
| `advertiser`, `address`, `ads`, `ad_keys`, `home_page` | Which address, and the ads that lead there |
| `state`, `reason`, `status`, `final_address` | What became of it: `read`, `refused`, `error`, `not a web page`, `closed by robots.txt`, `leads to another host` or `not read` |
| `title`, `first_heading`, `words`, `forms`, `fields` | From a page that was read |
| `match` | What of each ad stands on the page |

**`findings.csv`**: `code`, `kind`, `advertiser`, `finding`, `figures`, `basis`, `rests_on`. `method.md` explains the codes.

**`moves.csv`**: `number`, `move`, `kind`, `why`, `rests_on`, `first_step`, `watch`.

**`changes.csv`**: `advertiser`, `library`, `ad`, `headline`, `change`, `field`, `before`, `after`. `change` is one of these:

| Word | What it means |
|---|---|
| `new` | No ad of the last run matches it. It may be older than that run and only not seen then |
| `still running` | The same as last time, and active |
| `unchanged` | The same as last time, and not marked active |
| `changed` | One line for each `field` that differs: `status`, `offer`, `button words`, `target` or `headline` |
| `not in this look` | It was there last time. This does not prove that it stopped |
| `not compared` | Only one of the runs has ads for this advertiser and library. `after` holds the reason |
