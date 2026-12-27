# Method

Every rule and threshold of the script. Unless a line names Google or Bing as its source, it is a rule of thumb of this tool. No search engine uses or publishes these numbers.

## Collecting

- **Probes.** For each seed, quick asks 14 times: the seed, the seed with a space after it, six words before it (best, how, what, why, which, can) and six after it (for, with, without, vs, or, price). Full adds the letters a to z and five more words (near, review, alternative, cheap, when), about 45 in all.
- **Politeness.** One request at a time, a second apart, 300 at most in a run (`--max-requests`). After 3 refusals in a row the script stops asking.
- **A suggestion that repeats what was typed** is dropped.
- **Search Console.** A search with a row for the whole property takes its figures from there. A search known from page rows only takes the sum of clicks and impressions over its pages, and the position of the page with the most impressions. By page, Google counts two pages of one site twice, so such a sum can be too high. `gsc_counted_by` in the sheets says which it was. When two whole-site files hold the same search, the first file counts.
- **Rows without a keyword or a readable figure** are counted as unusable. They are never read as zero.

## One keyword, several spellings

Text is lower-cased and cleaned. Then the script takes off plural and possessive endings, -ing, -ed and a final -e, and leaves out the small words a, an, the, of, for, to, in, on, and, is, are, i, my and your. Two phrases with the same set of words left are one keyword: "best standing desks" and "standing desk best".

Words that change the meaning stay: not, no, without, vs, or, near, with, and all question words.

**When it goes wrong.** Word order is ignored, so "desk for office" and "office desk" meet, and so do "flights Oslo to Rome" and "flights Rome to Oslo". Endings are cut without grammar, so two different words can meet, and irregular plurals such as "shelf" and "shelves" do not. The column `spellings` shows what was joined. If a wrong pair matters, say so in the report and treat the two by hand.

**The name** of a keyword is the spelling with the most Search Console impressions, else the highest figure in a volume file, else the most sources, else the shortest.

**Figures over the spellings:**

| Figure | Rule | Why |
|---|---|---|
| Search Console and Bing clicks and impressions | Added | They are different searches |
| Position | Average weighted by impressions | A search shown often counts more |
| Keyword Planner and other volume files | Highest low, highest high, never added | Google counts a keyword with its close variants, so two spellings can carry one figure |

**Trends.** A related search that Google marks as "<1" stays below one: "under 1" in the facts and the sheets, never zero.

## Brand

A keyword that holds a word or phrase given with `--brand` is a brand keyword. It stands in its own section and is not planned. People who search for the name know the company already.

## Intent

A guess from words, in the trade's usual classes. No search engine publishes such a label. The first class that fits counts:

| Class | Words |
|---|---|
| brand | A brand keyword |
| local | near me, nearby, open now, in my area |
| transactional | buy, order, coupon, discount, deal, deals, for sale, shop, store, shipping, delivery, rent, hire, quote |
| commercial | best, top, vs, versus, review, reviews, comparison, compare, alternative, alternatives, cheap, cheapest, price, prices, pricing, cost, worth |
| informational | Starts with how, what, why, when, where, who, which, can, does, do, is, are or should, or holds how to, guide, tutorial, tips, ideas, examples, meaning, definition or diy |
| unclear | The rest |

For another language, `--intent-words` takes a JSON file. The classes are local, transactional, commercial, question_words and informational. A class left out keeps its English words.

```json
{"transactional": ["kaufen", "bestellen"], "question_words": ["wie", "was", "warum"]}
```

## Where the site stands

The average position is rounded to one decimal, and the state follows from the rounded figure.

| State | Position |
|---|---|
| top | up to 3.0 |
| page one | up to 10.0 |
| close | up to 20.0 |
| far | beyond |
| not seen | No row in the export, or a row without any impression |
| unknown | No Search Console file, or no position in it |

- **The current page** is the one with the most clicks for the search, then the most impressions.
- **A competing page** is the second one, when it holds at least 25% of the impressions counted by page and at least 10 of them.
- **A candidate page** is looked for only when the export names no page. Its title or H1 holds every word of the keyword (`title`), or its address or one heading does (`heading`). Of several, the shortest address counts. The site's own name is taken out of titles first. Pages marked noindex come last.

## Demand

High, medium, low or unknown. It compares the keywords of this list with each other, for one measure at a time: the Keyword Planner low figure, the low figure of each other sheet, Search Console impressions, Bing impressions.

For a measure with at least 20 keywords above zero, they are ranked from the highest figure down. Equal figures share the best rank among them. The top 20% are high, the next 30% medium, the rest low. A keyword takes the highest level any one measure gives it. The measures are never added.

`02_facts.md` prints the lowest figure that counted as high and as medium. Look at those numbers: "high" can mean 40 searches a month.

## Peak months

From 12 or more monthly figures of Keyword Planner: the months with at least 1.5 times the average month. When more than three qualify, the three highest are kept. They are listed in calendar order. When a file covers more than one year, the figures of the same month are averaged first.

## Families

- A keyword is a longer form of another when it holds all its words and at least one more.
- A **head** is a seed, or a keyword of two or more words with at least 3 longer forms.
- Every other keyword joins the head with the most words that it is a longer form of. Ties go to higher demand, then more impressions, then the alphabet.
- When two heads have the same number of words, the tie rule still picks one family, and `also_fits` names the others. "Electric standing desk converter" is a longer form of "electric standing desk" and of "standing desk converter". The facts name such keywords, and you decide.
- A head never joins another family. Its **broader family** is the one it would have joined.
- What is a longer form of no head stays alone.
- A head's **narrower families** are the ones that name it as their broader family. Because a keyword joins the most specific head, a broad head can keep one member while its subject is large. Read the two together.
- Families **may belong together** when they share their main page, or when the same page is suggested for both. The facts say which. One page can have only one target.
- A family is **about a seed** when its head holds every content word of a seed, or was found by asking about one (a suggestion or a Trends file).

This grouping can be explained and is often wrong about meaning. "Standing desk mat" lands with "standing desk", though it is another product. You regroup.

## Evidence of a family

- Impressions and clicks are added over the members, because they are different searches.
- The best position counts only members with at least 10 impressions.
- For Keyword Planner, the figure of the head and the highest in the family stand side by side. They are never added.

**Footing** stands in for a difficulty score, which would rest on link data nobody gives away.

| Footing | Meaning |
|---|---|
| strong | 3 or more searches of the family stand on page one or better |
| some | At least one appears in Search Console |
| none | None does |
| unknown | No Search Console file |

Two values are shown. **Own footing** says that the site already ranks for this very family. **Parent footing** (`parent_footing`) is the footing of the next broader family, and says that the site ranks for the subject around it. A new page inside a subject the site is already shown for has something to build on. It is empty when there is no broader family.

Both describe this site's past. They say nothing about the rivals. For those, look at the results page.

**Pages.** The main page is the one with the most clicks over all members, then the most impressions. The family is split when another page holds 25% or more of the impressions counted by page.

## Suggestion and order

The **anchor** is the head when the site appears for it, else the member with the most impressions. The first rule that fits gives the suggestion:

1. `keep`: the anchor is at the top.
2. `improve`: the anchor is on page one, close or far.
3. `improve`: the site does not appear, and a page was found by the words of the head.
4. `new`: no page, and demand is high or medium, or at least 2 kinds of source hold a member.
5. `thin`: the rest.

The page of `keep` and `improve` is the one Google shows for the anchor. Without it, it is the family's main page, then the candidate page. If there is none, it stays empty and the reason says so. When the anchor's page is not the main page, the family probably holds two targets.

The order is a sort, not a score. Families about a seed come first, because they are what the user asked for. All others follow. Inside each of the two parts:

1. improve, close behind page one
2. improve, on page one
3. new, where the broader family has strong footing
4. other new
5. improve, from far down
6. improve, a page found by its words
7. keep
8. thin

Inside each: demand, impressions, Keyword Planner low figure, kinds of source, name.

The plan holds 40 families (`--plan-size`). The family headed by a seed itself is always in it, whatever the size. The other places go by the order. When more than half of all families stay outside, the facts say so.

**Supports in the template** are the first 8 members with the intent of the head. Three kinds are left out: a list phrase with a masked part (`[email]` or `[number]`), which is a message and no search; a member that Google shows with another page than the one the template names; and a member that fits another family equally well.

**Suggested** says what the data shows. `new` means that no page of the site answers the search. It does not know what the business sells.

## The figures of a target

The families of step 2 are a first grouping. After `finalize`, the figures of a target come only from the keywords it ends with:

- `new`, `improve`, `keep`: the primary, the supports, and what was merged into it.
- `later`, `skip`, `merge`: what is left of the family after other targets and `exclude` entries took theirs. A merged target keeps its own primary and supports too.

This holds for the number of keywords, kinds of source, demand, impressions, clicks, best position, places on page one, the highest Keyword Planner figure, the footing and the peak months. `head_ads_low` and `head_ads_high` are the figure of the primary. The parent footing stays that of the broader family. When searches of the family went elsewhere, one line says how many and where.

The order of targets inside one priority still follows the order of the families.

## The check of the plan

`finalize` stops on anything that would leave a reader with two answers: a family without a decision, a keyword in two places, two targets for one page, a "new" page that exists, a page nobody knows, a priority 1 target without a word on its results page. It also stops when one `exclude` entry drops more than half of all keywords, because that is usually a mistake.

- A merged target's primary and supports become supports of the target it joins.
- Keywords of an extra target leave the supports of their old targets.
- An `exclude` entry works on content words. "jobs" also drops "job", and the order of several words does not matter.
- `merge_into` must name a target that is `new`, `improve` or `keep`.
- Members that no target names are "not placed". That is normal. `status_note` in the sheet says why.

It warns, and goes on, when more than a third of six or more targets have priority 1; when a new page has neither footing, nor strong footing around it, nor known demand; when a keyword with high demand has no place (one that a `later` or `skip` target holds is decided, and is not named); when a priority 1 results page was not looked at; and when Google shows another page than the one to improve.

## Since the last research

With `--previous`, the main keyword of each earlier `new`, `improve` and `keep` target is looked up again. A move of 2.0 positions or more is better or worse, anything less is level. "Appeared" and "gone" mean that it entered or left the export. When one of the two runs had no Search Console file, the change is "not known". A target that got worse, is gone, or is now shown with another page than its target page also stands under "Read this first". Position is an average, and the two exports may cover different periods, so use the same length of period both times. 90 days between a change and the check is a rule of thumb.

## What rests on a published source

- Keyword Planner's limits (80 characters, 10 words), its one-column upload file, and what its figure counts: Google Ads help.
- The 1,000 rows of an export, and how impressions and positions are counted: Search Console help.
- That suggestions reflect searches and do not simply show the most common ones: Google Search help.
- That Trends values are shares: Google Trends help.
- That Bing counts an impression for each page: Bing Webmaster Tools help.

That impressions on page one come close to the searches made is reasoning from how they are counted, not a statement by Google.
