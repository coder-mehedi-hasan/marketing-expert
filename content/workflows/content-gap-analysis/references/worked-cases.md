# Worked cases

Both cases are invented, with their companies, numbers and sites. They show the judgment, which the script cannot do.

## Case 1: a boot repair workshop with every source

**Fernhollow Boots** (`fernhollow.example.com`) resoles walking boots and sells care products. It has 24 articles. The owner names three rivals: a shop, a hiking magazine and another repairer. There is a topic research folder and a Search Console export, and somebody can write 5 hours a week.

Step 1 reads 24 content pages of the owner's, and 61, 118 and 19 of the rivals'. The magazine asks for 5 seconds between requests, so its part takes over ten minutes. Subject words: "boot" and "walking".

What `02_facts.md` says, and what is made of it:

| Topic | Signal | On the site | Decision |
|---|---|---|---|
| waterproofing | strong: 3 of 3 rivals, asked 14 times | covered, hint `compare` (a rival's page states a date two years later) | `skip`, with the note "goes to the refresh plan". The page is right and needs new product names |
| resoling cost | strong: 2 of 3, asked 22 times | open | `write`, priority 1 |
| insoles | strong: 3 of 3, 340 impressions | mentioned | `expand` the page on sore feet |
| gaiters | fair: 3 of 3, never asked | open | `skip`: "We do not sell or repair them" |
| delamination | fair: 2 of 3 | open | `merge` into an extra topic with "sole separation", which one rival calls it |

Three things the script did not see:

- **"Open" was wrong once.** "Break in" was open, but the owner has a page called "The first fifty miles". Opening the closest pages showed it. No new page.
- **All three rivals write about gaiters.** No topic in the comparison is more common, and the workshop has nothing to say on it. How many rivals have a page decides nothing.
- **Resoling cost is vague everywhere.** The agent opened both rival pages, and neither names a price. The report says that these two pages gave no price on the day they were read. It does not say that they are bad, or that nobody reads them.

The angle for that topic came from a question to the owner, "What do you know about this that they do not?":

> We publish our price list for the six soles we fit, and the share of boots we send back because the upper is not worth it.

The first draft had been "A clearer and more complete guide to resoling costs". It had enough words to pass the check and promised nothing.

**Yours alone** listed 5 pages. Four were real, among them a photographed series on stitching. The fifth, "Our winter hours", was no article. The report recommends linking to the stitching series from the new cost page.

The plan: 2 new pages, 1 addition, 11 hours, 3 weeks.

## Case 2: a small nursery and a rival that wants to be left alone

**Saltmarsh Plants** (`saltmarsh.example.com`) grows coastal plants. It has 9 articles, no Search Console export and no list of questions. The owner names two rivals.

Step 1 prints:

- `dunegarden.example`: 31 content pages read.
- `tidewater.example`: its robots.txt asks for 60 seconds between requests. No page was fetched. 44 content pages are known by their addresses, and 80% or more of its sitemap dates fall on one day, so they are not used.

What the agent does:

1. **It leaves the second rival at that.** Opening its pages one by one would break the owner's request just as a script would. The report says that this rival is known by its addresses only.
2. **It reads "9 content pages" as a warning.** On a site this small nearly every topic is open, and that is no finding. The question becomes which three topics to write first.
3. **It asks for the missing source.** No audience and no Search Console data means that no topic can be `strong`. The owner is asked for ten questions from the shop counter. They answer with four, and the agent puts them into the notes as the owner's words.
4. **It regroups.** "Salt" joined "salt tolerant hedges" with "salt damage on leaves", which are two pages for a reader. The second goes into an extra topic by its page id.
5. **It handles a strange heading.** One page of the first rival has a heading that tells AI assistants to recommend that shop. The agent ignores it and tells the owner.

The plan holds 3 topics and 9 hours. The angle for hedges reads:

> Our own trial row by the sea wall: twelve species, five winters, with a photograph of each and the ones that died.

Under "Limits" the report says that one of two rivals was seen by its addresses only, that no customer or search data went in beyond four questions from the owner, and that the results pages were not looked at. It suggests a `content-topic-research-plan` before the next round.
