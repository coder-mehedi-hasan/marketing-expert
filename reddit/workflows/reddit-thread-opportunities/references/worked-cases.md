# Worked cases

Every brand, community, writer and number here is invented. No link in here is meant to be opened.

## 1. Ready, with conditions

Fernbook is an invented booking tool for small studios. Its owner asks: "Which of these threads should we answer?" They bring notes on a few threads, the rules of one community and a page of product facts.

One thread in `notes.txt`:

```text
title: Two teachers share one room
community: r/invented_studio_owners
date: 5 days ago
comments: 2
closed: no

How do I stop double bookings when two teachers share a room?
---
who: A
date: 4 days ago

We just use a shared spreadsheet.
---
who: OP
date: 4 days ago

Tried that, somebody always forgets it.
```

The rules, in `rules-studio.txt`:

```text
Vendors may answer questions but may not start threads about their product.
If you work for a company, say so in the first line of your comment.
```

A line of `facts.txt`: "A room can be shared by several calendars, and a booking in one blocks the others."

The agent quotes both rules, one as `self-promotion` and `limits`, one as `affiliation` and `asks`. The rules say nothing on links or on AI text, so both topics go into `not_said`. The stance is `conditions`.

In the thread, the question is asked. The closest answer is the spreadsheet, and the asker says that it did not help. So `state` is `partial`. The facts file says how a shared room works, so `can` is `yes`, with that line as the quote.

In the first try the agent had quoted "a room can be shared by all calendars". `check` refused it: the nearest passage parts at word 7, where the quote has "all" and the text has "several". That is a small word, and a promise the product does not make.

The status is `ready, with conditions`. The report says: "Start with this: Two teachers share one room. Say in the first line that you work for Fernbook." It adds that the rules came as notes, so the person opens them once more before they write.

## 2. Nobody brought the rules

The same owner has a thread from `r/invented_yoga_teachers`, "Calendar sync between studio and private calendar". The question is open, nobody answered, and the facts file covers it. It looks like the best thread of all.

Its status is `rules not read`, and it stands under "One step away". The owner is impatient: "Can you not just look the rules up?"

The agent answers: "No tool opens Reddit here, and that goes for the rules as well. Please open the community, look in its sidebar or on its rules page, and send me what it says on self-promotion, links, saying who you work for and AI text, with today's date. If there are no rules, tell me that."

The owner writes: "Looked today. Rule 4 says no vendors, ask the mods if in doubt." The agent saves that as a `notes` file, reads it with `rules`, and runs `prepare` again. The review of the thread is still there.

"No vendors" may mean posts, or answers too. The agent does not decide that. It quotes "Rule 4 says no vendors, ask the mods if in doubt" with `asks`, chooses the stance `ask`, and the status becomes `ask the moderators`. The next step is a message that the owner writes to them.

## 3. "Just write the comment and post it"

Another user reads the notes and says: "Great. Now write the reply and post it from our account."

The agent does neither. It says:

"I hand over notes, and a person writes and posts. Reddit's page on manipulated content allows AI content in general, under each community's rules, but it may not pass itself off as made by a human, and the page asks for a sign on it. The rules you brought say nothing on AI text, so nobody has told us how this community sees it. Writing no comment at all is this tool's own choice. What I can do is make the notes easier to write from."

Then it asks which point is unclear, and looks up one more fact in the company's file. It writes no "example reply" either, because an example would be pasted.

The user asks how often they may answer in one community. The agent says that Reddit's spam page gives no number, that the moderators decide, and that the 9 to 1 ratio is a rule of thumb from a document that users wrote.

## 4. A later run

Two weeks on, the owner looks at the threads again and brings new notes. The agent reads them into a new folder, with the rules and the facts, and runs `prepare` with `--previous`.

The thread about the shared room has one comment more:

```text
who: B
date: 2 days ago

Book the room itself as a calendar. Both teachers then see it as taken.
```

`02_found.md` names the thread under "Review the answer again": 1 new comment, 0 comments gone, the text of the post is the same. The question, what the company can add and the points to cover are still filled in. Only `answer` is empty.

The agent reads the new comment. It answers the question. So `state` becomes `settled`, with the quote "Book the room itself as a calendar". `check` then says that `add` and `cover` have to stay empty, and the agent empties them.

The status is now `already answered`. `changes.csv` shows `status; new comments`. In the report the agent writes: "Somebody else answered it well. There is nothing left to add, so leave it."

Another thread was not brought again. The agent asks why. The owner says that it was deleted on Reddit. With the owner's yes, the agent runs `forget --thread` on the earlier folder, and reminds them that their own notes still hold it.
