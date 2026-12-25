# marketing-expert

Free, open-source marketing skills and workflows for AI agents. Each one packages how an experienced marketer does a job, so an agent can do it the same way every time.

Everything here is free to use, runs on free data sources, and is original work under the MIT license.

The aim is a free tool for every job that paid marketing workflow products do. [ROADMAP.md](ROADMAP.md) is the build list, and [SOURCES.md](SOURCES.md) lists the free data sources and the reading behind the tools.

## What is here

| Area | Built | Mapped |
|---|---|---|
| [Content](content/) | 4 workflows | [2 more planned next](ROADMAP.md#build-order) |
| [YouTube](youtube/) | 5 workflows, 8 skills | [81 needs](youtube/NEEDS.md) |
| [Facebook](facebook/) | Not started | [80 needs](facebook/NEEDS.md) |
| SEO, research, ads, outreach, Reddit, AI visibility | Not started | [26 workflow jobs](ROADMAP.md) |

**Skill**: expert method for one job, such as writing titles or reading a retention curve. A folder with a `SKILL.md` and, where useful, reference notes and a helper script.

**Workflow**: a skill that also collects data. Scripts gather and count, the agent judges, and you get finished files: a report, a sheet and briefs.

## The content pack

| Name | Type | What you get |
|---|---|---|
| [content-blog-audit](content/workflows/content-blog-audit/) | Workflow | Every blog post with its facts, its search traffic and one decision: keep, refresh, expand, retitle, merge or remove |
| [content-refresh-plan](content/workflows/content-refresh-plan/) | Workflow | The pages that lost search clicks or sit just short of the top, what happened to each, one brief per page for the writer, and a week-by-week schedule |
| [content-topic-research-plan](content/workflows/content-topic-research-plan/) | Workflow | What to write next: the questions people ask about your subject, grouped into topics, checked against the pages you already have, with one brief per topic and a schedule |
| [content-gap-analysis](content/workflows/content-gap-analysis/) | Workflow | What rival sites have published that your site has not: their pages grouped into topics, checked against yours, with what only you have, one brief per chosen topic and a schedule |

Content tools are built first. The next two are in the [build order](ROADMAP.md#build-order), and details are in the [content catalog](content/README.md).

## The YouTube pack

| Name | Type | What you get |
|---|---|---|
| [youtube-topic-plan](youtube/workflows/youtube-topic-plan/) | Workflow | The videos worth making next, with a report, a sheet and up to ten briefs |
| [youtube-competitor-channel-audit](youtube/workflows/youtube-competitor-channel-audit/) | Workflow | What works for competing channels, and the moves to make |
| [youtube-outlier-topic-finder](youtube/workflows/youtube-outlier-topic-finder/) | Workflow | Topics that beat the usual result on several small channels |
| [youtube-sponsorship-tracker](youtube/workflows/youtube-sponsorship-tracker/) | Workflow | Which kinds of brands sponsor channels in a niche, with the words that prove it |
| [youtube-caption-audit](youtube/workflows/youtube-caption-audit/) | Workflow | Your videos with no captions, ranked, and a first batch to caption |
| [youtube-channel-strategy-brief](youtube/skills/youtube-channel-strategy-brief/) | Skill | A one-page channel strategy the other skills read |
| [youtube-title-writer](youtube/skills/youtube-title-writer/) | Skill | Ten scored titles and three to test |
| [youtube-thumbnail-brief](youtube/skills/youtube-thumbnail-brief/) | Skill | Three thumbnail concepts a designer can build |
| [youtube-hook-writer](youtube/skills/youtube-hook-writer/) | Skill | Three versions of the first 30 seconds |
| [youtube-script-writer](youtube/skills/youtube-script-writer/) | Skill | A full script with spoken lines and visuals |
| [youtube-seo-pack](youtube/skills/youtube-seo-pack/) | Skill | A complete listing, checked against YouTube's limits |
| [youtube-retention-analysis](youtube/skills/youtube-retention-analysis/) | Skill | Where viewers leave and what to change |
| [youtube-repetition-audit](youtube/skills/youtube-repetition-audit/) | Skill | Where your videos repeat each other, and what to film instead |

Details for each are in the [YouTube catalog](youtube/README.md).

## Install

Each skill and workflow is a self-contained folder. Copy the folders you want into your agent's skills folder.

**Claude Code**, for all your projects:

```bash
git clone https://github.com/coder-mehedi-hasan/marketing-expert.git
```

```bash
mkdir -p ~/.claude/skills && cp -R marketing-expert/content/workflows/* marketing-expert/youtube/skills/* marketing-expert/youtube/workflows/* ~/.claude/skills/
```

For one project only, copy them into that project's `.claude/skills/` folder instead.

**Claude apps**: zip a single folder, such as `youtube-title-writer`, and upload it in the Skills section of the app's settings.

**Other agents**: any agent that reads the `SKILL.md` format can use these folders as they are. For one that does not, give it the `SKILL.md` file as instructions and keep the `scripts/` and `references/` folders beside it.

Then ask in plain words, for example:

- "Audit our blog and tell me which posts to refresh, merge or remove"
- "These posts used to do well. Make a refresh plan with a brief for each one"
- "What should we write next about home composting? We have no keyword tool"
- "What are these three competitors writing about that we are not?"
- "Find video topics for our podcast editing software"
- "Audit these three YouTube channels against ours"
- "Write titles for a video about fixing echo in podcast audio"
- "Which of our videos have no captions?"
- "Who sponsors channels like ours?"

## Requirements

| What | Needed for |
|---|---|
| Python 3.8 or later, standard library only | The helper scripts. Nothing to install with pip. |
| A free YouTube Data API key | The five YouTube workflows. [Setup takes five steps](youtube/workflows/youtube-topic-plan/references/api-key-setup.md). |
| A Search Console export | Optional for the blog audit, to add real clicks and positions: [how to export it](content/workflows/content-blog-audit/references/search-console-export.md). The refresh plan is built on it: [which exports it reads](content/workflows/content-refresh-plan/references/search-console-export.md). |

The four content workflows and the eight YouTube skills need no key and no account. The caption audit and the sponsorship tracker also run from your own spreadsheet, with no key.

Keep your API key in the `YOUTUBE_API_KEY` environment variable. The scripts read it from there and never print or save it. Do not put a key in a file in this repository.

## Tests

Every script has tests that run with no network and no API key:

```bash
./run_tests.sh
```

The YouTube workflows are tested against a stand-in for the YouTube API that returns canned responses in the real API's shape. The site crawler is tested against a stand-in website.

## Principles

1. **Free to run.** Official free APIs, public pages and your own exports. No paid data tools.
2. **Honest about the data.** Each skill says what its numbers can and cannot show. Nothing invents search volumes or estimates a competitor's private metrics.
3. **Scripts count, the agent judges.** Limits, timings and medians are computed by tested code. Fit, relevance and what to do next are judgment.
4. **Original work.** Written from practice, not copied from paid products.
5. **A deliverable every time.** Each run ends in a file someone can act on.

## Contributing

Contributions are welcome, from marketers as well as developers. The full guide is in [CONTRIBUTING.md](CONTRIBUTING.md), and everyone taking part follows the [code of conduct](CODE_OF_CONDUCT.md). In short:

1. Pick an unbuilt item from [ROADMAP.md](ROADMAP.md) or a `NEEDS.md` file, or propose one in an issue.
2. Copy the layout of an existing skill: `SKILL.md`, then `references/` and `scripts/` if they are needed.
3. Start the folder and the `name` with the area, such as `content-`, `youtube-` or `facebook-`.
4. Write the `description` to say what the skill does and when to use it. Agents choose a skill from that text alone.
5. Give every script a test file that runs offline, and run `./run_tests.sh`.
6. Use free data sources only, and keep keys out of the repository.

## License

[MIT](LICENSE). Use it, change it, and share it.
