# Sources

What each input is, how to get it, and what it cannot show. The statements about Google were checked on its own pages between 25 and 28 December 2026. Screens and button names change, so the steps describe what to look for.

| Input | Good for | Cannot show |
|---|---|---|
| The page itself | Text, buttons, forms, files | What a script adds, and what is drawn where |
| A look in a browser | The first screen, what covers it, sizes | What other visitors are shown |
| Offer, audience, goal | Something to hold the page against | |
| What sent the visitor | Whether the page keeps its promise | How many came for that reason |
| Confirmed facts | Figures and names for new wording | |
| Visit and conversion counts | A rate and its range | Why it changed |
| A speed test | A simulated load, and real visits when Google has enough | One visitor's wait |

## The page

`--url`, one to five times. The tool sends one request at a time, GET and HEAD only, waits between them, keeps no cookies and obeys robots.txt. It never sends anything to the action of a form.

It asks once for each picture, script and style sheet (60 at most) and once for each address a button leads to (10 at most). The address of a plain link is not asked for unless `--action "its text"` names it. `--no-assets` and `--no-targets` leave these out. A button that starts something on a plain visit, such as a one-click order, is a reason for `--no-targets`.

**When robots.txt shuts the tool out**, the page is not read. `--ignore-robots` is for the owner of the site, or somebody with their permission.

**When a script builds the page**, the HTML holds little text and R6 fails. R6 is about what the server sends, so it stays failed when you give a copy, and names the words of both. Open the page in a browser, save the page as it stands after loading ("save page as", complete or HTML only), and give it with `--html "https://www.example.com/=saved.html"`. Some browsers save the HTML as the server sent it, so check that the text is in the file.

## A look in a browser

See `look.md`.

## Offer, audience and goal

`--offer`, `--audience`, `--goal`, one line each, in the user's words. They stand beside the page's own words in `02_checks.md`. A gap between the two is often the finding.

## What sent the visitor

`--promise`, ten lines at most, as text or as a file with one in each line:

```
ad: Cut empty truck space by 20%
keyword: truck load planning
email: Your trucks leave half empty => https://www.example.com/demo
```

Use the words a visitor saw, not the name of the campaign. For an ad, the headline is the most important line.

Google Ads shows its own verdict in the "Landing page exp." column of the keyword table: above average, average or below average, compared with other advertisers shown for the same search over the last 90 days. If the user has it, put it into the report as theirs. This tool cannot know it.

## Confirmed facts

`--facts FILE`, one in each line, as the user confirmed them:

```
Oakline Foods is a customer and may be named
Oakline Foods cut empty truck space by 18% in one season
A demo takes 20 minutes
```

`finalize` accepts a figure in a rewrite that stands on the page or here. One that stands only in the offer or in what sent the visitor is accepted with a caution: ask the user whether it still stands. Any other figure is refused. A name cannot be checked, so check names yourself.

## Visit and conversion counts

`--figures FILE`, a CSV:

```
url,label,visits,conversions,split
https://www.example.com/,October,1000,30,
https://www.example.com/,November,1000,48,
```

- `visits`: visits that started on the page. `conversions`: how many of them did what the page asks. Both from the same tool and the same period. Any analytics will do.
- Rows of one page are compared in the order given, each with the next.
- `split`: write `random` in both rows only when visitors were split at random between two versions at the same time.

Whole numbers only. A rate without its counts cannot be used, because 3% of 100 visits and 3% of 100,000 say very different things.

## A speed test

**With a key.** A Google Cloud project with the PageSpeed Insights API enabled gives a free key. The user puts it into the environment variable `PAGESPEED_API_KEY` in their own terminal and runs `measure --speed` there. A call without a key was refused when this was tried on 25 December 2026. If a key lands in the chat, tell the user to delete it and make a new one.

**Without a key.** The user runs the public PageSpeed Insights page three times and reads out the performance score, and LCP, CLS and total blocking time if they like. Put each run into `speed_by_hand`. The median counts, and the output says that the figures were typed in.

Google cannot reach `localhost` or a private address, so a draft on your own computer has no speed test.

Real-user figures come with the same answer when Google has enough visits to the page. Google plans to stop sending them this way, so they may be missing. A lab test cannot replace them.

## An earlier audit

`--previous FOLDER`, a folder in which `finalize` has run. Pages are matched by their address.
