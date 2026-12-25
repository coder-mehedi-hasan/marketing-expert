# marketing-expert

Free, open-source marketing skills and workflows for AI agents. Each one packages how an experienced marketer does a job, so an agent can do it the same way every time.

Everything here is free to use, runs on free data sources, and is original work under the MIT license.

## What is here

| Area | Built | Mapped |
|---|---|---|
| [YouTube](youtube/) | 2 workflows, 7 skills | [79 needs](youtube/NEEDS.md) |
| [Facebook](facebook/) | Not started | [80 needs](facebook/NEEDS.md) |

**Skill**: expert method for one job, such as writing titles or reading a retention curve. A folder with a `SKILL.md` and, where useful, reference notes and a helper script.

**Workflow**: a skill that also collects data. Scripts gather and count, the agent judges, and you get finished files: a report, a sheet and briefs.

## The YouTube starter pack

| Name | Type | What you get |
|---|---|---|
| [youtube-topic-plan](youtube/workflows/youtube-topic-plan/) | Workflow | The videos worth making next, with a report, a sheet and up to ten briefs |
| [youtube-competitor-channel-audit](youtube/workflows/youtube-competitor-channel-audit/) | Workflow | What works for competing channels, and the moves to make |
| [youtube-channel-strategy-brief](youtube/skills/youtube-channel-strategy-brief/) | Skill | A one-page channel strategy the other skills read |
| [youtube-title-writer](youtube/skills/youtube-title-writer/) | Skill | Ten scored titles and three to test |
| [youtube-thumbnail-brief](youtube/skills/youtube-thumbnail-brief/) | Skill | Three thumbnail concepts a designer can build |
| [youtube-hook-writer](youtube/skills/youtube-hook-writer/) | Skill | Three versions of the first 30 seconds |
| [youtube-script-writer](youtube/skills/youtube-script-writer/) | Skill | A full script with spoken lines and visuals |
| [youtube-seo-pack](youtube/skills/youtube-seo-pack/) | Skill | A complete listing, checked against YouTube's limits |
| [youtube-retention-analysis](youtube/skills/youtube-retention-analysis/) | Skill | Where viewers leave and what to change |

Details for each are in the [YouTube catalog](youtube/README.md).

## Install

Each skill and workflow is a self-contained folder. Copy the folders you want into your agent's skills folder.

**Claude Code**, for all your projects:

```bash
git clone https://github.com/coder-mehedi-hasan/marketing-expert.git
```

```bash
mkdir -p ~/.claude/skills && cp -R marketing-expert/youtube/skills/* marketing-expert/youtube/workflows/* ~/.claude/skills/
```

For one project only, copy them into that project's `.claude/skills/` folder instead.

**Claude apps**: zip a single folder, such as `youtube-title-writer`, and upload it in the Skills section of the app's settings.

**Other agents**: any agent that reads the `SKILL.md` format can use these folders as they are. For one that does not, give it the `SKILL.md` file as instructions and keep the `scripts/` and `references/` folders beside it.

Then ask in plain words, for example:

- "Find video topics for our podcast editing software"
- "Audit these three YouTube channels against ours"
- "Write titles for a video about fixing echo in podcast audio"

## Requirements

| What | Needed for |
|---|---|
| Python 3.8 or later, standard library only | The helper scripts. Nothing to install with pip. |
| A free YouTube Data API key | The two workflows only. [Setup takes five steps](youtube/workflows/youtube-topic-plan/references/api-key-setup.md). |

The seven skills need no key and no account.

Keep your API key in the `YOUTUBE_API_KEY` environment variable. The scripts read it from there and never print or save it. Do not put a key in a file in this repository.

## Tests

Every script has tests that run with no network and no API key:

```bash
./run_tests.sh
```

The two workflows are tested against a stand-in for the YouTube API that returns canned responses in the real API's shape.

## Principles

1. **Free to run.** Official free APIs, public pages and your own exports. No paid data tools.
2. **Honest about the data.** Each skill says what its numbers can and cannot show. Nothing invents search volumes or estimates a competitor's private metrics.
3. **Scripts count, the agent judges.** Limits, timings and medians are computed by tested code. Fit, relevance and what to do next are judgment.
4. **Original work.** Written from practice, not copied from paid products.
5. **A deliverable every time.** Each run ends in a file someone can act on.

## Contributing

Contributions are welcome, from marketers as well as developers. The full guide is in [CONTRIBUTING.md](CONTRIBUTING.md), and everyone taking part follows the [code of conduct](CODE_OF_CONDUCT.md). In short:

1. Pick an unbuilt item from a `NEEDS.md` file, or propose one in an issue.
2. Copy the layout of an existing skill: `SKILL.md`, then `references/` and `scripts/` if they are needed.
3. Start the folder and the `name` with the area, such as `youtube-` or `facebook-`.
4. Write the `description` to say what the skill does and when to use it. Agents choose a skill from that text alone.
5. Give every script a test file that runs offline, and run `./run_tests.sh`.
6. Use free data sources only, and keep keys out of the repository.

## License

[MIT](LICENSE). Use it, change it, and share it.
