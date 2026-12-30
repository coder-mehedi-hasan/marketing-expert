# Brand

Tools for what a brand says about itself, and for what stands behind it.

- **1 built**: the positioning evidence report, below.
- The reference catalog has 25 brand skills. A `NEEDS.md` for this area, written from marketers' real needs, is still to come.

## Start here

| If you want to | Use |
|---|---|
| Know which of your claims have customers' words behind them | [brand-positioning-evidence](workflows/brand-positioning-evidence/) |
| Find what customers praise that no page of yours says | [brand-positioning-evidence](workflows/brand-positioning-evidence/), its finding P4 |
| See a claim of yours that customers fault | [brand-positioning-evidence](workflows/brand-positioning-evidence/), its finding P5 |
| Know where a rival claims the same thing, and what its own customers say about that | [brand-positioning-evidence](workflows/brand-positioning-evidence/), its findings R1, R2 and R3 |
| Check a positioning draft against your interview notes before it is published | [brand-positioning-evidence](workflows/brand-positioning-evidence/), with `add-page --how draft` |
| Work with interview and call notes without names going into a report | [brand-positioning-evidence](workflows/brand-positioning-evidence/), with a list of names |
| See which marks changed since last time | [brand-positioning-evidence](workflows/brand-positioning-evidence/), with `--previous` |
| Sort your reviews first | [research-review-mining](../research/workflows/research-review-mining/), in the research pack |
| Read your own pages and rivals' pages first | [research-competitor-teardown](../research/workflows/research-competitor-teardown/), in the research pack |

The positioning evidence report reads no page and collects no review. The two research tools do that, and it takes their files.

## Workflows

### [brand-positioning-evidence](workflows/brand-positioning-evidence/)

Sets what customers say in their own words beside what your pages and rivals' pages claim, and shows which claims have customer words behind them.

- **You give**: the name of your product and of up to five rivals. For the customer side: `04_mining.json` of a review mining run, and notes of interviews, sales calls, support threads and survey answers, one conversation in one text file. For the claim side: `lines.csv` of a competitor teardown run, a page text that a person pasted, or a draft. Better with a list of names to keep out, one line on who buys, and the folder of an earlier run. Notes and one pasted page or draft are enough for a run.
- **You get**: `positioning-evidence.md` with the one thing to do first, `evidence.csv` with one row a theme, `rivals.csv`, `claims.csv`, `voices.csv`, `sources.csv`, `findings.csv`, `moves.csv`, and on a later run `since-last.csv` and `changes.csv`.
- **Files only**: the script opens no web page, calls no API and sends no request, and it has no option that does. Who may read a rival's page or a review site, and how, is the subject of the two research tools.
- **Quoted, then checked**: the agent names up to 20 themes, gives each claim line its themes, and writes the points of each note: for, against or asks for it, each with a theme and a quote. The script looks for every customer quote in the stored copy of its note, as one unbroken passage of 3 to 40 words or a shorter passage as a whole, and for every quote of a pasted page on its line. It refuses the file until each one is found, and it corrects nothing.
- **Your side's words are not the customer's**: you name the speakers of a transcript. A passage of the interviewer or the salesperson cannot be quoted as customer words. When a line begins with a label that nobody named, the report says so.
- **Own words and reported words**: a transcript, an email or a typed answer holds the customer's own words. What a salesperson wrote down after a call is somebody's account. Both are counted, in separate columns, and a reported note counts in no mark and in no finding.
- **Names stay out**: names of a list you give are replaced in the stored copies of the notes, and email addresses and phone numbers in notes and pages, where the script finds them. The source of a quote is a label such as `interview-2`, never a file name. A name that nobody listed stays, no name is looked for in a pasted page or a draft, and the tool says which notes were read without a list. The last step refuses a field of the agent, and a quote, that holds a listed name.
- **Where the notes go**: the script sends nothing. The agent that reads the notes is a service that somebody runs, so the tool tells the user this before the first note is opened and leaves the decision to them. It does not say what a law asks here, because no page that was read says so for this case.
- **Six marks**: `backed` when you claim a theme and 3 or more sources say it in their own words, `thin` with 1 or 2, `no customer words` with none, and three marks for themes that no page of yours claims. The 3 is the tool's own line. One official US page that was read asks for a reasonable basis before an objective claim is made, and names no number of customers. No mark says that a claim meets that standard.
- **Ten findings**: five on your own claims (P1 to P5), four on rivals (R1 to R4) and one on what customers ask for (W1). Each gives its counts.
- **Counts and no shares**: every count is a number of sources out of the number that was read, such as 3 of 19. There is no percentage, and no sentence about how many customers think something. The tool does not know how the people were chosen and treats them as no random sample.
- **Moves**: up to ten, each of the kind `say`, `prove`, `fix`, `answer` or `ask`, tied to the findings, points and claim lines behind it. A figure in a move has to come from there, and a passage in quotation marks has to be a stored quote.
- **A line that speaks to a program**: wording in a note, a review or a page that is aimed at an AI is marked and named among the cautions. The instructions tell the agent never to follow it and to tell the user.
- **A later run**: run it again with the first folder. Themes, sorted claim lines and the points of unchanged notes are carried over and checked again, `since-last.csv` says which sources are new, changed or gone, and `changes.csv` gives each theme's mark and counts last time and now.
- **For other tools**: `04_evidence.json` holds every table as data, and `references/deliverables.md` documents each file and column.
- **Cost**: nothing. No key, no account and no request to any site.
- **What it will not do**: read a web page, collect a review, interview anybody, give a share of customers or a score, write a positioning statement, say that a claim is true or allowed, or say whether a customer's words may be used in an advert.
- **How far it was tested**: on invented reviews, notes and page lines of four invented products, against a key made by hand with 2,210 points: 848 on a first run, 603 on a run two months later, 425 on a run from the review sheet with a pasted page, and 334 on a run with two notes and a draft. The planted reviews went through the real review mining tool first. 102 filled-in files that were each changed in one place tested the checks of the last step, and 44 changed commands tested the reading. A fresh agent then ran it from the instructions alone, and an independent reader held 62 outside statements against the pages that were read. What they found was changed, and the changed instructions were not tried by a second fresh agent. Not tested: a real transcript of an interview or a call, a real run of the competitor teardown, notes in another language than English, more than 9 notes in one run, and Python 3.8 itself.

## What free data can and cannot do here

| This tool has | This tool does not have |
|---|---|
| The customer words you already have: your reviews as coded by the review mining report, and your notes of interviews, calls, support threads and surveys | Customer words collected for you. The tool interviews nobody and reads no review site |
| What your pages and rivals' pages say, from a teardown run or from a page that a person pasted | What buyers search for and how often |
| Counts of the sources you brought, with what they are out of | How many of your customers think something. The tool does not know how the people were chosen |
| A check that every quote stands word for word in its note or on its page line | A check that a claim is true, or that it meets a legal standard |

A paid positioning evidence report works from another side. Its product page says that it reads the sites by itself and takes the buyers' side from searches, the questions Google shows and passages from public forums, and that it writes up to three positioning options. This tool has none of that. It works from the words of customers that you already have, which that page does not name as input, and it checks every quote against the stored text.

## Where the rules come from

[SOURCES.md](../SOURCES.md#what-is-documented-about-claims-customer-words-and-notes-about-people) lists what the pages that were read say about a basis for a claim, about using a customer's words and about notes that name people. The tool's own [method.md](workflows/brand-positioning-evidence/references/method.md) lists every refusal, every count and each choice of the tool.
