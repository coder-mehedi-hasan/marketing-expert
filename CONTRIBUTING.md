# Contributing

This is a free library of marketing skills and workflows for AI agents. Marketers and developers are both welcome. You do not need to write code to help: several skills are a single `SKILL.md` file.

## Ways to help

1. **Build a mapped need.** [ROADMAP.md](ROADMAP.md) is the build list for every area. YouTube and Facebook also have a detailed map: [YouTube](youtube/NEEDS.md), [Facebook](facebook/NEEDS.md).
2. **Report a bug.** A script fails, a platform limit is out of date, or a skill gives advice that is wrong.
3. **Improve a skill.** Clearer instructions, a better example, a case the skill misses.
4. **Start a new area.** Email, SEO, LinkedIn, TikTok and others are open. Write the `NEEDS.md` map for the area first, then build from it.
5. **Fix the docs.** Typos, unclear steps, broken links.

## Before you start

For anything larger than a small fix, open an issue first and say what you plan to build. This stops two people building the same skill, and lets others comment on the method before you write it.

Small fixes can go straight to a pull request.

## Set up

1. Fork the repository and clone your fork.
2. Create a branch named for the change, for example `youtube-shorts-script-writer`.
3. Run the tests:

```bash
./run_tests.sh
```

You need Python 3.8 or later. There is nothing to install with pip.

## How a skill is laid out

```
youtube/skills/youtube-title-writer/
├── SKILL.md                    required
├── references/                 optional: notes the agent reads when it needs them
│   └── title-patterns.md
└── scripts/                    optional: helper scripts and their tests
    ├── score_titles.py
    └── test_score_titles.py
```

A workflow has the same layout and lives in `<area>/workflows/`. The difference is that a workflow also collects data and ends in several finished files.

`SKILL.md` opens with two fields:

```yaml
---
name: youtube-title-writer
description: What the skill does, then when to use it.
---
```

Agents choose a skill from the `description` alone, so say what the skill produces and list the situations that should trigger it. Keep the body of `SKILL.md` under 500 lines and move long material into `references/`.

Copy an existing skill as your starting point. [youtube-title-writer](youtube/skills/youtube-title-writer/) shows a skill with a script. [youtube-hook-writer](youtube/skills/youtube-hook-writer/) shows one without.

## What every contribution must meet

1. **Free to run.** Official free APIs, public pages and the user's own exports. Nothing that needs a paid data tool.
2. **Original work.** Write the method in your own words, from your own practice. Do not copy text from paid products, courses or other people's skills. Contribute only what you have the right to release under the MIT license.
3. **Honest about the data.** Say what each number can and cannot show. Do not invent search volumes or estimate a competitor's private metrics.
4. **Named for its area.** The folder and the `name` field start with the area, such as `youtube-`, `content-` or `seo-`, and match each other.
5. **Ends in a deliverable.** Each run produces something a person can act on: a brief, a report, a sheet or a checked listing.

## Rules for scripts

- **Standard library only**, Python 3.8 or later. A user must be able to run the script with nothing installed.
- **Every script has tests.** Put a `test_*.py` file beside the script. Tests must pass with no network and no API key. For code that calls an API, test against a stand-in that returns canned responses. [test_topic_plan.py](youtube/workflows/youtube-topic-plan/scripts/test_topic_plan.py) shows how.
- **Scripts count, the agent judges.** Put limits, timings and arithmetic in code. Leave fit, relevance and recommendations to the instructions in `SKILL.md`.
- **Keys stay out of the repository.** Read keys from an environment variable. Never print one, save one to a file or commit one.
- **Shared modules are copied, not imported across folders.** Each tool must work when its folder is installed alone, so a module that several tools need is copied into each one. If you change one copy, make the same change to every copy. `./run_tests.sh` fails when they differ.
  - `ytapi.py`: the YouTube Data API client, in every YouTube workflow that calls the API.
  - `sitecrawl.py` and `test_sitecrawl.py`: the site crawler, in every tool that reads a website.
  - `gscexport.py` and `test_gscexport.py`: the reader for Search Console and analytics exports, in every tool that takes one. It matches columns by keyword, tells two periods apart, and never reads a missing number as zero.
- **Crawl politely.** A tool that fetches pages uses `sitecrawl.py`: one request at a time with a pause, robots.txt obeyed, GET and HEAD only, no forms, no cookies, no login. The default User-Agent names no person or company.
- **Say where a rule comes from.** A limit that a search engine documents is cited with the page and the date it was read, in [SOURCES.md](SOURCES.md). Anything else is called a rule of thumb, in the script and in the report.

## Send a pull request

1. Run `./run_tests.sh` and confirm every suite passes.
2. Add your skill to the area's `README.md` catalog, and note it in the area's `NEEDS.md` if it builds a mapped need.
3. Open the pull request and fill in the checklist.

A maintainer reviews for the five requirements above, then for clarity. Expect questions about the method: the aim is that a skill does the job the way an experienced marketer would.

## License

By contributing, you agree that your contribution is released under the [MIT license](LICENSE).

## Conduct

Everyone taking part is expected to follow the [code of conduct](CODE_OF_CONDUCT.md).
