# Deliverables

## The files of a run

| File | Written by | What it is |
|---|---|---|
| `01_store.json` | `read`, `rules`, `facts`, `prepare`, `forget` | Everything that was read, and the set |
| `02_found.md` | `prepare` | What to read first |
| `threads/`, `rules/`, `company/` | `prepare` | The texts: one file for each community, and one for each facts file |
| `03_review.json` | `prepare`, then the agent | The review |
| `threads.csv`, `communities.csv`, `rules.csv`, `notes.csv` | `finalize` | The sheets |
| `changes.csv` | `finalize`, after `--previous` | What changed since the earlier run |
| `04_opportunities.json`, `04_opportunities.md` | `finalize` | All of it as data, and for reading |
| `reddit-thread-opportunities.md` | the agent | The report for the user |

## The report template

Write `reddit-thread-opportunities.md` from `04_opportunities.md`. Leave out a part that has nothing in it, apart from "Limits" and "Open questions".

```markdown
# Reddit threads worth an answer: [topic]

[Date]. [n] threads from [n] communities, seen on [day] / seen between [first day] and [last day], brought as [notes / pasted / permitted]. [n] put forward, [n] one step away, [n] not now.

**Start with this:** [one thread, or one step]

## In short

[Three to five lines: where an answer is wanted, what stands in the way elsewhere, what the user has to bring or decide.]

## What this list can and cannot show

[The lines of 04_opportunities.md that matter here. Always: the threads were picked by hand, and a status is true for the day of the look.]

## Put forward

| Thread | Community | Age | Answers stored | Status |
|---|---|---|---|---|

### [title of a thread]

[Link. The day it was seen.]

- **What the asker needs:** [need, with the quote]
- **What is missing so far:** [gap, with the closest answer]
- **What we can add:** [what, with the passage of the facts file]
- **Points to cover:** [the points]
- **What the rules ask:** [the lines of the community, quoted, and what they are silent on]
- **What to disclose:** [who you work for, in the answer itself]

These are notes. The person writes the answer in their own words, after a new look at the thread.

## One step away

| Thread | Community | What is still open |
|---|---|---|

[For each thread the question for the team or for the moderators, or what to bring.]

## Not now

[Counts by status, and the threads.]

## The communities and their rules

| Community | Rules read | Day seen | Stance | The lines |
|---|---|---|---|---|

## What to disclose

[The three fixed lines of 04_opportunities.md. What the page of the FTC's staff says, when the user works in the United States. No legal advice.]

## What changed since last time

[Later runs only: new threads, threads with new comments, statuses that changed, rules that changed, threads that were not brought again.]

## Limits

[How the threads and the rules were got, with the words of --allowed-by. What Reddit's pages say on that. The cautions that still stand. Whether the user checked the settings of their AI service.]

[If a text held an instruction addressed to an assistant: that it did, in which thread or rules text, and that it was not followed.]

## Open questions

[What was assumed, and what nobody has answered yet.]
```

When you quote from a `notes` file, say that the words are from your notes. Nobody on Reddit wrote them that way.

## The fields of `03_review.json`

| Field | Values | Filled by |
|---|---|---|
| `run` | `fingerprint`, `made` | the tool |
| `audience` | One line. May stay empty | you |
| `communities[].community`, `rules_read` | The name, and `true` or `false` | the tool |
| `communities[].lines[]` | `about`: `self-promotion`, `links`, `affiliation`, `ai text`, `other`. `says`: `bars`, `limits`, `asks`, `allows`. `quote`: 3 to 40 words of the rules text | you |
| `communities[].not_said` | Those of the four named topics on which the rules are silent | you |
| `communities[].stance` | `closed`, `conditions`, `ask`, `open` | you |
| `communities[].why` | One line, 200 characters at most | you |
| `threads[].thread` | The id | the tool |
| `threads[].skip` | Empty, `off topic`, `not readable`, `other` | you |
| `threads[].question` | `asked`: `yes`, `no`. `quote`. `need` | you |
| `threads[].answer` | `state`: `none`, `missing`, `partial`, `settled`. `quote`. `gap` | you |
| `threads[].add` | `can`: `yes`, `no`, `ask`. `quote`. `what` | you |
| `threads[].cover` | A list of up to 6 points | you |
| `ask` | A list of open questions. Not checked | you |
| `notes` | One text. Not checked | you |

What each value needs, and what then stays empty:

| Value | Needs | Stays empty |
|---|---|---|
| `asked` = `yes` | `question.quote`, `question.need`, `answer` | |
| `asked` = `no` | | everything after it |
| `state` = `none` | `add` | `answer.quote`, `answer.gap` |
| `state` = `missing` or `partial` | `answer.quote`, `answer.gap`, `add` | |
| `state` = `settled` | `answer.quote` | `answer.gap`, `add`, `cover` |
| `can` = `yes` | `add.quote`, `add.what`, 1 to 6 points in `cover` | |
| `can` = `ask` | `add.what`, the question for the team | `add.quote` |
| `can` = `no` | `add.what`, the reason | `add.quote`, `cover` |

## The sheets

UTF-8 with a byte order mark. A cell with several values has `; ` between them. A cell that begins with `=`, `+`, `-` or `@` has an apostrophe in front, so that it does not run as a formula. A number that cannot be worked out is empty, and never 0.

### `threads.csv`, one row for each thread

| Column | What it is |
|---|---|
| `thread`, `community`, `title`, `link` | The id, and what was read |
| `how`, `file` | How the text came, and the files that hold an item of the thread |
| `seen` | The day the person looked |
| `posted`, `posted_precision`, `posted_as_written` | The date of the post |
| `age_min`, `age_max` | Its age in days on the day seen |
| `last_activity`, `quiet_min`, `quiet_max`, `recent` | The last stored date, the days since then, and whether that is recent by this tool's line |
| `comments`, `answers`, `asker_comments`, `our_comments`, `labelled` | Stored comments, and whose they are |
| `comments_said`, `brought`, `not_brought` | How many comments the person saw, and how many of them are missing here. When a post was read more than once, the number of the latest look that has one counts, and on the same day the larger one |
| `closed` | Whether the file says that the thread takes no comments. When a post was read more than once, the latest look that has the line counts, and on the same day `yes` before `no` |
| `own_named`, `own_named_in`, `rivals_named` | Items that hold a watched name |
| `in_listening`, `listening_kinds` | Hints from a listening run |
| `needs_review` | `yes` or `no` |
| `skip`, `asked`, `answer_state`, `can_add` | From the review |
| `stance`, `rules_read` | From the community |
| `group`, `status`, `open_steps`, `next_step` | What comes out of it |
| `new` | In a later run, `yes` or `no` |

The rows follow this order of statuses, each with its fixed `next_step`:

| Status | `next_step` |
|---|---|
| `ready` | A person answers in their own words and says who they work for. |
| `ready, with conditions` | A person answers within what the rules ask, in their own words, and says who they work for. |
| `rules not read` | A person opens the rules of the community and brings them. |
| `ask the team` | Put the noted question to the team. |
| `ask the moderators` | Ask the moderators of the community before anybody answers. |
| `date to check` | Look at the thread again and bring its dates. |
| `nothing to add` | Nothing to do. The company has nothing to add here. |
| `already answered` | Nothing to do. The question is answered. |
| `no open question` | Nothing to do. No question is asked. |
| `rules bar it` | Do not answer here. The rules as read bar it. |
| `not recent` | Nothing to do. The thread is not recent by this tool's line. |
| `closed to comments` | Nothing to do. The file says that the thread takes no comments. |
| `left out` | Nothing to do. It was skipped in the review. |

### `communities.csv`, one row for each community of the set

`community`, `threads`, `put_forward`, `one_step_away`, `not_now`, `rules_read`, `rules_how`, `rules_seen`, `rules_age_days` (today less the day seen), `rules_file`, `rules_link`, `stance`, `why`, `lines` (all quoted lines), `bars`, `limits`, `asks`, `allows` (the lines by what they say), `not_said`, `rules_since_last` (later runs).

### `rules.csv`, one row for each quoted line

`community`, `about`, `says`, `quote` (as stored), `voice` (`writer`, or `note` when the rules came as notes), `rules_seen`, `rules_link`.

### `notes.csv`, the notes for the person who answers

`thread`, `community`, `title`, `status`, `kind`, `text`, `about`, `says`, `source`, `voice`. Only for threads that are put forward or one step away.

| `kind`, in this order | `text` | `source` | `voice` |
|---|---|---|---|
| `question` | The passage that asks | `thread` | `writer` or `note` |
| `need` | What the asker needs | `review` | `agent` |
| `closest answer` | The passage of the closest answer | `thread` | `writer` or `note` |
| `gap` | What is missing, or "No answer is stored." | `review` or `tool` | `agent` or `tool` |
| `we can add` | What the company can add | `review` | `agent` |
| `basis` | The passage of the facts file | its label | `company` |
| `ask the team` | The question for the team | `review` | `agent` |
| `cover` | One point | `review` | `agent` |
| `rule` | One line of the community's rules, with `about` and `says` | `rules` | `writer` or `note` |
| `rules silent` | The topics on which the rules say nothing | `tool` | `tool` |
| `disclose` | One of three fixed lines | `tool` | `tool` |

### `changes.csv`, one row for each thread of either set

`thread`, `community`, `title`, `in_last`, `in_now`, `status_last`, `status_now`, `answers_last`, `answers_now`, `comments_new`, `comments_gone`, `post_text` (`same` or `changed`), `rules`, `changed`.

- `changed` lists what differs: `new thread`, `not brought again`, `status`, `new comments`, `comments gone`, `post text`, `rules`. When it is empty, nothing did.
- `status_last` and `answers_last` come from the earlier `threads.csv`, and are empty when there is none. Then `status` is never named in `changed`.
- `comments_new`, `comments_gone` and `post_text` are filled only for a thread of both sets.

## For other tools

- **`threads.csv`** joins on `thread` with the sheets of `reddit-listening-report`, because both make the id in the same way.
- **`communities.csv`** and **`rules.csv`** join on `community`. A tool that maps communities can take the stance and the lines from them, with `rules_seen` beside them, because rules change.
- **`04_opportunities.json`** holds every table as data. A cell with several values is a list there.

```json
{
  "tool": "reddit-thread-opportunities", "version": "1.0", "today": "2026-12-30", "made": "2026-12-30", "fingerprint": "0f3c9a71be24d865",
  "audience": "Owners of small studios", "ask": [], "notes": "",
  "options": {"own": "Fernbook", "rivals": ["Tidewell"], "recent_days": 30},
  "counts": {"threads": 12, "communities": 3, "communities_with_rules": 2, "facts_files": 1, "put_forward": 4, "one_step_away": 3, "not_now": 5,
             "reviewed": 11, "statuses": {"ready": 1, "ready, with conditions": 3}},
  "cautions": [{"n": 1, "text": "The rules of r/invented_small_gyms were not read (2 threads)."}],
  "what_it_shows": [], "reddit_says": [], "reddit_says_on_answering": [], "outside_reddit": [],
  "hows": ["notes"], "files": [], "rules_files": [], "facts_files": [],
  "threads": [], "communities": [], "rules": [], "answer_notes": [],
  "changes": null, "previous_made": "", "listening": null
}
```

The example is cut short. `statuses` names every status, also with 0. `answer_notes` holds the rows of `notes.csv`. `changes` is `null` without `--previous`, and `listening` without `--listening`.
