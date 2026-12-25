# Two worked cases

Both companies are invented, and so are their questions and numbers. The groups, labels, suggestions and dates are what the script gives for these numbers on 1 December 2026.

## Case 1: a question asked every week, and no group for it

**Larkfield** sells worm bins and bokashi buckets. Its blog at `https://larkfield.example/blog/` has five posts. One person can write 5 hours a week. The seeds were "worm bin" and "bokashi bucket". The sources were a support export, a Search Console file with pages, Stack Exchange's gardening site, Google's suggestions, and a Trends file for "worm bin".

Step 1 kept 25 phrases from 4 kinds of source. Step 2 read 6 pages, the blog's front page among them, and made 6 groups and 7 single questions:

| Group | Own audience | Search Console | Stack Exchange | Evidence | On the site | Suggested |
|---|---|---|---|---|---|---|
| worm bin smell | asked 13 times | | | strong | open | new |
| worm bin winter | asked 8 times | shown 480 times, position 11.2 | 900 views | strong | mentioned | new |
| worms leaving bin | asked 3 times | | 5,200 views | strong | open | new |
| bokashi bucket liquid | | shown 310 times, position 14.8 | 2,400 views | strong | open | new |
| start worm bin | | shown 2,740 times, best position 4.6 | | fair | covered | covered |
| worm bin smells ammonia | | | 3,100 views | fair | open | new |

The facts file calls "smell" too common: it is in 6 of the seed's 20 phrases, over a quarter. It named a group all the same, for the phrases no other word could place. Two phrases also shared "ammonia" and went there.

**What the table hides.** "Is a bokashi bucket better than a worm bin?" was asked 5 times and is not in it. It holds both seeds in full, so it went to the one given first. The suggestion "bokashi bucket vs worm bin" went to the other seed, because it was typed for that one. Each was alone, and both ended up among the single questions. The agent read those and saw it at once.

What the agent decided:

**worm bin smell: new, priority 1, 5 hours.** "Worm bin smells, or the worms are leaving: what to do". The groups on ammonia and on worms leaving were merged into it, because the agent judged that a reader with a smelly bin and one with fleeing worms check the same things. The owner confirmed that. The topic now holds 9 phrases, and customers asked its questions 16 times.

**worm bin winter: new, priority 1, 5 hours.** Agreed. A list of winter jobs has one sentence on moving the bin into the shed, and Google shows that post for "worm bin winter" at position 11.2. The brief tells the writer to link to it.

**x1, made by hand: new, priority 2, 4 hours.** "Bokashi bucket or worm bin", from the two single questions. The page is a comparison.

**bokashi bucket liquid: new, priority 3, 3 hours.** Nobody asked the shop, so it can wait. Google shows the post on small kitchens for it, at position 14.8. That post says that the liquid must be drained, and not what to do with it.

**start worm bin: skip.** The post exists and holds position 4.6. The searches are the largest number in the table, and they are no reason to write the page twice.

The first run of `finalize` named four phrases that gave more than half of a topic's views or impressions and stood in neither list. One was "Why are the worms leaving my worm bin?", with 5,200 of the topic's 8,300 views. All four were on the subject, so the agent named them in `also_answer`, and the cautions went away.

The plan came to 17 hours in 4 weeks, from 7 December to 3 January. Two things from the summary went into the report:

- **Season.** Interest in worm bins peaks in March, April and May in both years of the Trends file. All four pages are finished before March.
- **A single question left out.** "How long is delivery?" was asked 7 times. It is no blog topic, but it suggests that customers cannot find the answer in the shop. The agent said so under "Do first".

## Case 2: ten lines of notes and no site

**Tarnwick Cabins** builds garden offices and has no blog yet. The user asked for topics and could give two things: six lines remembered from sales calls, and four questions copied by hand from a results page. They did not want anything sent to Google, so step 1 ran with `--no-suggest`, one seed, "garden office", and the labels `sales` and `people-also-ask`.

The six lines held one question twice, so there were 9 phrases. They made one group and 7 single questions:

| | Phrases | Evidence |
|---|---|---|
| Group "garden office winter" | "How warm is a garden office in winter?", "Can you heat a garden office in winter?" | strong, asked twice on calls |
| Single questions | the permit (asked twice), building time, planning permission, heating, cost, value of the house, "Can I sleep in it?" | |

"Strong" says only that customers asked. Two mentions are two mentions, and the report says so.

With nine phrases, the grouping is no help and the reading takes a minute. The agent did three things the script cannot:

- **It joined "permit" and "planning permission".** They share no word and are one question. "Can I sleep in it?" went with them, because the owner said the rules differ for sleeping. That became an extra topic with 3 phrases, asked 3 times on calls: priority 1, 6 hours.
- **It moved "How do you heat a garden office?" into the group on winter**, with an extra topic of decision `merge`. Priority 2, 4 hours.
- **It skipped the cost question**, with the note that the owner does not want prices on the site yet. The evidence was thin, so the script would not have insisted on a note. The owner will want to remember the reason all the same.

The site was not read, so the script suggested `new_or_expand` and could not say more. There is no blog, so `new` was right, and the note says so.

The plan came to 10 hours in 2 weeks. The report opened with its weakest point: two topics rest on a handful of remembered calls. Its first task was for the user, to write down every question from the next ten calls. Under "Limits" it says that no search data was used at all. Under "Open questions" it asks who can confirm the planning rules, because the brief must not guess at them.
