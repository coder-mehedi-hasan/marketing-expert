# Method: how flags and suggestions are worked out

Two kinds of rule are kept apart here:

- **Google fact**: written on one of Google's own pages, read on 2026-12-25. The page is named.
- **Rule of thumb**: this tool's own choice, to pick posts worth looking at. No search engine publishes it.

Nearly every threshold is a rule of thumb. To change one, edit the constant at the top of `scripts/blog_audit.py`, run the `inventory` step again, and say so in the report.

## Which pages count as posts

The first rule that fits wins:

1. Redirects, errors and files are not pages.
2. `--not-post-pattern` matches: not a post. `--post-pattern` matches: a post.
3. A list: the address holds a part such as `category`, `tag`, `author`, `topic` or `archive`, or a page number. Also the start page, and pages whose `og:type` is `website`.
4. A post: article structured data (Article, BlogPosting, NewsArticle, TechArticle, HowTo, Recipe), or `og:type` is `article`, or a published date with at least 120 words (`MIN_POST_WORDS`).
5. Also a post, when the crawl was limited to the blog's folder: a working page in that folder with at least 120 words, even with no date and no article markup. Many small blogs mark up nothing. The reason says so.
6. Anything else is "other".

This is a guess. Rule 5 can take in a landing page that sits in the blog's folder: use `--not-post-pattern`. With `--whole-site`, or a start at the site's root, rule 5 is off, because any page of the site would pass it. A post with no date and no markup then ends up in "other", and the script points out such pages when they sit in the same folder as the posts.

## What is measured

**Main content.** The part of the page inside its article element, else its main element, else the whole page without menus, headers, footers and sidebars. A page that builds its menu or its related posts box out of plain blocks inside the article has them counted as text and as links.

**Last touched.** The modified date, or the published date when there is none or it is later. Both come from structured data, meta tags or a time element.

**Links in.** How many other crawled pages link to the post. A link to an old address that redirects counts for the final one. Pages that name another page as their canonical count as that page.

**Links in from the text** (`body_links_in`). Only links inside the main content, and not from lists of posts. A menu repeats on every page and the blog index links to everything, so neither shows that a writer pointed a reader at the post.

**Broken links.** Links in the text to a page that was fetched and answered 4xx or 5xx or not at all, also after a redirect. 429 (too many requests) is not counted. Outside links count only with `--check-external`. An outside site that answers 401, 403, 405, 429 or 999 may only be turning a script away, so those links are kept apart as `refused_links` in `02_inventory.json`.

**Reading ease.** Sentences are split at full stops. Headings and short lines without a full stop are left out. The Flesch score needs syllables, which are guessed from vowel groups, so it is an estimate. It is given only for pages whose `lang` starts with `en`.

## Joining the exports

Addresses are matched exactly first, then without regard to `http` or `https`, `www.` and a slash at the end, then without tracking tags such as `utm_source`. A row for an address that redirects is added to the post it ends at. Clicks and impressions are added up, CTR is worked out again, and position is averaged by impressions.

Linking sites are not added up across addresses, because the same site may link to both. The larger number is used.

**Missing posts.** The Search Console screen exports at most 1,000 rows (Google fact: see the pages named in `search-console-export.md`). In a Pages file with 1,000 rows or more, a missing post has unknown traffic. In a shorter one it had no impressions and gets zeros. Traffic is also unknown when a post's row could not be read, and for every post when no row matched any post. Each period follows the rule on its own.

A short export that holds under half of the indexable posts (`FEW_POSTS_SHARE`, a rule of thumb) brings a warning, because a filter on query, country or device gives the same picture. The zeros and the suggestions stay as they are.

## Flags

| Flag | Raised when | Constant | Rests on |
|---|---|---|---|
| `not_indexable` | Status is not 200, or noindex, or the canonical names another page, or robots.txt blocks Googlebot | | Google facts, below |
| `thin` | Under 300 words | `THIN_WORDS` | Rule of thumb. Google says it has no preferred word count ("Creating helpful, reliable, people-first content") |
| `no_date` | No date in the markup | | Google recommends a visible, labelled date and the same date in structured data (publication dates page) |
| `stale` | Last touched over 730 days ago | `STALE_DAYS` | Rule of thumb |
| `old_year_in_title` | The latest year in the title or main heading is before this year | | Rule of thumb. A post about 2019 on purpose is fine |
| `orphan` | No crawled page links to it | | Rule of thumb. Readers and crawlers reach pages through links |
| `weakly_linked` | Fewer than 2 pages link to it from their text | `MIN_BODY_LINKS_IN` | Rule of thumb |
| `no_links_out` | No links to the site's other pages in the text | | Rule of thumb |
| `broken_links_out` | At least one broken link in the text | | A plain fault for readers |
| `missing_title`, `missing_h1`, `several_h1`, `missing_meta_description` | As named | | Good housekeeping, not a Google limit |
| `duplicate_title`, `duplicate_meta_description` | The same as on another indexable post | | Rule of thumb |
| `long_title` | Over 60 characters, without the site's name | `TITLE_LENGTH_HINT` | Rule of thumb. Google sets no limit and cuts titles to fit the screen (title link page) |
| `no_author` | No author in the markup | | Rule of thumb. Google suggests making clear who wrote a page (helpful content page) |
| `no_article_schema` | No article structured data | | Rule of thumb |
| `images_without_alt` | An image in the text with no alt attribute. An empty one is fine for decoration | | Accessibility practice |
| `hard_to_read` | Over 25 words a sentence on average | `HARD_SENTENCE_WORDS` | Rule of thumb |
| `duplicate_content` | The same text as another post | | Measured |
| `near_duplicate` | An estimated 60% or more of its 5-word runs in common with another post | `NEAR_DUPLICATE` | Rule of thumb on an estimate |
| `overlap` | Same topic as another post, see below | `TITLE_OVERLAP` | Rule of thumb |
| `declining` | Clicks fell by at least 25% and at least 10 | `DECLINE_SHARE`, `DECLINE_MIN_CLICKS` | Rule of thumb |
| `rising` | Clicks rose by as much | the same | Rule of thumb |
| `striking_distance` | Average position 8 to 20 with at least 100 impressions | `STRIKING_FROM`, `STRIKING_TO`, `STRIKING_MIN_IMPRESSIONS` | Rule of thumb. Positions 5 to 7 are left out: they are already well up the first page |
| `low_ctr` | At least 200 impressions, and a CTR under half the middle value of this blog's posts at similar positions (1 to 3, 4 to 10, 11 to 20). Needs 5 posts in the band | `CTR_MIN_IMPRESSIONS`, `CTR_SHARE_OF_MEDIAN`, `CTR_MIN_POSTS` | Rule of thumb. There is no official benchmark |
| `no_clicks` | Traffic is known and is zero | | Measured |
| `top_post` | In the top 10% by clicks, rounded up | `TOP_SHARE` | Rule of thumb |

Google facts behind `not_indexable`, with their pages on developers.google.com:

- Pages that answer 4xx are treated as not existing and drop out of the index (HTTP status codes page).
- `noindex` works as a meta tag or a header, and `none` includes it (block indexing page, robots meta tag page).
- A canonical tag is a strong signal about which of several addresses to show (consolidate duplicate URLs page).
- A page blocked in robots.txt can still be listed, without its content (the same page).

So "not indexable" means "the site asks search engines not to list it". It does not prove that Google leaves it out. When a flagged post has clicks, Google is listing it anyway.

## Posts on the same topic

Only indexable posts are compared. Four signals join a pair:

1. **Titles.** The site's name comes off first: a title piece that stands first or last on at least half of the pages, and at least three. Then the words of the title and main heading are taken without stop words, numbers and a final "s". Two posts are joined when they share at least 2 words, and at least half of all their words together.
2. **Queries**, when the export has pages and queries. Two posts are joined when both were shown at least 10 times for a query, and it is the query each was shown for most. Other shared queries are listed in the summary and join nothing. A strong post collects impressions on its neighbours' queries, and joining on those would suggest folding good posts into it.
3. **The same text.**
4. **Nearly the same text**, estimated from the 64 smallest hashes of each post's 5-word runs.

Posts joined directly or through others form a group. The suggested primary has the most clicks when traffic is known, else the most links in, else the most words.

**Title overlap finds candidates. It does not prove that two posts compete.** Stop words are English only, so expect weaker groups in other languages. A large group is often a series.

## The suggestion

The first rule that fits wins:

1. Not indexable: **review**, listed apart. Settle that first.
2. In a topic group, or a copy of another post, and not the primary: **merge** into the primary. When it is joined to the primary only through a third post: **review**.
3. No clicks, and at least two of these: thin, stale, hardly linked: **remove**. But **review** when it was published under 90 days ago (`NEW_POST_DAYS`), or when it is the primary of its group.
4. Declining, or old (stale or an old year in the title) with at least 50 impressions: **refresh**.
5. Striking distance: **keep** when clicks are rising. Otherwise **expand** when it is thin or shorter than the blog's middle value, else **refresh**.
6. Low CTR: **retitle**.
7. Traffic not known: thin means **review**, else old means **refresh**.
8. Otherwise **keep**.

A top post is never suggested for merge or remove. It becomes **review**, with the reason.

Two effects to know about:

- Rule 5 comes before rule 6, so a post at positions 8 to 20 with a poor click rate is suggested for refresh or expand, or for keep when it is rising. The click rate is in its reasons. Retitle is often the better first step.
- A rising post can still be suggested for refresh by rule 4, when it is old and still shown. The rise is in its reasons.

Fixes, such as a broken link or a missing description, never change the suggestion. They are listed beside it.

## What finalize checks

- Every post has one entry, and every entry is a post.
- The action is one of the seven, with a priority of 1, 2 or 3. Keep needs none.
- A merge goes into another post that is itself staying.
- A redirect goes to a page that answered 200 in the crawl and is staying.
- There is a note when the action differs from the suggestion, when a top post is merged or removed, and when a post is removed with no redirect.

It also warns, without stopping, when a post is merged into one that search engines are told to skip, and when a post with links from other sites is removed with no redirect.
