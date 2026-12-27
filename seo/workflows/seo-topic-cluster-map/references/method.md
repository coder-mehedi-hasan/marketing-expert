# Method

Every rule of the script, in the order it works. Unless a line names a page of Google's, the rule is a rule of thumb of this tool. No search engine publishes these numbers. The values stand at the top of `scripts/cluster_map.py`.

## Keywords

The rules for words, spellings, figures, states, demand and intent are those of `seo-keyword-research`, with the same values, so both tools say the same about one list.

- **One keyword, several spellings.** Two phrases are one keyword when they hold the same content words, in any order. Small words such as "the" and "for" are left out, and a plural or an ending such as -ing counts as the same word. "Not", "without", "vs", "near" and question words stay, because they change the meaning.
- **The name** is the spelling with the most impressions, then the highest Keyword Planner figure, then the highest figure of another sheet, then the most kinds of source, then the shortest.
- **Figures over spellings.** Clicks and impressions are added, and the position is weighted by impressions. Of monthly figures the highest is taken. They are never added.
- **State**: `top` up to position 3.0, `page one` up to 10.0, `close` up to 20.0, `far` beyond, `not seen` without a row, `unknown` without an export.
- **Demand** compares the keywords of this list, one measure at a time: the top 20% are `high`, the next 30% `medium`. A measure with fewer than 20 keywords gives no level.
- **Kinds of source.** A list counts as one kind, named by its label. Search Console, Bing, suggestions, Trends and Keyword Planner are one kind each. A topic name or a seed is no evidence.
- **Intent** is guessed from words such as "buy", "best" or "how". Many stay `unclear`.
- **Lines that are no search.** Lines of more than 12 words are dropped. Email addresses and long numbers are masked. Both are counted.

For another language, `--intent-words FILE` takes a JSON object with a list for each class, for example `{"transactional": ["kaufen"], "commercial": ["beste", "vergleich"]}`. Give the small words of that language with `--stopwords`.

## Clusters and topics

- A **subject word** is a content word that is not part of an intent phrase in the keyword. "Best standing desk" has three content words and two subject words, "standing" and "desk". The phrases are those of the intent guess, and so is the question word at the start. `--intent-words` changes them.
- A keyword is a **longer form** of another when it holds all its content words and more.
- A **head** is a topic name, or a keyword of two or more content words with at least 3 longer forms in the list (`--cluster-min`). Brand keywords are never heads and never members.
- Every other keyword joins a head it is a longer form of: the one with the most subject words, then the most content words. When two are equal in both, the higher demand wins, then the impressions, then the alphabet, and `also_fits` names the others. So "best standing desk converter" joins "standing desk converter", and "best standing desk for tall people" joins "best standing desk".
- A **cluster** is a head with the keywords that joined it. A head's parent is found the same way among the other heads.
- A **hollow head** is none: no topic name, no narrower cluster below it, and no keyword besides itself. It joins the next broader head, or stands outside every topic. This happens to "best standing desk" when every longer form belongs to a mat or a converter.
- A **topic** is a head without a parent, with every cluster below it. A named topic that holds all the words of another one stands inside that one, and "Read this first" says so.
- A keyword that is no head and a longer form of none stands in `t00`, outside every topic. Those with the same set of subject words form one cluster, headed by the one with the fewest content words: "ergonomic chair" with "best ergonomic chair". The others are clusters of one.

**Why subject words.** Every real list holds "best X" for many X. If "best" counted as a word of the subject, "best standing desk" would take the "best" searches of the converter, the mat and the riser away from their clusters, and their Search Console figures with them.

**A word that many small topics share.** A subject of one word, such as "footrest", heads no cluster unless it is named, so its searches scatter. "Read this first" names a subject word that stands in the heads of at least 3 clusters which are the root of a found topic or stand in `t00`. At most 5 words are named, the most clusters first. Clusters of a named topic are not counted.

Fewer than 30 keywords make a list, not a structure, and the script says so.

## Evidence

- Clicks and impressions are added over the keywords, because they are different searches.
- The best position leaves out keywords with fewer than 10 impressions.
- The highest monthly figure comes from one sheet: Keyword Planner's when any keyword has it, else the sheet that covers most of the cluster.
- **Mixed intent**: the second clear intent has at least 2 keywords and at least 30% of the clear ones. A hint to split.
- **Two pages for one cluster**: a second page holds 25% or more of the impressions counted by page, and at least 10. The trade calls it cannibalisation. Google's pages read for this tool say nothing about it.

## The page and the coverage

The **anchor** speaks for a cluster: its head when Search Console has a row for it, else the keyword with the most impressions.

The **page** proposed is the first of these: the page the keyword research decided on; the page Google shows for the anchor; the page Google shows most for the cluster; a page whose title or H1 holds every content word of the head; a page whose address or a heading does. A page proposed for more than one cluster is named under every topic it touches, across topics too, because the plan allows one cluster for each page. Several pages found by words: those marked noindex go last, then the shorter address wins. A page on a narrower subject also holds the words of the broad one, so check a hub page that was found this way.

| Coverage | Meaning |
|---|---|
| `covered` | The anchor stands at 10.0 or better, rounded to one decimal |
| `partly` | The cluster has a row, and the anchor stands beyond 10.0 |
| `page not shown` | No row, and a page was found |
| `gap` | No row and no page |
| `page by words`, `no page by words` | The same two without a Search Console export |
| `unknown` | Neither an export nor a page is known |

After `finalize`, coverage is worked out again from the keywords a cluster ends with and the page you chose. A cluster decided as `new` counts as having no page.

Search Console can show a page of the site that was not among the pages read. "Read this first" names up to 5 of them, the most impressions first. No page read links to such a page, or it lies outside the part that was read, or it no longer opens. Its links are unknown. Pages on another host are not named.

**Suggested**, the first rule that fits: `keep` at 3.0 or better; `improve` when the site appears or a page was found; `new` when there is no page and demand is high or medium, or two kinds of source hold a keyword of it, or it holds at least 3 keywords; else `thin`.

**Narrow**: a cluster with a parent and fewer than 5 keywords, whose page is the parent's page, or which has no page while the parent is covered. It may be a section of the parent's page.

## Pairs worth a look

Three reasons, and each pair carries all that hold:

1. `same page shown`: Google shows one page most for both.
2. `narrow`: a narrow cluster and its parent.
3. `results`: both have a results list.

A page that is the main page of more than 3 clusters is a **broad page**, often the home page or a category page. Its clusters are not paired, because every one would be paired with every other and the pairs would say nothing. The facts list it once under "One page shown for many clusters".

**No reason rests on words.** Two clusters below one parent always differ in a word or two. "Oak desk" and "pine desk" are two things, "standing desk converter" and "standing desk riser" may be one, and the words look alike in both cases. You can tell them apart, or write down both results pages.

## Results lists

- The first 10 addresses of a search count. Tracking tags and the part after `#` are cut, and an address counts once.
- A list belongs to the keyword with the same content words. A cluster takes the list of its head, else that of its strongest keyword.
- Two lists: 3 or more shared addresses say `one page` (`--shared`), 1 or 2 `related`, none `apart`. A list of fewer than 5 addresses gives `too few`. The number 3 is a convention of the trade.
- Every two clusters with a list are compared, across topics too. `apart` and `too few` are shown in full only beside another reason. The rest are counted in one line.
- A note marks lists from different sources, or more than 14 days apart. "7 addresses (1 given twice)" says that a list held a doubled address, which counts once.

`to-look-up.csv` takes the pairs of the first two reasons with a cluster in the plan, `same page shown` first, then by impressions, demand and label, up to 20 searches (`--look-up`). A pair is taken whole or not at all, and a search that has a list already is not named again.

## Links

What Google's pages say, read on 27 December 2026:

- Links help Google find pages and are a signal of relevancy.
- Every page the owner cares about should have a link from at least one other page of the site.
- Google can use the number of links to a page inside a site to infer its relative importance.
- Anchor text should be descriptive, reasonably concise and not stuffed with keywords. "Click here" and "read more" are bad examples.
- There is no ideal number of links.

What they do not say: that the pages of one subject should be grouped around a central page, or that linking them to each other improves ranking. That is a way of planning.

The script checks both directions between the hub page and each other page of a topic:

| State | Meaning |
|---|---|
| `in the text` | A link in the main content that may be followed |
| `outside the text` | Only in the menu, header, sidebar or footer |
| `nofollow only` | Every link carries nofollow, or the whole page does |
| `missing` | The page was read and has no such link |
| `unknown` | The page the link would stand on was not read |
| `no hub page` | The topic has no hub page yet |
| `new page` | In the final files: one of the two pages does not exist yet |

Google's pages do not say that a link in the text counts more than a link in a menu. The tool shows both because a reader of the hub finds the other pages through the links in its text.

Two notes: `generic anchor`, when every anchor is one of a short list such as "read more", and `through a redirect`, when the linked address sends the reader on. They are judged on the links that give the state. For `in the text` those are the links in the main content that may be followed, so a link in the menu does not hide a "click here" in the text. The anchors of these links are named first.

`links-to-add.csv` holds every link that is not in the text, and every link in the text that carries a note, with what to change about it. A redirect is only known for addresses the crawl requested. The crawl does not follow links marked nofollow.

**Hub by its links**: the page of the topic that links to the most others, named when it links to at least 3 and to more than the hub page does.

## Order

Clusters of a named topic come first, then the rest. Inside each part: pages to improve between 10 and 20; between 3 and 10; new pages in a topic whose root is covered; other new pages; pages beyond 20; pages found by words; keep; thin. Then demand, impressions, the highest monthly figure, kinds of source, label. This is a sort, not a score.

The plan takes the root of every named topic and the first 40 clusters (`--plan-size`).

In the final files your priority goes first, then this order. `keep` stands after the work.

## The checks of finalize

It refuses contradictions: a missing decision, a hub that is no page of its topic, two clusters with one page, a page the site does not have, a priority 1 page without a word on its results page, an exclude entry that drops more than half of the list. It warns, and does not refuse, when: more than a third of at least 6 pages have priority 1; a results page was not looked at; results lists and plan disagree; Google shows another page than the one chosen; Google shows two pages for a cluster, unless each of them is the page of a cluster in the plan; a page says noindex; a topic of 3 or more pages has no hub; a new page has unknown demand where nothing is covered; keywords with high demand have no decision.

## Since the last map

The main keyword of each page is looked up by its content words. A move of 2.0 positions or more counts as better or worse. Two exports may cover different periods. "Coverage now" is that of the cluster as this run groups it, before any plan.

A cluster that was `new` without an address gets the page Google shows now for its main keyword, if the earlier run did not know that page. The column for the new page then says `found:` and the address, and its links are checked with it.

| Change of a link | Meaning |
|---|---|
| `added` | It stands in the text now |
| `not yet in the text` | It does not, whatever else there is, such as a link in the menu |
| `fixed` | It stood in the text with a note, and the note is gone |
| `still to fix` | It stood in the text with a note, and still carries one |
| `unknown` | The page it stands on was not read, or has no known address |

After 90 days a comparison makes sense: a page needs time, and the export a full stretch of days.
