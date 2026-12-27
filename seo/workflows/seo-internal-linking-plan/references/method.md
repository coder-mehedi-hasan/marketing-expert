# Method

Every rule of `scripts/linking_plan.py`, and what it rests on. Statements about Google were checked on its own pages between 25 and 27 December 2026. Everything else is a rule of thumb or a choice made for this tool, and is called that.

## What rests on Google's pages

| Statement | Where |
|---|---|
| Google uses links to find new pages and as a signal for relevancy | Link best practices |
| Every page the owner cares about should have a link from at least one other page of the site | Link best practices |
| Good link text is descriptive, reasonably concise and relevant to both pages. "Click here" and "read more" are bad examples. Keyword stuffing is against the spam policies | Link best practices |
| For an image used as a link, the alt text serves as the link text. An image link with an empty alt and no text is a bad example | Link best practices |
| There is no ideal number of links on a page. Do not chain links right after one another | Link best practices |
| Google can use the number of links to a page inside a site, and the number of links it has to follow to reach it, to infer how important the page is relative to the others | Site structure page, written for shops |
| Links marked `nofollow`, `sponsored` or `ugc` will generally not be followed | Qualify outbound links |
| How PageRank works has evolved a lot since the original paper | Guide to ranking systems |

## What does not

None of the pages read for this tool gives a position range in which a link helps most, a number of clicks that is too many, a number of links a page should have, or a statement that a link in the text counts more than one in a menu. So these are conventions of the trade: position 4 to 20, more than three clicks, fewer links than the median, and counting text links apart.

## Reading the site

The crawl starts at the start page and follows links, one request at a time, with a delay. It obeys robots.txt. Addresses from the sitemap are read too.

Then every address from `--priority`, `--pages` and `--gsc-pages` that the crawl did not meet is read once, in that order, at most 200 in one run. A page Google shows and no page links to is the most useful find of this tool, and a crawl alone cannot make it. The links on such pages count like all others. New addresses they link to are not read, and their number is given.

- An address that only differs from the site's in `http`, `https` or `www.` is read on the site's own host.
- An address the crawl met and did not read, for example because of the limit, stays unread. Raise the limit instead.
- `measure --force` keeps what was read, and goes on with the addresses left over from the last run.

## The state of an address

| State | When |
|---|---|
| `page` | It answered 200, is HTML and can be indexed |
| `redirect` | It answered with a redirect, or its HTML sends the reader on after 0 seconds |
| `error` | It answered with any other status, or did not answer in full |
| `not-html` | It is a file, such as a PDF |
| `blocked` | robots.txt closes it to Googlebot, or to this tool. `why` says which |
| `noindex` | A meta tag or the header asks Google to leave it out |
| `canonical-elsewhere` | It names another address as the main one |
| `not-read` | It was met and not requested. `why` gives the cause |

When several apply to a page that answered 200, the first in this order counts: redirect by its HTML, blocked, noindex, canonical.

Only pages in state `page` give and receive links in the plan. A page whose address looks like page 2 of a list (`?page=2`, `?paged=2`, `?pg=2`, `?p=2`, `/page/2/`) is never a page that needs links and never a source, because its content moves on. `?p=` and `?pg=` count with one or two digits only: WordPress uses `?p=1234` for the address of a post. A rule of thumb.

## Counting links

1. **Where a link ends.** Redirects are followed, up to ten. If the end names another page as its main address and that page was read, the link counts for that page. The Links report of Search Console groups by main address too.
2. **A link of a page to itself** is left out.
3. **Followed or not.** A link with `nofollow`, `sponsored` or `ugc`, or on a page whose robots rules say nofollow, is recorded and not counted.
4. **Text or template.** A link outside the main content is a template link. So is a link inside it when the same words lead to the same page from the main content of many pages: at least 10 pages, and at least 30% of the pages, on a site of at least 20 pages. That catches "View all teas" at the end of every product. Links outside the main content do not count here, so a menu that says "Pricing" does not turn a sentence with the word "pricing" into a template link.

The main content is the longest `article` of a page, else its `main`. Where a page has neither, the whole body is taken without `nav`, `header` and `footer`. When that is so on more than half of the pages, the outputs say it, because more menu links slip through.

All counts are pages, not links: a page that links three times counts once. `text_links_in` are pages with at least one link in the text. `template_links_in` are pages that link from the template only.

**Median** is the middle value of `text_links_in` over all pages in state `page`, without the start page and numbered list pages. With an even number it is the mean of the two in the middle.

**Sitewide** is a page that at least half of the pages link to, on a site of at least 10 pages.

**Depth** is the number of clicks from the start page over followed links. A page the crawl reached only through a sitemap or a list has none.

## Why a page needs links

| Reason | When | Rests on |
|---|---|---|
| `no-links` | No followed link from any page that was read | Google: Link best practices |
| `few-links` | It ranks 4 to 20, and fewer pages link to it from their text than the median, or none | Rule of thumb |
| `deep` | More than three clicks from the start page. Or it has links, and still cannot be reached from the start page | Rule of thumb. Google says it can use the number of clicks, and gives no number |
| `generic-words` | Every link to it has generic words or none | Google: Link best practices |
| `priority` | You named it | The owner's choice |

When pages link to it with nofollow only, the text of `no-links` says how many. The numbers section splits `deep` into its two cases, because the first needs a shorter way and the second has none.

The start page and numbered list pages never get a reason. A sitewide page never gets `few-links`.

**Ranks 4 to 20** is decided by the searches of the page: one of them stands at 4.0 to 20.0 with at least 10 impressions. The one with the most impressions is named. Only when the page has no search in the exports does its own average decide, by the same limits. A page with searches of which none is in the range does not rank 4 to 20, whatever its average says, because an average mixes strong and weak searches. Positions are compared as they are shown, with one decimal.

**Generic words** are: click here, here, read more, more, learn more, this, link, website, article, page. Google names the first and the third. The rest are a rule of thumb.

## Which pages are planned

Priority pages first, in your order. Then pages with impressions, most first. Then the rest by reason, in the order of the table, and by address. When there is no Pages export, the impressions of a page are the sum over its known searches. The first 25 are planned.

## The words a link could carry

In this order, without repeats:

1. up to three searches of the page, most impressions first, without searches that hold a brand word;
2. its name: the first H1, else the title without the name of the site. A piece at the start or end of a title is the site's name when it stands on at least half of the pages with a title, and on at least four;
3. the words of the last part of its address, when there are at least two.

Texts are compared by their content words. A word loses a possessive, a plural ending, `-ing`, `-ed` and a final `-e`, so "desk" and "desks" meet. That is crude, and it knows no grammar. These English words are left out, because they say nothing about the subject:

```
a an the this that these those
and or but nor so if then than because while when where why how what which who whom whose
i me my we us our you your he him his she her it its they them their
is am are was were be been being do does did have has had will would shall should can could may might must
to of in on at by for with from into onto about as through
not no there here very too also just only
```

Words such as "up", "out", "over", "all", "more" and "few" stay, because they often carry meaning in a name, as in "sign up". A site in another language needs its own small words: give them with `--stopwords`. Without them, a match may hang on a word such as "der" or "pour".

A phrase with fewer than two content words fits too many sentences and is not looked for. "About Northdesk" has one, "Working with wide screens" has three.

## Finding a sentence

A page can be a source when it has no followed link to the destination in its text. A page whose only link to it is not followed is left out, because that link is a row in `links-to-fix.csv`.

The main text is split at line ends and after `.`, `!`, `?` and the ellipsis. It is not split before a word in lower case, nor after a single letter or one of these short forms: e.g., i.e., etc., vs., approx., ca., cf., no., nr., dr., mr., mrs., ms., prof., st., inc., ltd., co., fig. That list is a rule of thumb for English. Headings, lines with fewer than 6 words and pieces of more than 600 characters are dropped.

| Level | When | Proposed words |
|---|---|---|
| The phrase stands in it | The content words in the same order, with no other content word and no punctuation between them | From the first to the last of them |
| All words of the phrase stand in it | In any order | The shortest stretch with all of them, if it has at most 8 words |
| Most words of the name stand in it | Only for a name or address of 4 or more content words, and at least 3 of them | The same |
| A related page, no sentence found | Its name shares 2 content words with a search or the name. Used only to fill the list | None |

"Plants on the desk" fits the name "Plants for a desk" at the first level, because "for", "a", "on" and "the" do not count.

**Proposed words** are whole pieces of text between spaces, without the quotes, brackets and punctuation around them: "A/B testing tools", not "B testing tools". When punctuation stands between the first and the last matched word, no words are proposed at any level, because a link across a comma or a bracket reads as two things. "We sell desks, mats and lamps" holds both words of "desk mat" and does not talk about desk mats. Punctuation here means a comma, semicolon, colon, bracket, double quote, opening single quote, exclamation or question mark, ellipsis, long dash, or a hyphen with a space on both sides. A slash, an apostrophe and a hyphen inside a word do not count.

Punctuation the phrase has itself, between the same two words, does not part them. The title "Standing desk height: how high is right" is found as a whole in a sentence that quotes it.

One sentence stands in the table for each source: the first at the best level, and among equal levels the one for the earlier phrase. The marks say how many more there are. Up to three of those are listed below the table as "Other sentences", best level first, then in the order of the page. The marks are worked out for the sentence in the table only.

**Marks:**

- `words_linked_to`: a link in the main content of the source has these words, or holds them, or is held by them. Links with generic words do not count.
- `longer_name`: a search or the name of a third page stands in the sentence in one piece, and holds all the matched words and more. `kind` says whether it is a `name` or a `search`. A search with the same words as the name counts as the name. Words of an address are not looked for here.

**Order:** level, then unmarked before marked, then the place of the phrase in the list, then the strength of the source: clicks, links from other sites, pages that link to it, depth. What is unknown goes last. The first 8 are kept.

## Links to fix

| Problem | When | Rests on |
|---|---|---|
| `to an error page` | The link ends at an error, or in a circle of redirects | Rule of thumb |
| `nofollow` | It leads to a page and is not followed | Google: such links will generally not be followed |
| `no words` | It has no text and no alt text, or only signs such as an arrow | Google: Link best practices |
| `generic words` | Its words are in the list above | Google: Link best practices |
| `through a redirect` | It reaches a page by way of a redirect | Rule of thumb |

One row for each problem, address, words and place. A link can stand in two rows.

## What the plan is checked for

`finalize` refuses a plan, names every problem and writes nothing when:

- it is not in the form `measure` wrote, or a target, its page or the source of a candidate was changed;
- a target has no decision, a `skip` has no note or has links, or a `plan` has none;
- a source or destination cannot be indexed, a source is a numbered list page, or a page would link to itself;
- the source already links to the destination from its text, or the plan holds the same link twice;
- there are no words to link, they are generic, or they do not stand in the sentence;
- two links on one page share words of the same sentence;
- the sentence does not stand on the source page, and is not marked as new;
- a new sentence has no place.

Upper and lower case, spaces and the form of quotes, apostrophes and dashes make no difference.

It accepts a plan with cautions when:

- the words are longer than 8. Google says "reasonably concise" and gives no number;
- the words are probably a link already on that page;
- the sentence holds a longer name or search of another page;
- the words are exactly a name, a search or the address words of a page that is not the destination, in any order, and the destination has no such phrase;
- the same words point to two pages in this plan;
- two new links stand in one sentence, on different words;
- more than 3 new links stand on one page you edit. How many links one destination gets is not checked.

A `note` on a link changes none of this. It is kept beside the caution.

## Also seen

Two lists that are no link problem, with at most 10 rows each, most impressions first:

- addresses from your exports and lists whose state is not `page`. Their impressions come from the Pages export, else from the searches;
- pages that can be indexed and that no sitemap names. Numbered list pages are left out. The list is made only when a sitemap with addresses was read.

## Measuring again

`measure` replaces a plan nobody has touched. A plan you worked on stays. If it does not fit the new measurement, the new one is saved as `03_plan.new.json`.

With `--previous`, each link of the earlier plan gets one of these: `added` (the source now links to the destination from its text), `not added`, `source gone` or `destination gone` (no longer a page that can be indexed), or `not read this time`, when the crawl did not get there and nothing can be said.

## Constants

| Name | Value | Basis |
|---|---|---|
| `DEEP_CLICKS` | 3 | rule of thumb |
| `POSITION_FROM`, `POSITION_TO` | 4.0, 20.0 | rule of thumb |
| `MIN_IMPRESSIONS` | 10 | rule of thumb |
| `REPEAT_SHARE`, `REPEAT_MIN_COUNT`, `REPEAT_MIN_PAGES` | 0.3, 10, 20 | rule of thumb |
| `SITEWIDE_SHARE`, `SITEWIDE_MIN_PAGES` | 0.5, 10 | rule of thumb |
| `SEARCH_PHRASES`, `PHRASE_MIN_WORDS` | 3, 2 | rule of thumb |
| `MOST_MIN_WORDS`, `SHARED_WORDS_MIN`, `RELATED_WORDS_MIN` | 4, 3, 2 | rule of thumb |
| `MIN_SENTENCE_WORDS`, `MAX_SENTENCE_CHARS` | 6, 600 | rule of thumb |
| `MAX_ANCHOR_WORDS`, `NEW_LINKS_PER_SOURCE` | 8, 3 | rule of thumb |
| `SITE_NAME_SHARE`, `SITE_NAME_MIN_PAGES` | 0.5, 4 | rule of thumb |
| `EMPTY_PAGE_WORDS`, `EMPTY_PAGE_SHARE`, `BODY_SHARE` | 50, 0.5, 0.5 | rule of thumb |
| `MAX_TARGETS`, `MAX_SOURCES`, `OTHERS_SHOWN`, `ALSO_SEEN_ROWS`, `MAX_EXTRA` | 25, 8, 3, 10, 200 | choices made for this tool |
