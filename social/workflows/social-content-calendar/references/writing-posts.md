# Writing the posts

Everything here is a rule of thumb, except the length limits, which come from the networks' own pages. The user's voice goes before all of it.

## Before the first post

1. Read the voice in the brief, then the user's top posts in `02_facts.md`. They show how the brand sounds when it works.
2. Read each page you write about, or its brief file.
3. Write down one sentence for each item: what will the reader know, feel or do afterwards? That sentence is the idea. The posts tell it in different ways.

## One idea, several networks

Take the same event and change the way in, not only the length.

| Network | A way in that often fits | Limit that is checked |
|---|---|---|
| LinkedIn | A question from work, a decision and its reason, a lesson | 3,000 characters |
| Instagram | What the picture shows, then the point | 2,200 characters |
| Facebook | News for people who know you already, an invitation | none known |
| X | One sharp sentence, or one question | 280, by X's own count |
| Threads | A thought that invites an answer | 500 characters, emoji count more |
| TikTok | What happens in the first seconds, then the caption | 2,200, or 4,000 for photos |
| YouTube | What the viewer will be able to do. It needs a title | 100 for the title, 5,000 for the description |
| Pinterest | What the picture helps with, in the words people search. It needs a title | 100 for the title, 800 for the description |
| Bluesky | As on X, a little calmer | 300 characters as a reader sees them |
| Mastodon | Plain talk, no sales voice | 500 by default |

The limit is the most a post may have, not a target. `method.md` says where each figure comes from and how it is counted.

An example, for an invented shop that opens a repair desk on Saturdays:

- LinkedIn: "Why would a shop repair what it could sell new? We asked ourselves that for a year. From Saturday the answer stands on a table by the door."
- Instagram: "This lamp came in with three broken parts. Swipe to see it leave."
- X: "Saturdays, 10 to 14: bring the broken one before you buy the new one."

The claims in these lines (a year, three parts, the hours) would all have to be true and confirmed.

## The first line

- Start with the point. Background can follow, or stay out.
- A question works when the reader has an answer to it. "Do you clean the wand before or after?" is one. "Are you ready for 2027?" is not.
- Leave out "We are excited to announce". Say the news.
- Do not hide the point to make people click. They notice.
- Do not open two posts in the same way. The script lists those that share a first line.

## The rest of the post

- One thing in each post. If you need "also", you have two posts.
- Short sentences and short paragraphs. Read it aloud once.
- End where the thought ends. A question or a request at the end is good when you want the answer, and noise when it is a habit.
- Hashtags: few, and only words people would really follow. `hashtags_max` in the brief is the user's own rule. LinkedIn's own, undated suggestion for Pages is 3 to 5. Instagram's developer page allows 30, and its Help Center was reported to say 5 on 2026-12-26, so above 5 the script asks you to check in the app.

## Links

Ask the user where links go on each network, and write that into the brief:

- `in_post`: the address stands in the text. On X every link counts 23, whatever its length.
- `first_comment`: the text stays free of links, and `first_comment` holds a short line with the address. The user has to post that comment too, so say so in the report.
- `none`: no address in the text. If the user has a link in their profile, say "link in bio" only when they told you so.

When the page is not live yet, `link_pending` is true. Leave room for the link: on X that is 24 with the space.

## Pictures and videos

- Write one line that a designer or a person with a phone can act on: "Photo from above: a cup with a clumsy heart next to a steel jug". Not: "nice coffee picture".
- Ask for things that exist. A picture of a customer needs their permission: `needs_input` until it is there.
- `alt_text` says what can be seen, in one sentence, without "picture of". For a video, say what happens. If the picture holds text, repeat that text.
- One picture can serve two networks. Give both posts the same `asset_id` and the same words in `asset`. Then it is counted and made once.

## Posts for each role

| Role | What it has to do |
|---|---|
| teaser | Make people curious and give the date. Promise only what is sure |
| announce | Say what, when, for whom and how to join. This is the one with the practical details |
| reminder | One new reason, and the date again |
| day, launch, open, moment | Say that it is here |
| second angle | A different question about the same page. Not "in case you missed it" |
| follow up, recap | What happened, or how it is used. It can only be written in part before the day, so it is often `needs_input` |
| last call | The end of the offer, and only the real one |
| update | What is new on the page. Not "we updated our article" |
| reshare | The best single point of the page, for people who never saw it |
| idea | What the user wanted to say. When it is carried from the last calendar, its old draft stands in `carried_text`: check that it is still true |
| repeat | The idea of the old post in new words, with a new example |
| original | Something about the theme itself, with no page behind it |

## What never to claim

- A number, price or date that is not in the facts, the notes or on the page.
- "Our customers love it", "everybody asks us", "best in class", unless the user gave you the evidence.
- A quote or a customer who does not exist, or one who did not agree.
- Scarcity that is not real.
- What happened behind the scenes, if nobody told you. A made-up anecdote is a false statement in the user's name.
- That something is new, first or only, unless it is.

If a post needs one of these to be interesting, write it as `needs_input` and say what would make it true. "One real question from the workshop, from the person who gave it" is a good `needs`.
