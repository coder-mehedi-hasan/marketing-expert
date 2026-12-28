# Sources

What each input is, how to get it, and what it cannot show. Screens and button names change, so the steps describe what to look for.

| Input | Good for | Cannot show |
|---|---|---|
| The site | What the server sends to anybody | What a script adds, and what the server sends to a real AI crawler |
| Pages that matter most | Judging the right pages | |
| The owner's wishes | Telling a choice from a fault | |
| Facts | Whether the site states them | Whether they are true |
| A server log | What the crawlers asked for and got | Whether a visitor with a crawler's name is that crawler |
| The answer about Google's control | Whether the site may appear in Google's AI features at all | |
| A look in a browser | What a script adds | What a crawler does with it |
| An earlier audit | What changed | Why, and what it did to citations |

## The site

`--site`, the start page. The tool sends GET requests only, one at a time, and waits between them. It keeps no cookies and obeys robots.txt under its own name. It asks for robots.txt, the sitemaps, pages, `/llms.txt` and one address that cannot exist, to see whether the site answers 200 to anything. Nothing goes to another host. When the start page leads to another host, that host is the site.

**It never asks under another crawler's name.** A request that calls itself GPTBot is not GPTBot. It would show how the server treats a name, and it is a false name on somebody's site. `--user-agent` refuses such names. The honest way to see what the real crawlers got is the log.

**When robots.txt shuts the tool out**, the access checks still run, because robots.txt itself was read. `--ignore-robots` reads the pages. It is for the owner of the site or somebody with permission. The outputs say that it was used.

## The pages that matter most

`--page`, up to 25 times, as an address or a path. One the crawl did not reach is read on its own. Without any, the tool picks: the start page, then the pages most others link to.

## What the owner wants

`--intent search=allow,user=allow,training=block`. Ask in plain words:

- Should AI search tools be able to show your pages? (`search`)
- Should an AI assistant be able to open a page when a user asks it to? (`user`)
- Do you want AI companies to train on your pages? (`training`)

Nothing said counts as allow, allow and unstated. Unstated is reported and called neither right nor wrong.

## Facts

`--facts FILE`, one in each line, up to 20, as the owner confirms them:

```
# what an answer about us should get right
name: Tidemark Tea
price: $18 a kilo
founded: 2014
We deliver to cafes in two days
```

A line without a colon gets the label `fact`. Choose what a stranger would ask first: what it is, who it is for, the price, the place, since when. Keep a value short, because the tool looks for its words. A long sentence is seldom on a page word for word.

`finalize` accepts a figure in a rewrite when it stands on the page or here. One that stands on another page of the run is accepted with a caution. Any other is refused.

## A server log

`--log FILE`, plain or `.gz`, repeatable. The format is the Combined Log Format, which is Apache's `combined` and nginx's default when no format is named:

```
203.0.113.9 - - [10/Dec/2026:13:55:36 +0000] "GET /prices HTTP/1.1" 200 2326 "-" "Mozilla/5.0 (compatible; GPTBot/1.0)"
```

How to get one:

- **Rented web space**: look for "logs", "raw access" or "statistics" in the control panel, and download the raw file.
- **An own server**: the person who runs it can copy the access log of the site. Older days are often in packed files beside it.
- **A platform that builds and hosts the site**: many give no log. Then leave it out.
- **A content network in front of the server** answers a part of the requests itself, so the server's log does not hold them. Its own log has another format, and this tool does not read it.

Two weeks or more are useful. Under seven days the summary adds a caution.

**What is kept.** Counts for each crawler, and days. No address of a visitor is kept or written, no line of the log, and nothing about people who visited. The log stays on the user's machine.

**What it cannot show.** A name in a log line can be faked. Bing's page and Common Crawl's page say so. Some operators publish lists of their addresses, named in `crawlers.md`. This tool does not check against them. A crawler that does not turn up may have found nothing new, may come next week, or may be stopped before the server. The log does not say which.

## Google's Search generative AI control

No way to read it from outside Search Console was found, so ask the owner. It stands in Search Console, Settings, Search generative AI. The site is included unless somebody changed it, or a parent property hands down another setting. Write `included`, `excluded` or `unknown` into `owner.google_ai_control`. The setting is made for a property, not for a page, and a change generally takes a few days.

## A look in a browser

See `look.md`.

## Words in another language

`--terms FILE`, one in each line: `question: warum`, `lean: dies`, `source: laut`, `steer: ignoriere`, `utility: impressum`, `stop: und`. The built-in lists are English. On a site in another language, without this file, questions, leaning words and sources are mostly not found, and that says nothing about the pages.

## An earlier audit

`--previous FOLDER`, a folder in which `finalize` has run. Pages are matched by address, crawlers by name, facts by label and value.
