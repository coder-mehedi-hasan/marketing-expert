# Sources

Every page here was read on 2026-12-30 unless a line says otherwise. The points are in our own words. While this tool was built no API was called, no feed was opened and nothing was signed up for.

A page can change. When a point matters, open the page.

## Podcast Index

**The terms in force**: `https://api.podcastindex.org/tos_v2.0.html`, version 2.0, effective 4 October 2026.

- The API is free for any lawful purpose, commercial use included.
- Barred: a public service that only passes requests on to the API, and systematic crawling to pull bulk podcast or episode data. The API is meant for targeted lookups on demand.
- The key and the secret are confidential. They do not belong in client-side code or in an open-source repository.
- Every request carries a User-Agent that names the application. Default names of libraries are slowed down or blocked.
- Rate limits exist, and no number is published.
- No promise is made on uptime, accuracy or completeness.

An older text of the terms (version 1.1, March 2021, in the repository `github.com/Podcastindex-org/legal`) was stricter on making copies of what the API returns. The sign-up page links to version 2.0. The older text is the reason why this tool calls the run folder a working copy.

**The API documentation**: `https://podcastindex-org.github.io/docs-api/pi_api.json`, version 1.12.1.

- Signing: four headers. The date is Unix seconds. `Authorization` is the SHA-1 hash of the key, the secret and that date joined with nothing between. A 3 minute window is named.
- `/search/byterm` matches the title, the author and the owner of a feed. The documentation does not say that it reads descriptions, and it does not give the order of the results.
- `/search/bytitle` matches the title. `/search/byperson` returns episodes and looks in person tags, the title and the description of an episode, and the owner and author of the feed.
- `/episodes/byfeedid` returns episodes newest first. `/podcasts/byfeedid` returns one feed.
- `dead` marks a feed after a long run of errors without a good pull. `lastGoodHttpStatusTime` is the last pull that was not answered with a 4xx or 5xx status.
- With `fulltext` the texts are not cut to 100 words.
- No endpoint that was read gives listeners, downloads or subscribers.

## The podcast namespace

`https://podcasting2.org/docs/podcast-namespace` and the pages of its tags.

- `podcast:person` names a person in a channel or an item. With no `role` the person is a host, and with no `group` the group is cast. `Guest` is one of the listed roles. Case does not matter.
- `podcast:updateFrequency` with `complete="true"` says that no more episodes are intended.
- `podcast:guid` stays the same when the address of the feed changes.
- `podcast:medium` is `podcast` when the tag is missing.
- The `owner` of `podcast:locked` is an address for proving ownership when a feed moves.

## Apple

`https://help.apple.com/itc/podcasts_connect/#/itcb54353390`, "A Podcaster's Guide to RSS", footer 2025.

- `itunes:complete` with `Yes` says that no more episodes will be posted.
- `itunes:episodeType` is full (the default), trailer or bonus.
- `itunes:author` is the group responsible for the show, and it can name the hosts.
- `link` of the channel is the website of the podcast.
- `itunes:new-feed-url` reports a new address of the feed.
- The guide as read names no owner tag and no owner email.

## RSS 2.0

`https://www.rssboard.org/rss-specification`, version 2.0.11.

- `link` of the channel is the address of the website for the channel.
- `pubDate` of an item is the day it was published, in the RFC 822 form. An item with a future date is foreseen. `guid` identifies an item. The points on items were read on 2026-12-26.
- `managingEditor` is the address of the person responsible for the content, `webMaster` that of the person responsible for technical matters, and `author` of an item that of its author. None is described as a way to propose a guest.

## robots.txt

RFC 9309, the Robots Exclusion Protocol, September 2022. Read on 2026-12-28.

- A crawler obeys the group that names it, else the group `*`.
- When robots.txt answers with a 4xx status, a crawler may access anything. After a server error or no answer it must assume that everything is closed.
- At least five redirects should be followed.
- `crawl-delay` is not defined there. This tool obeys it as its own choice.

## Looked for and not found

- A number for any rate limit of the Podcast Index API, or for a pause between calls.
- How often the index checks an ordinary feed.
- A page that says how to tell from a feed whether a show is open to proposals.
- A tag for a pitch address or a guest application, in RSS, in Apple's guide or in the podcast namespace.
- A public, official figure for the listeners of a show.
- A rule on what counts as an active podcast.
- How many feeds carry a person tag.

So everything this tool says on those points is its own choice, and `method.md` calls it that.

## Other directories

- **Apple's iTunes Search API**: its page says that promotional content may be used only to promote store content. The documented results do not include the address of a feed. Not used.
- **Spotify's Web API**: its terms bar storing its content beyond temporary use, and a show has no feed address. Not used.
- **Listen Notes**: its pages answered 403, so nothing is recorded. Not used.

## A paid service of the same kind

One public product page was read. It says that the service matches topics against a podcast library of its own, reads feeds, drops quiet shows, looks up host and contact emails for its strongest shows, and writes a question for the host and a short opening note. This tool does not look up emails and writes no note. It names a route only where the show publishes one, and it finds shows through a public index.
