# Reddit

Tools for what people say on Reddit, from what a person read there and brought as files. No tool here opens Reddit, and no tool here posts, votes or sends a message.

- **1 built**: the listening report, below.
- **Open**: the thread opportunities (`reddit-thread-opportunities`), the subreddit map (`reddit-subreddit-map`) and the AI citation report (`reddit-ai-citation-report`). They are in [ROADMAP.md](../ROADMAP.md#4-reddit).
- **Why no tool here opens Reddit**: Reddit's builder policy asks for its approval before an app reaches Reddit data through its services, and names bots and AI agents as apps. Its rule on breaking the site lists scraping without an authorised agreement among the things that may break it. The Data API is for approved developers, and none of Reddit's developer tools may be used for commercial purposes without its permission. The pages are named under [Where the rules come from](#where-the-rules-come-from).

## Start here

| If you want to | Use |
|---|---|
| Know what people on Reddit struggle with, ask and wish for around your topic | [reddit-listening-report](workflows/reddit-listening-report/) |
| See what is said about your brand and about rivals, with quotes | [reddit-listening-report](workflows/reddit-listening-report/), its findings B1 to B4 and `names.csv` |
| Know which tool people recommend to each other | [reddit-listening-report](workflows/reddit-listening-report/), its findings R1 and R2 |
| Set communities side by side | [reddit-listening-report](workflows/reddit-listening-report/), `communities.csv` |
| See what changed since the last look | [reddit-listening-report](workflows/reddit-listening-report/), with `--previous` |
| Remove a thread that was deleted on Reddit, or every stored text when the work is done | [reddit-listening-report](workflows/reddit-listening-report/), `forget` |
| Know what customers say in reviews | [research-review-mining](../research/workflows/research-review-mining/), in the research pack |

The listening report finds no threads, and it gives no advice on posting. You bring the threads, as notes or as text.

## Workflows

### [reddit-listening-report](workflows/reddit-listening-report/)

Reads the Reddit threads you bring as files and hands over what people struggle with, ask, wish for, praise, fault and recommend, theme by theme, with counts and with quotes that are checked against the stored text.

- **You give**: one or more files with threads, and how each came to be. `notes`: what a person wrote down while reading, in their own words. `pasted`: passages a person copied by hand. `permitted`: text you hold with a permission that you name. Better with your brand, up to five rivals, up to ten topic words, one line on the audience, and the folder of an earlier run.
- **You get**: `reddit-listening.md` with the one thing to do first, `points.csv` with every point and its quote, `themes.csv` with the counts, `names.csv` with what is said about each name, `communities.csv`, `threads.csv`, `items.csv`, `findings.csv`, `moves.csv`, and on a later run `since-last.csv` and `changes.csv`.
- **No tool opens Reddit**: not the script, not a fetch tool, not the agent's browser, and there is no option for it. Reddit's builder policy asks for approval before an app reaches Reddit data through its services, and names bots and AI agents as apps. Its rule on breaking the site lists scraping without an authorised agreement among the things that may break it. The script imports nothing that can send a request.
- **The call on copying is the user's**: whether a person may copy passages by hand for a company's own research is not settled by the pages that were read, and Reddit's User Agreement could not be read. The tool shows what the pages say, asks for the user's reason in their own words, and prints it in every report. Notes in a person's own words are the safest input.
- **Quoted, then checked**: the agent reads each post and comment and writes its points, each with a kind, a theme and a quote. The script looks for every quote in the stored text of that item, as one unbroken passage of 3 to 30 words in the title or in the text, and refuses the file until each one is found. It corrects nothing.
- **Whose words**: a quote from a pasted or permitted file is the writer's. A quote from notes is the note taker's, and every sheet and the report mark it so.
- **Pasted text and its untouched copy**: text that a person copied is split into posts and comments by cutting only. With the untouched copy beside it, the tool looks up every line in that copy, and a changed word is refused. Without the copy the report says that the split was not checked.
- **Names stay out**: lines and columns that name a writer are never stored, and a mention such as `u/name` inside a text is stored as `[user]`. A writer can be marked with a letter that means something only inside one thread. Nothing is counted for a single writer across threads. A name that stands alone inside a text the script cannot see, and the instructions tell the agent to cut it before reading the file.
- **Counts, not a sample**: the threads are picked by hand. A count is a count of the threads that were brought, and every report says so. A share of threads is shown only from 20 coded threads on. There is no sentiment score.
- **Nine findings**: a problem that comes up in three threads and two communities (P1), a question or a wish that comes up in three threads (Q1, W1), your brand or a rival faulted or praised on a theme in two threads (B1 to B4), and a rival or your brand named in advice (R1, R2). Each threshold is the tool's own choice, and each finding says so.
- **Moves**: up to ten, each of the kind `answer`, `fix`, `say`, `ask` or `watch`, tied to the findings and counts behind it. A figure in a move has to come from there. No move tells anybody to post, comment, vote or message on Reddit.
- **A later run**: run it again with the first folder. The coding of every item that is still in the set is carried over, `since-last.csv` counts what is new, gone and to be coded again, and `changes.csv` gives each count last time, now, and among the new threads alone.
- **Forgetting**: `forget --thread` takes one thread out of every file of the run, for a thread that was deleted on Reddit or a writer who asks. `forget --all-text` removes every stored text, the coding and the quotes when the work is done, and keeps the counts. The tool cannot see Reddit, so it cannot know what was deleted there.
- **For other tools**: `04_listening.json` holds every table as data, and `references/deliverables.md` documents each file and column. The thread opportunities tool on the roadmap is meant to read `threads.csv`, `points.csv` and `themes.csv`.
- **Cost**: nothing. No key, no account and no request to any site.
- **What it will not do**: open Reddit, use the Data API, find threads, give a sentiment score, write or rewrite a post, give advice on posting, say whether a quote may be shown in public, or give legal advice.
- **How far it was tested**: on invented threads of three invented communities, given as files, against a key made by hand with 5,818 points on five runs: a first run, a run two months later, the same later run against a folder whose texts were forgotten, a run cut by date and by both caps, and a run after one thread was forgotten. 126 files, commands and filled-in files that were each changed in one place tested the reading and the checks of the last step. A fresh agent then ran it from the instructions alone on seven threads, and an independent reader held 203 statements against the pages that were read. What they found was changed, and the changed instructions were not tried by a fresh agent again. No real thread, no text copied from Reddit and no real export has gone through it.

## What free data can and cannot do here

| This tool has | This tool does not have |
|---|---|
| The threads a person found and brought, as notes or as copied text | Threads found and collected for you. Reddit's builder policy asks for approval before an app reaches Reddit data through its services, and names AI agents as apps |
| Counts over the threads you chose to bring | A sample of Reddit. Nobody picked these threads at random |
| The dates and the communities that stand in your files | Member counts and counts of mentions. Reddit Pro's Trends shows them to an eligible business for the keywords it adds. Its page bars downloading other users' posts and comments and the other information shown there, and this tool takes nothing out of it |
| Themes that the agent names after reading, with every quote checked | A sentiment score, or a fixed list of themes |

A paid listening report finds the threads by itself: its page speaks of up to 1,500 posts judged and up to 100 threads read with up to 100 comments each, and does not say under which terms it reads Reddit. This tool finds nothing. Its coding, its quote check, its counts, its findings and its moves work on the threads you bring.

## Where the rules come from

[SOURCES.md](../SOURCES.md#what-is-documented-about-reddit) lists what Reddit's help pages say on access to its data, commercial use, the Data API, public content and deletion, Reddit Pro, and spam and self-promotion, each with its page and date, and what could not be read. The tool's own [sources.md](workflows/reddit-listening-report/references/sources.md) gives the same route by route, and its [method.md](workflows/reddit-listening-report/references/method.md) lists every refusal, the arithmetic and each choice of the tool.
