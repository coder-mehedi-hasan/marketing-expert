# The register of crawlers

Every row was read on the operator's own page on 2026-12-28. The script holds the same rows, and a test compares the two. When the audit runs more than 180 days after that date, the tool says that the register should be checked again.

- **Purpose.** `search`: the crawler finds pages that an answer or a result can show. `user`: somebody asked for the page. `training`: the pages may be used to train models. `open data`: a public collection.
- **Kind.** `crawler`: pages are fetched under this name, so it can turn up in a log. `control`: a name for robots.txt only. Nothing crawls under it.

| Operator | Name | Purpose | Kind | What the operator says, in our words | Page | Read |
|---|---|---|---|---|---|---|
| OpenAI | `OAI-SearchBot` | search | crawler | Shows sites in ChatGPT's search. A change of robots.txt takes about 24 hours | developers.openai.com/api/docs/bots | 2026-12-28 |
| OpenAI | `ChatGPT-User` | user | crawler | Fetches a page when a user asks. It does not decide what search shows, and robots.txt may not apply | developers.openai.com/api/docs/bots | 2026-12-28 |
| OpenAI | `GPTBot` | training | crawler | What it reads may be used to train OpenAI's models | developers.openai.com/api/docs/bots | 2026-12-28 |
| Anthropic | `Claude-SearchBot` | search | crawler | Blocking it may reduce how visible and how accurate the site is in search answers | support.claude.com/en/articles/8896518 | 2026-12-28 |
| Anthropic | `Claude-User` | user | crawler | Fetches a page when a user asks. Blocking it may reduce visibility in searches a user directs | support.claude.com/en/articles/8896518 | 2026-12-28 |
| Anthropic | `ClaudeBot` | training | crawler | What it collects could go into training | support.claude.com/en/articles/8896518 | 2026-12-28 |
| Perplexity | `PerplexityBot` | search | crawler | Shows and links sites in Perplexity's results. Not for foundation models | docs.perplexity.ai/guides/bots | 2026-12-28 |
| Perplexity | `Perplexity-User` | user | crawler | Fetches a page when a user asks, and generally ignores robots.txt | docs.perplexity.ai/guides/bots | 2026-12-28 |
| Google | `Googlebot` | search | crawler | What it may read can be used by Google Search, with AI Overviews and AI Mode | developers.google.com/search/docs/fundamentals/gen-ai-controls | 2026-12-28 |
| Google | `Google-Extended` | training | control | Covers training, and grounding in Google's AI products outside Search. It has no effect on Search | developers.google.com/search/docs/fundamentals/gen-ai-controls | 2026-12-28 |
| Microsoft | `bingbot` | search | crawler | Bing search, Copilot and grounding rest on this one crawl | bing.com/webmasters/help/webmaster-guidelines-30fba23a | 2026-12-28 |
| Apple | `Applebot` | search | crawler | For Siri, Spotlight and Safari. Its data may also train Apple's models. Follows the rules for Googlebot when it is not named | support.apple.com/en-us/119829 | 2026-12-28 |
| Apple | `Applebot-Extended` | training | control | Disallowing it opts content out of training. The pages can still be in search results | support.apple.com/en-us/119829 | 2026-12-28 |
| Amazon | `Amzn-SearchBot` | search | crawler | For search experiences such as Alexa. Not for training | developer.amazon.com/amazonbot | 2026-12-28 |
| Amazon | `Amzn-User` | user | crawler | Fetches a page when a user asks, and may not follow every directive | developer.amazon.com/amazonbot | 2026-12-28 |
| Amazon | `Amazonbot` | training | crawler | What it reads may be used to train Amazon's models | developer.amazon.com/amazonbot | 2026-12-28 |
| Meta | `Meta-WebIndexer` | search | crawler | Improves AI search results and cites sources | developers.facebook.com/docs/sharing/webmasters/web-crawlers | 2026-12-28 |
| Meta | `Meta-ExternalFetcher` | user | crawler | Fetches single links when a user asks, and may bypass robots.txt | developers.facebook.com/docs/sharing/webmasters/web-crawlers | 2026-12-28 |
| Meta | `Meta-ExternalAgent` | training | crawler | For training AI models, or for indexing content for products | developers.facebook.com/docs/sharing/webmasters/web-crawlers | 2026-12-28 |
| Mistral | `MistralAI-Index` | search | crawler | Indexes for search. Not for training | docs.mistral.ai/robots | 2026-12-28 |
| Mistral | `MistralAI-User` | user | crawler | Fetches a page when a user asks. Its name in robots.txt governs which sites such requests may go to | docs.mistral.ai/robots | 2026-12-28 |
| Mistral | `MistralAI-Training` | training | crawler | Builds training sets. Not for search | docs.mistral.ai/robots | 2026-12-28 |
| DuckDuckGo | `DuckAssistBot` | search | crawler | Crawls in real time for answers that cite their sources. Not for training. A disallow takes effect after 72 hours | DuckDuckGo's help page on DuckAssistBot | 2026-12-28 |
| Common Crawl | `CCBot` | open data | crawler | Builds an open repository of crawl data. The page names no use such as AI training | commoncrawl.org/ccbot | 2026-12-28 |

The address of DuckDuckGo's page was not written down when it was read. Search for the name on its help site.

## Where robots.txt may not hold

Four operators say that a fetch a user asked for may not follow robots.txt: OpenAI for `ChatGPT-User`, Perplexity for `Perplexity-User`, Amazon for `Amzn-User` and Meta for `Meta-ExternalFetcher`. A disallow for these states a wish. Google says that its fetchers for user requests generally ignore robots.txt too. Its page gives them no name for robots.txt, so they have no row here. The tool says so wherever one is disallowed. Anthropic's page says that all its bots honour robots.txt, and Mistral's page says that the name `MistralAI-User` governs which sites such requests may go to.

Perplexity's page recommends allowing `PerplexityBot`. It does not say in so many words that this crawler obeys robots.txt.

## When a crawler is not named

A crawler that no group names follows the `*` group. Two operators say more:

- **Apple.** When robots.txt names Googlebot and not Applebot, Applebot follows the rules for Googlebot. The script applies this.
- **Amazon.** When robots.txt does not name `Amzn-SearchBot` and allows other search bots, it follows the rules given to them. The page does not say which bots, so the script does not apply this and shows the `*` group.

For the two `control` names no page says whether a rule for `*` counts. The access table repeats that where it matters.

## How long a change takes

| Operator | After a change of robots.txt |
|---|---|
| OpenAI | About 24 hours for search |
| Perplexity | Up to 24 hours |
| Meta | Up to 24 hours |
| DuckDuckGo | 72 hours for a disallow |
| Google | Not read for this register. A change of its Search generative AI control generally takes a few days |
| Mistral | Not stated |
| Anthropic, Apple, Amazon, Common Crawl | Nothing was noted when their pages were read |

## The shared training signal

`__usage_ai-training` is not a crawler. A group in robots.txt that names it states a wish about AI training, path by path:

```
User-agent: __usage_ai-training
Disallow: /
Allow: /press-kit/
```

- It comes from an individual Internet-Draft, draft-kelley-aipref-training-preference-signal-01, dated 2026-11-16. The IETF has not endorsed it, and it expires on 2027-05-20.
- A `*` group never counts as this signal. Without a group of its own, no wish is stated.
- Anthropic has begun to read it as of 2026-10-30. A rule that names ClaudeBot counts before it. Microsoft will read it from 2027-02-01. Google plans to in 2027, unless Google-Extended is named. Only Anthropic, Microsoft and Google were found to name it.

## Lists of addresses

A name in a log line can be faked. Bing's page and Common Crawl's page both say so. These operators publish the addresses their crawlers come from. The tool does not check a log against them, because it keeps no address.

| Operator | Lists |
|---|---|
| OpenAI | openai.com/searchbot.json, openai.com/gptbot.json, openai.com/chatgpt-user.json, openai.com/adsbot.json |
| Anthropic | claude.com/crawling/bots.json |
| Perplexity | perplexity.ai/perplexitybot.json, perplexity.ai/perplexity-user.json |
| Mistral | Linked from its page for User and Index. The addresses were not written down |

## Left out

- **Bytespider.** No page of its operator could be read, so nothing is said about it.
- **OAI-AdsBot, FacebookExternalHit, Meta-ExternalAds, GoogleOther, Google-CloudVertexBot.** Their operators describe them for other work: the landing pages of ads, link previews, advertising products, other product teams, and crawls a site owner asked for.
