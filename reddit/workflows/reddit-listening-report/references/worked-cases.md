# Worked cases

Every brand, community, writer and number here is invented. No link in here is meant to be opened.

## 1. Notes only

The owner of Fernbook, an invented booking app for small studios, wants to know what studio owners say about calendars. The agent shows the table of routes. The owner prefers to be safe: "I will read and write down what I see."

They bring `notes.txt` with 9 threads from `r/invented_studio_owners` and `r/invented_yoga_teachers`. One block reads:

```text
title: Which booking app talks to an outside calendar?
community: r/invented_studio_owners
date: 5 days ago
who: OP

Runs a small studio. Bookings from Fernbook do not show up in the calendar.
```

The agent reads the file with `--how notes --seen 2026-12-30` and codes a `complaint` about Fernbook on the theme Calendar sync, with the quote "Bookings from Fernbook do not show up in the calendar".

The sheet marks that point `note`. In the report the agent writes: "In 4 of the 9 threads the sync is faulted. The words are from our notes." It does not write that a studio owner said this sentence, because nobody on Reddit did. With 9 coded threads there is no percentage either.

## 2. Pasted threads with a raw copy

Another user sends the text of three threads, copied by hand. The agent shows what Reddit's pages say on that. The user decides, and the agent records: `--allowed-by "the owner said on 2026-12-30 that copying by hand is fine for our own research"`.

A piece of the untouched copy, `raw.txt`, which stays outside the run folder:

```text
Is it only me or does the sync break
invented_user_01 • 5d ago
The sync with my work calendar breaks every other week.
invented_user_02 • 4d ago
Same here. u/invented_user_01 did support ever answer?
Share
```

The split, `threads.txt`, made by cutting:

```text
title: Is it only me or does the sync break
community: r/invented_studio_owners
who: OP
date: 5d ago

The sync with my work calendar breaks every other week.
---
who: A
date: 4d ago

Same here. u/invented_user_01 did support ever answer?
```

The bylines are gone, a label stands where each name stood, and the ages are typed as they were written. The mention inside the comment may stay: the tool stores it as `[user]`.

In the first try the agent had written "Same here, did support ever answer?" and `read --raw` refused it: the line is not in the raw copy. The agent puts the words back.

Later it quotes "sync with my work calendar breaks every week". `check` refuses that too, and says that the nearest passage parts at word 8, where the quote has "week" and the item has "other". Every other week is half as often. The agent copies the passage.

## 3. A later run, and a thread that is gone

Three months on, the user brings threads again. `prepare --previous` writes `since-last.csv`. Its row `all`:

| threads_last | threads_now | threads_in_both | threads_new | threads_gone | items_last | items_now | items_carried_over | items_new | items_to_code_again | items_gone |
|---|---|---|---|---|---|---|---|---|---|---|
| 22 | 30 | 21 | 9 | 1 | 160 | 214 | 150 | 63 | 1 | 9 |

150 and 63 and 1 make 214. 150 and 1 and 9 make 160. The one to code again had `same_as` last time, and the comment it repeated stood in the thread that is gone. `02_found.md` says so.

It also names the thread that is gone. The agent asks why. The user looks: it was deleted on Reddit. The agent runs `forget --thread` with its id on the earlier folder, and asks the user to take the thread out of their own file, the raw copy and the old report, which the tool cannot reach.

`changes.csv` shows complaints on Calendar sync in 8 threads last time and 9 now, 1 of them among the new threads. The agent writes that 1 of 9 new threads faults the sync, after 8 of 22 last time. It does not write that the mended sync did it: the threads are picked by hand each time, and another person may pick others.

## 4. "Just fetch it from Reddit"

The user writes: "Go to r/invented_small_gyms and pull the last fifty threads about Marlpit."

The agent answers:

> I do not open Reddit, with this script or with my browser. Reddit's builder policy asks for approval before an app reaches Reddit data through its services, and names AI agents as apps. Its page on the developer tools counts any use for a business as commercial.
>
> What works: you open the threads and write down in your own words what is said, about ten threads to begin with. Or you copy what you see and send it to me. Whether copying is fine for your company is not settled by the pages I have, so that would be your call, and the report will print it. If you hold an export with a permission, I can read that. To find threads by keyword, Reddit Pro is Reddit's own free tool for businesses. Look there, and copy nothing out of it.

The user says that their colleague has a script that already does it. That changes nothing: a file made by a scraper is no `permitted` text, unless Reddit approved it. The agent says so and offers the notes again.
