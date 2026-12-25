# Method

How the script works out what it prints. Unless a line names Google, Stack Exchange or Wikimedia, the rule is this tool's own rule of thumb. The constants stand at the top of `scripts/topic_research.py`.

## Collecting

**Texts sent to the suggestion address.** Quick: the seed, the seed with a space after it, and each of the 12 question words before the seed. That makes 14 requests a seed. Full adds the seed with each letter a to z after it, and with each of the 5 modifiers (vs, or, for, with, without). That makes 45. A suggestion that equals the typed text is dropped.

**When a source is stopped.** Suggestions: after 3 failures in a row. Stack Exchange: when the daily quota is used up, or when it asks for a pause of more than 60 seconds. Shorter pauses are kept. All requests of step 1 together stop at 300. Stack Exchange is asked first, because it takes few.

**Search Console.** A search is kept when it holds every word of a seed or is shaped like a question.

**Lists.** A line of more than 25 words is cut to its first sentence that ends in a question mark, or dropped. Masked are email addresses, runs of 6 or more digits, and 9 or more digits split by spaces, dots, dashes or brackets, as phone numbers are written.

**One phrase, many places.** Two texts are the same phrase when they match without case, extra spaces and end punctuation. The most common spelling is shown. "How do I clean it" and "how to clean it" stay two phrases.

## Words

Words are compared after their endings are cut: -s, -es, -ed, -ing and a final -e, with a floor on the letters that must be left. So "smell", "smells" and "smelling" meet. "Freeze" and "frozen", or "permit" and "permission", do not. Question words and a short list of English words such as "my" and "with" are left out. `--stopwords` adds to that list.

In another language, only the question words and stop words you give are known, and the word endings cut are still the English ones.

## Types

The first pattern that fits gives the type, in this order:

| Type | Pattern |
|---|---|
| `comparison` | vs, versus, or, difference between, better than |
| `cost` | cost, price, worth it, cheap, expensive, budget, and under, below or less than followed by a number |
| `problem` | not working, won't, stopped, fix, problem, leaking, why is my, why does my |
| `how_to` | how to, how do, how can |
| `timing` | starts with when, "when to", "when should", how often, how long |
| `best` | best, top |
| `what_is` | what is, what are, meaning |
| `why` | why |
| `yes_no` | starts with can, does, is, are, should or do |
| `other` | everything else |

These are patterns of words. They are not what a search engine takes the intent to be, and they misfire: "Can it dry in less than 2 hours?" becomes `cost`. In another language only `question` and `other` are told apart.

## Groups

**Which seed.** A seed is a loose tag. A phrase need not hold all of its words.

1. A seed's distinctive words are the ones no other seed has. With one seed, that is all of them. Beside "espresso machine", the distinctive word of "espresso grinder" is "grinder".
2. A phrase belongs to the seed with the most distinctive words in it, one at least. In a tie it goes to the seed whose request brought it in (a suggestion or a Stack Exchange question), else to the seed given first.
3. A suggestion without any distinctive word belongs to the seed it was typed for.
4. A seed can have no distinctive word at all, such as "espresso machine" beside "descale espresso machine". It takes the phrases left over that hold it whole.
5. Everything else goes under "(no seed)".

**Which group.** A phrase's further words are its words minus all words of its seed.

1. Each phrase is headed by its most frequent further word that at least 2 phrases of the seed share. In a tie the longer word wins, then the alphabet. A word that ends up with one phrase makes no group.
2. A further word in more than 25% of a seed's phrases (`GENERIC_SHARE`) is too common for that, from 12 phrases on (`GENERIC_MIN_PHRASES`). It heads a group only for the phrases that no other word could place, so that a big subject stays together. Under "(no seed)" it heads none, because those phrases would have nothing else in common. The facts file names these words.
3. Phrases that hold no further word form a group of their own.
4. What is left goes to the single questions of the seed.

**The name** of a group is every word found in at least 80% of its phrases (`LABEL_SHARE`), seed words included, in the order of the best attested phrase that holds them all. So a name never claims a word that most of its phrases lack.

**"May be one topic with"** names another group, 5 at most, when one of these is true:

- They share half or more of the smaller one's further words, within a seed or with a group under no seed.
- The word one group is headed by begins the other's, with at least 4 letters ("temp", "temperature"), under the same condition.
- The same page is the best match for both, by title or heading.

The same input always gives the same groups. The rule is blunt on purpose: it turns a few hundred phrases into something a person can review. Its known faults:

- **A group can hold two subjects** that share a word. Groups under no seed, and groups named by a too common word, are the loosest.
- **Different words for one thing stay apart.**
- **A question that compares two seeds** can go to either, so its phrases may be split. `worked-cases.md` shows one.
- **One broad seed** collects most phrases and gives vague groups. Use 2 to 5 narrower ones that differ in more than a shared word.

## Evidence

| Label | Rule |
|---|---|
| `strong` | Seen in the user's own audience, or in 3 or more kinds of source |
| `fair` | 2 kinds of source, or 100 Search Console impressions, or 1,000 Stack Exchange views |
| `thin` | The rest |

A kind of source is: the own audience (the labels customers, support, sales, chat and email together), Search Console, Stack Exchange, suggestions, and each list with another label.

Groups are ordered by label, then times asked by the own audience, impressions, views and number of phrases. This is a sort order, not a measure of demand. A Stack Exchange question found for two seeds counts once.

## What the site has

Left out of the comparison: category, tag, author and numbered pages, and copies that name another page as the main one. The site's name is cut from titles. A line that only repeats another page's title is a link to it and does not count.

The key words of a group are the words of its name. The key words of a phrase are all its words. They are compared in two passes:

1. **All key words**, 2 at least. When a title or heading holds them all, the verdict is `covered` or `section`, by the table below.
2. **Only when no page does**, the words that say what the whole site is about are left out, and the rest is compared again. These are the words in more than 30% of the page titles (`SITE_COMMON_SHARE`), when at least 8 pages were read (`SITE_COMMON_MIN_PAGES`). The script prints which words they are.

On a site about espresso, "espresso" is such a word. "Why is my espresso sour?" still covers the group "espresso sour" in the first pass. "Descaling your machine" covers "descale espresso machine" in the second.

| Verdict | Rule |
|---|---|
| `covered` | One title or H1 holds all key words |
| `section` | One H2 or H3 holds them, together with the title and H1 it sits under. At least one key word is in the heading itself, and not only one that is common to the site |
| `mentioned` | One sentence holds them all |
| `open` | None of these |
| `unknown` | No site was given, or fewer than 2 key words are left for the second pass (`MIN_KEY_WORDS`) |

One word is too little to compare: a news post with "coffee" in its title does not answer every question on coffee. The pages with that word in the title are listed instead, for you to read.

The three best pages are kept. When Search Console names the page shown for a group's searches, it is listed with its position.

In the tables, each phrase is compared on its own, by the same rules. So a group can be `covered` while a longer phrase in it is `open`. The brief for an addition uses them too, and sorts its questions into those the page has a place for and those it has not.

It compares words. A page that answers in other words is missed, and a title can promise what the page does not hold.

| Verdict | Suggested |
|---|---|
| `covered` | `covered` |
| `section` | `expand`, with that page |
| `mentioned`, `open` | `new`, or `weak` on thin evidence |
| `unknown` | `new_or_expand`, or `weak` on thin evidence |

## Interest over the year

Weeks are averaged into months, and the present month is left out because it is not complete. At least 24 months in a row are needed.

- **Peak month**: at least 1.25 times the mean of its 12 months, in every year covered.
- **Low month**: at most 0.8 times that mean, in every year covered.
- **Direction**: the last 12 months against the 12 before. A change of 15% or more is `up` or `down`, anything else `level`.

Two years are few. One odd spring can hide a season, or make one.

Wikipedia is asked for the last 24 complete months.

## The check of the plan

`finalize` refuses, among others: a group left out, listed twice or unknown, a phrase used by two topics, work without a title, main question, priority, hours or must-answer phrase, a new page without a format, an addition without a page that was read, a merge into a topic that is itself merged or skipped, and two new topics with the same title or main question.

It asks for a note when strong evidence is skipped, and when a new page is planned where the site has one or the evidence is thin. These are the decisions somebody will ask about later.

## Schedule

Topics run in order of priority. Within one priority come first the jobs of an hour or less, then the topics with more evidence. Hours form one continuous line, so a long job begins in what is left of a week. A job of an hour or less is never split. "Look again on" is 90 days after the last day of the job's last week.

A deadline that is missed is a warning. A topic finished inside or after the peak months is a hint. The peak meant is the one running today, or else the next. Neither stops the plan.

**One phrase that carries a topic.** "Read this first" names a phrase that gives more than half (`DOMINANT_SHARE`) of a topic's Stack Exchange views or Search Console impressions, when the topic has other phrases and neither `must_answer` nor `also_answer` holds it. It may be right. It may also be a popular question on another subject.

## What rests on a published source

- Google's suggestions reflect real searches, do not simply show the most common ones, and some are withheld: support.google.com/websearch/answer/7368877.
- Google has no preferred word count, and suggests asking who made a page, how and why: developers.google.com/search/docs/fundamentals/creating-helpful-content.
- `backoff` must be obeyed: api.stackexchange.com/docs/throttle.
- Scripts should name a contact: Wikimedia's User-Agent policy, foundation.wikimedia.org.

Everything else on this page is a choice made for this tool.
