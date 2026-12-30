# Sources

What goes in, what each page says, and what no page says. All pages were read on 2026-12-30 unless a line gives another day. They can change, so look again before you quote one.

## What you give the tool

| Input | Option | What it adds |
|---|---|---|
| The rivals, with their sites | `--rival` | The comparison. The site lets the tool read landing pages |
| The user's own name and site | `--own` | The findings on differences |
| What a person or a browser saw | `look` | The ads. Without it there is nothing to count |
| An earlier run | `--previous` | Rows are carried over, and changes are listed |

## Who may open a library

| Statement | Page |
|---|---|
| `Disallow: /` stands in the group for every agent the file does not name, and no group opens `/ads/library`. A notice at the top forbids collecting data by automated means without express written permission | `https://www.facebook.com/robots.txt` |
| Anyone can view and search the Meta Ad Library | `https://www.facebook.com/business/help/2405092116183307` |
| The whole site is closed to every agent the file does not name, and to the named assistants that act for a user. No group has a rule for the ad library. A notice at the top forbids automated access without express permission | `https://www.linkedin.com/robots.txt` |
| The whole host is closed to every agent | `https://library.tiktok.com/robots.txt` |
| There is no robots.txt: the answer is 404 | `https://adstransparency.google.com/robots.txt` |
| Automated access that goes against machine-readable instructions, such as robots.txt, is forbidden | Google Terms of Service, effective 2026-07-30, `https://policies.google.com/terms` |
| The Center may be used to view, search and query ads. It is for your or your organization's information or research purposes only, and no part of it may be sold or monetized. The ads belong to Google's advertising customers | Ads Transparency Center Additional Terms of Service, `https://adstransparency.google.com/terms` |

The terms of Meta, LinkedIn and TikTok were not read. So what they say on saving a page is not known here, and neither is whether LinkedIn's or TikTok's library needs a login.

Google's additional terms say nothing on automated means. That a browser driven by an agent counts as automated is this tool's reading of Meta's notice.

## Meta Ad Library

From "About the Meta Ad Library", `https://www.facebook.com/business/help/2405092116183307`, no date on the page. "Meta Ad Library tools", `https://transparency.meta.com/researchtools/ad-library-tools`, updated 2023-08-24, agrees on active ads, the seven years and the one year.

- It contains all active ads shown across Meta technologies. A Country selector shows the ads from one country.
- **Ads about social issues, elections or politics** are visible whether active or not, and are stored for seven years. The page names more for them: the start date, impressions and the amount spent as ranges, and reach.
- **Ads that deliver to Brazil, the EU and its associated territories, or the United Kingdom** are archived for one year after their last impression. For Brazil this holds for ads created on or after 2026-10-22. The page names the dates an ad ran, the targeting choices and the total reach in those places.
- **For an ordinary active ad outside those places** it names the creative, the copy and the details. It names no date, no spend, no impressions and no result, and it does not say how long the ad stays visible after it stops.
- The creative of age-restricted ads is not shown to people who are underage or not logged in.
- Searches can be downloaded, only when logged in and after agreeing to the terms.

**The API** asks for an access token: `https://developers.facebook.com/docs/graph-api/reference/ads_archive/`. This tool does not use it.

## Google Ads Transparency Center

From the FAQ, `https://adstransparency.google.com/faq`, no date on the page:

- Ads from verified advertisers across Search, Play, Maps, Shopping and YouTube, for one year from the date the ad was last displayed. In Europe, Türkiye and Brazil also ads from unverified advertisers. Where Google supports political advertising, election ads for up to seven years.
- An advertiser may have no page when it has not completed verification or has had no ads served in the last 365 days.
- An ad may be missing because it needs a sign-in for age-restricted content, was taken down for a policy violation, has a format that is not supported yet, was not served in the past 365 days, or is one of many variations of an ad. Information can take 48 to 72 hours to appear.
- Up to 5 common variations of an ad are shown.
- Dates are in Pacific Time.
- Ranges of times shown are published after a delay of 90 days. The ranges of single platforms need not add up to the overall one.
- An ad cannot be clicked to see its landing page.

From the policy page "Ads transparency", `https://support.google.com/adspolicy/answer/13733850`, no date: for ads served in certain countries or regions there is a total number of recipients for each ad.

The two pages do not agree on advertisers that are not verified. The FAQ names them only for Europe, Türkiye and Brazil, and the policy page speaks of all advertisers. So this tool only says that an advertiser may be missing.

## TikTok

From the product page of the Commercial Content API, `https://developers.tiktok.com/products/commercial-content-api/`, and its guide, `https://developers.tiktok.com/doc/commercial-content-api-getting-started` (updated 2026-08-27): the API needs an application and a client key, and in this phase holds data from EU countries only. This tool does not use it. What the website shows was not read.

## LinkedIn

No page of LinkedIn was read, because its robots.txt closes the site to tools. So this tool says nothing about what its ad library shows or how long it keeps an ad, and gives no address. That LinkedIn has one is known here from the page of the paid product below.

## An EU rule on public ad repositories

Context only, and no legal advice. Article 39 of Regulation (EU) 2022/2065, the Digital Services Act, `https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32022R2065`: very large online platforms and very large online search engines that present ads keep a public repository of them, until one year after an ad was shown for the last time. Among other things it holds the content, on whose behalf the ad is shown, who paid, the period and the total number of recipients reached. The article names no spend and no result.

## Tracking parameters

Google's auto-tagging adds `gclid` to the address of a landing page: `https://support.google.com/google-ads/answer/3095550`, read on 2026-12-28. The rest of the list in `method.md` is this tool's own.

## What was not found on any page read

- Spend, cost, clicks, sales or any other result of an ordinary commercial ad.
- Any statement that an ad which has run for a long time performs well.
- A number of ads, a mix of formats, a share of one message or a length of run that is usual or right.
- How long an ordinary ad stays in Meta's library after it stops, outside Brazil, the EU and the United Kingdom.
- What Meta's library shows about the date of an ordinary active ad outside those places.
- The layout or the wording of any library's page. Nothing in this tool depends on one.
- What `library.tiktok.com` shows, and anything official from LinkedIn.
- A free source for search results. So the searches a rival buys ads on are out of reach.

Say "not found" when somebody asks for one of these.

## What a paid teardown does that this one cannot

One public product page was read: `https://marketsplash.com/workflows/competitor-ad-teardown/`. In our own words:

| | The paid product, by its page | This tool |
|---|---|---|
| Who does the looking | The user names the sites and the market. How the libraries are read is not said on the page. It names four outside services, and does not say which supplies what | A person or the agent's browser, one look at a time |
| How many ads | Up to 120 Google search ads a company from the last 30 days, and the 24 newest LinkedIn ads | As many as somebody saves and the agent writes down. How many that is in practice was not measured |
| Google's search results | Read | Not read |
| LinkedIn | Read, with the share of impressions by country for ads read in full | Only what a person saves |
| Landing pages | Up to 15 | Up to 20, only on the advertisers' own sites |
| Meta | Its Ad Library is not named on the page | Through a person |
| Spend, reach, results | None | None, except a figure that a library itself publishes, as shown |

The free version is weaker in three ways, and the user should know it. It needs a person's time for most libraries. It sees only what somebody saved, so a share or a pattern can come from what was saved and not from what runs. And it says nothing on search ads beyond what Google's Center shows.
