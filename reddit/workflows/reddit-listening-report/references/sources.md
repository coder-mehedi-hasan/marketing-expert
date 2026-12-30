# Sources

What Reddit's own help pages say, route by route, what they do not say, and what was not read. In our own words. The pages were read on 2026-12-30. The date beside each page is the one the page itself shows as its last update. Pages change, so look again before you quote one.

Only help articles on `support.reddithelp.com` were read. No thread, community or search page of Reddit was opened, by any tool, and no API was called. This is no legal advice.

Short addresses below, such as `42728983564564-Responsible-Builder-Policy`, stand for `https://support.reddithelp.com/hc/en-us/articles/` followed by that text.

## The table of routes

Show this to the user before any text is copied. The first two columns are what the pages say. The third is this tool's choice.

| Route | What Reddit's pages say | In this tool |
|---|---|---|
| A program reads Reddit's pages | Scraping without an authorised agreement, and collecting data without permission, are listed as things that may break Reddit Rule 8. On 2026-12-25 the robots.txt of `www.reddit.com` closed the whole site to every agent | No |
| An AI agent opens Reddit in its browser | Rule 8 covers all users and entities that reach or use Reddit's services, and names AI agents. The Responsible Builder Policy covers developers, moderators, researchers and apps, names AI agents as apps, and asks for approval before reaching Reddit data through Reddit's services | No. A person looks |
| The Data API with the user's own credentials | For approved developers. None of the developer tools may be used for commercial purposes without Reddit's permission, and any use by or for a business counts as commercial | No. A user who holds Reddit's written approval brings their own file, as `permitted` |
| Reddit for Researchers | For researchers at accredited universities, for non-commercial research. Some others may be approved in rare cases | No |
| Reddit Pro, Reddit's own free tools for businesses | The Trends part shows where a keyword is discussed. It is for internal use. Nobody may download other users' posts and comments from it, by hand or by tool | A person may look there. This tool takes nothing out of it, by its own choice |
| A person reads public Reddit | Most of Reddit is public and can be read without an account | Yes |
| A person writes notes in their own words | No page that was read speaks against it | Yes, as `notes`. The safest input |
| A person copies passages by hand for a company's own research | **Not settled by the pages that were read.** See the next section | The user's call, as `pasted`, with their words in `--allowed-by` |
| Showing Reddit content in public | Reddit names its Embeds as the way to cite a post or a comment in a publication. The page on Reddit Pro's Trends says not to use other users' posts or comments without their permission | A question this tool does not answer. Quotes stay inside the company |
| Private, quarantined and adult communities | Left out of Reddit Pro. Reddit says it does not license posts from private or quarantined ones | They stay out |

## On copying by hand

Three sentences pull in different directions, and none of them settles it:

- The Responsible Builder Policy bars accessing or collecting Reddit data without permission "by any means (whether automated or otherwise)". The sentence stands under a heading on commercialisation and AI training, and its wording is wide. The page does not say whether a person who copies a passage by hand is meant.
- The Public Content Policy says that Reddit content may be used for non-commercial uses such as learning and community. It asks people with commercial purposes to talk to Reddit.
- The page on the Developer Platform counts any use by a business, or on behalf of one, as commercial. It speaks of Reddit's developer tools and services.

The User Agreement may say more. It was not read. So the tool says neither that copying by hand is allowed nor that it is forbidden. It shows this, asks for the user's decision, and prints it in the report.

## Access to data

| Page | Updated | What it says |
|---|---|---|
| `42728983564564-Responsible-Builder-Policy` | 2026-12-16 | Covers developers, moderators, researchers and apps, and names AI agents as apps. They must ask for access and get explicit approval before reaching any Reddit data through Reddit's services. Nobody may hide how or why they reach the data. Commercial use needs explicit written approval first. Barred for everybody: selling or sharing the data without approval, training AI models with it, generating outputs from it as a substitute for going to Reddit, inferring sensitive traits of users, and trying to re-identify users |
| `14945211791892-Developer-Platform-Accessing-Reddit-Data` | 2026-05-28 | None of the developer tools and services may be used commercially without Reddit's permission first. Using Reddit data to power or improve a product or service commercially needs permission and a contract. Content on Reddit may not be an input for model training without explicit consent |
| `16160319875092-Reddit-Data-API-Wiki` | 2026-05-11 | Technical guidance. The page says that the Developer Terms and the Data API Terms hold the rules, and neither was read. A client must use a registered OAuth token. Its users have to remove content that was deleted on Reddit, also when it was made anonymous, and are strongly advised to delete stored user content routinely within 48 hours |
| `360043512931-Don-t-break-the-site` (Rule 8) | 2026-10-06 | Covers all users and entities, and names bots and AI agents. Lists, as things that may break the rule, scraping without an authorised agreement, collecting data without permission, and apps that go on showing deleted content |

## Public content, licences and deletion

- **Public Content Policy** (`26410290525844-Public-Content-Policy`, updated 2026-10-06). Public content is posts, comments, user names, profiles, karma scores and related metadata that anybody can see. Reddit licenses it, among others to companies that help brands watch trends about their brands. A licensee may not go on using content that a user deleted, and may not profile single people.
- **On licensees and deleted data** (`26417433892756`, updated 2026-10-06). A licensee with commercial access must stop using or showing content when its user deletes it.
- **Deleted accounts** (`360043047932`, updated 2025-12-15). The profile and the user name go. Posts and comments stay without the name, unless the user deleted them before.

These duties are written for users of the API and for licensees. Rule 8 also lists apps that go on using or showing deleted content, and researchers in Reddit's program must delete their data when a project ends. Nothing was found, on the pages that were read, on a person who holds a passage copied by hand. The tool cannot see Reddit, so it cannot know what was deleted. Its own choice is to keep copies only as long as the work needs them, and to offer `forget`.

## Reddit Pro

- **What it is** (`24368510335892-What-is-Reddit-Pro`, updated 2026-03-30). Free tools for businesses and organisations. In beta, for eligible businesses, in the English-speaking countries where Reddit operates.
- **Signing up** (`24368958859668-Sign-up-for-Reddit-Pro`, updated 2026-10-02). It needs a Reddit account and a profile that states the business. The user does that, never the agent. The page asks businesses to be open about the brand, not to unmask users, not to build profiles of single users, not to punish anybody for saying something negative, and not to offer anything for saying something positive.
- **Trends** (`47619216411284-Reddit-Pro-Feature-Trends`, updated 2026-10-05). A business adds keywords and sees the posts and comments that mention them, the communities that talk about them, and a summary written by AI. English conversations only at present. The page says that it does not hold all relevant content. Information from it may not be published without Reddit's consent.

Whether notes in a person's own words about what Trends shows count as information from Reddit Pro is not said. This tool takes nothing from it: a person may use it to find threads, and then reads the threads on Reddit.

## Showing a quote in public

- **Embeds** (`360043033532`, updated 2026-03-27). For a writer who wants to cite Reddit content, an embed gives it with attribution and a link, and says when the content was edited or deleted. The terms of Embeds were not read.
- The page on Trends, above: no use of other users' posts or comments without their permission.

## AI

Reddit's pages bar content on Reddit as an input for model training without its explicit consent. Whether an AI assistant may read text that a person copied by hand is not said on any page that was read.

## What the pages that were read do not say

- Whether a person may copy passages by hand for a company's own research, or how much.
- How long a quote may be.
- What non-commercial use is, beyond examples of commercial use.
- Whether a user name is personal data under a law.
- How Reddit shows the date of a post, or what a community's name may hold. The forms that the tool accepts are its own choice.
- How many threads are enough, or how many themes a set should have. Every number in this tool is its own choice.

## What was not read

The User Agreement, the Data API Terms, the Developer Terms, the full text of the Reddit Rules and the terms of Embeds stand on `redditinc.com`, which did not open for the tools of that session. The Privacy Policy stands on `www.reddit.com`. Nothing was fetched there on 2026-12-30. Its robots.txt was read on 2026-12-25, for another tool.

What follows: the tool takes the strictest reading of what was read. No program on Reddit, no agent on Reddit, no API, and a plain word to the user about copying by hand. A user who needs certainty reads the User Agreement, asks Reddit, or asks someone qualified.

## The paid report this tool stands in for

One public product page was read on 2026-12-30: `marketsplash.com/workflows/reddit-listening-report/`. It is listed at 29 dollars a run.

- The page says that it judges up to 1,500 posts for relevance and reads up to 100 threads with up to 100 comments each. The user names a category, and may name a brand, competitors, a period and an audience.
- It speaks of themes with counts, sentiment towards each brand, each brand's share of threads, and quotes that it calls verified, with links.
- It names Reddit under "APIs". It does not say under which terms it reads Reddit, how a quote is verified, how a theme is defined, whether user names are kept, or what happens to content that is deleted later.

Where this tool is weaker: the paid report finds and reads the threads itself. Here a person finds them and brings them.

## Personal data

European Commission, "Data protection explained" (`commission.europa.eu/law/law-topic/data-protection/data-protection-explained_en`), as recorded on 2026-12-30 for `research-review-mining` and not read again: personal data is any information about an identified or identifiable living person. Data that can still be traced back to a person stays personal data.

No Reddit page that was read applies this to user names. The tool's own choice is to store no user name, to let a letter stand for a writer inside one thread only, and to count nothing for a single writer across threads.
