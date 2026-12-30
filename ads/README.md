# Ads

Tools for paid ads: first what your rivals run, later your own campaigns.

- **1 built**: the competitor ad teardown, below.
- **Open**: the Google Ads campaign plan. It is in [ROADMAP.md](../ROADMAP.md#3-public-web-research).
- The reference catalog has 28 ads skills. A `NEEDS.md` for this area, written from marketers' real needs, is still to come.

## Start here

| If you want to | Use |
|---|---|
| See the ads your rivals run, in one sheet | [ads-competitor-ad-teardown](workflows/ads-competitor-ad-teardown/) |
| Know which offers and messages a rival keeps repeating | [ads-competitor-ad-teardown](workflows/ads-competitor-ad-teardown/), its findings with a P |
| Know how long an ad has been running | [ads-competitor-ad-teardown](workflows/ads-competitor-ad-teardown/): it counts the days from the library's own dates. A long run shows that the advertiser kept the ad, and nothing more |
| Know where your own ads differ from most rivals | [ads-competitor-ad-teardown](workflows/ads-competitor-ad-teardown/), its findings with a D. They give counts, not a verdict |
| Check that a landing page holds what its ad promises | [ads-competitor-ad-teardown](workflows/ads-competitor-ad-teardown/), its `landing` step and the findings with an L |
| See what changed in a rival's ads since last month | [ads-competitor-ad-teardown](workflows/ads-competitor-ad-teardown/), with `--previous` |
| Know what a rival spends or earns with its ads | Nothing here. No page read for this tool names it for an ordinary ad |
| See what rivals charge | [research-pricing-page-benchmark](../research/workflows/research-pricing-page-benchmark/), in the research pack |
| Read one landing page of your own closely | [conversion-landing-page-audit](../conversion/workflows/conversion-landing-page-audit/), in the conversion pack |

## Workflows

### [ads-competitor-ad-teardown](workflows/ads-competitor-ad-teardown/)

Sets the ads of one to five rivals side by side, with your own if you want, and says what repeats and where yours differ from most.

- **You give**: the names of one to five rivals, each with its website if you know it. Better with your own name and site, one line on who buys and in which country, and the folder of an earlier run. And one look for each advertiser in each library: a page saved as text or HTML.
- **You get**: `ad-teardown.md` with the one thing to do first, `ads.csv` with every ad and its fields, `advertisers.csv`, `angles.csv`, `offers.csv`, `landings.csv`, `findings.csv`, `moves.csv` and, on a later run, `changes.csv`. `05_teardown.md` holds everything the tool worked out.
- **Who opens which library**: the script opens none. Meta's Ad Library, LinkedIn's ad library and TikTok's library are closed to tools by their robots.txt, so this tool leaves them to a person, who opens the library and saves what it shows. What the terms of the three say on saving a page was not read. A browser that an agent drives counts as a tool here. Google's Ads Transparency Center has no robots.txt and its terms allow viewing and searching for your own research, so this tool lets the agent's browser open it, slowly and for a few pages, or a person does. The report says who looked at each source, when, from which country and with which filters.
- **Copied, then checked**: the agent writes one row for each ad and copies the headline, the body, the button, the offer, the dates and the address as the saved text shows them. The script then looks for each of them in that text, word for word, and refuses the file until every one is found. It lists all problems at once and writes nothing while one remains. A headline typed from memory does not pass, and neither does a date that the text does not hold.
- **Text that somebody typed**: what a picture or a video says can be typed into a file and stored as typed. The check then proves only that a row matches what was typed, and the report says which rows rest on that.
- **The days an ad has run**: counted from the start date the library shows to the day of the look, or to the end date if the ad stopped. 90 days for "long" and 30 days for "new" are this tool's choice. An ad for which the saved page shows no status is never counted as running. When it was shown over 90 days or more, the report names it with its first and last day and says that this does not show whether it still runs. That a long-running ad works is a rule of thumb, and the report says so each time.
- **Angles and offers**: the agent gives each ad one angle from three to seven labels of its own and one kind of offer. The tool counts them and says that the labels are a judgment.
- **23 findings**: 12 on one advertiser's own ads. Eight are patterns, such as an ad that has run for 90 days or more, the same offer words in several ads, one main angle, a burst of new ads in a week or every ad leading to one page. Four are notes, such as a look that found nothing or no new ad for a month. 8 on where your ads differ from most rivals: an angle, a kind of offer, a format, a library, inner pages against the home page. 3 on landing pages. Each gives its counts and says what it rests on: a fact from the rows, arithmetic, the agent's labels or this tool's own choice of a limit.
- **Landing pages**: an optional step reads the pages the ads lead to, on the advertiser's own site only, at most 8 for one advertiser and 20 in a run, within robots.txt, with the tracking words taken off the address. It says whether the page holds the figures of the ad's offer, whether it answers with an error and whether it leads somewhere else.
- **Moves**: up to ten, each of the kind `test`, `fix` or `ask`, tied to the ads or findings behind it. A figure in a move has to come from there. A difference alone is no reason to act, and the tool says so.
- **A later run**: run it again with the first folder. The rows are carried over when the new text still holds them, a row that the new text no longer holds is refused until it is corrected, and `changes.csv` lists each ad as new, still running, changed, unchanged or not in this look. An ad that is not in a look has not been proved to have stopped.
- **Cost**: nothing. No key and no account. The script sends no request to any ad library. The landing step sends one request at a time, two seconds apart unless you set another pause, GET only.
- **What it will not do**: open Meta's library for you, estimate spend, reach, clicks or results, state one that the library does not publish, say which ad works, tell you how many ads or which mix is right, give a score, name the searches a rival buys ads on, or say whether an ad is lawful.
- **How far it was tested**: on invented ads of five companies, saved as text and as HTML, and on invented landing pages served from a local address, against a key made by hand with 462 points. 75 filled-in files that were each changed in one place tested the checks of the last step, 42 command lines tested what `start` and `look` refuse, and a second state of the ads, a month later, tested the later run. A fresh agent then ran it from the instructions alone, and an independent reader held its outside claims against the pages that were read. What they found was changed, and the changed instructions were not tried by a second fresh agent. The tool has not been given a page saved from a real ad library, and it has read no real landing page. Its word lists for offers, buttons and month names are English.

## What free data can and cannot do here

| This tool has | This tool does not have |
|---|---|
| The ads that somebody saw in a public library: one moment, one country, one set of filters, as far as they scrolled | Every ad of an advertiser. A library can leave ads out, and a look can stop early |
| The words, the dates and the format that the library shows, copied and then checked against the saved text | What an ad spends and what it earns. No page read for this tool names that for an ordinary commercial ad. Reach or a number of recipients only where a library publishes it, for certain places |
| The days an ad has run, counted from the library's own dates | Whether the ad works. A long run shows only that the advertiser kept it running |
| A figure that a library does publish, copied as shown, such as a range of times shown | A total, an average or a number worked out from a range |
| The landing pages on the advertiser's own site, where robots.txt allows it | A click on the ad. The tool never clicks one |
| Counts over the rivals you chose | A market. A handful of rivals is no sample |

One paid teardown was looked at, on its public page. There the user names sites and a market. The page names up to 120 Google search ads for each company from the last 30 days and the 24 newest ads of each company from LinkedIn's library. It names four outside services and does not say what each one supplies, or how the libraries are read. Here a person or the agent's browser looks, so a run holds what somebody saw and saved, and no search terms. How many ads that is in practice was not measured. The rows, the checks, the arithmetic, the findings and the moves need no paid data. Neither version has spend or results.

## Where the rules come from

[SOURCES.md](../SOURCES.md#what-is-documented-about-ad-libraries) lists what the official pages say about each ad library, who may read it and what none of them publishes. The tool's own [method.md](workflows/ads-competitor-ad-teardown/references/method.md) lists every check, the arithmetic, every finding and each choice of the tool.
