# Sources

What goes in, what each page says, and what no page says. The pages on review sites and on review rules were read on 2026-12-30, in our own words here. They can change, so look again before you quote one. No review page, product page or app page of any review site or app store was opened, only robots.txt files, legal pages and help pages. One public product page was read besides, that of the paid report at the end of this file. Addresses stand beside what a page says, as far as they were recorded.

## What you give the tool

| Input | Option | What it adds |
|---|---|---|
| A file of reviews | `read --file` | The set |
| The untouched copy of pasted text | `read --raw` | A check that the lines of the split stand in the copy. `method.md` names its limits |
| An earlier run | `prepare --previous` | The coding is carried over, and changes are listed |

## What the sites say about tools

No site that was read says that a tool may read its review pages. That is why this tool reads files only.

Read on 2026-12-30:

| Site | robots.txt, for a tool with no name of its own | Terms on automated reading |
|---|---|---|
| G2 (g2.com/robots.txt) | Review pages are open. They are closed to a group of named AI crawlers, so an AI agent should not read the first sentence as a yes | Forbidden without written consent |
| Capterra (capterra.com/robots.txt) | No rule names review pages. The file was hard to read, because its lines came run together | Its own terms (capterra.com/legal/terms-of-use/) could not be read. G2's terms say that they cover Capterra |
| TrustRadius | Not read | Not read (trustradius.com/static/terms-of-use refused the reader) |
| Trustpilot (trustpilot.com/robots.txt) | The whole site is closed | Forbidden without express permission, text mining and data mining for any purpose included |
| Yelp (yelp.com/robots.txt) | The whole site is closed | Forbidden unless Yelp expressly permits it |
| Amazon (amazon.com/robots.txt) | Some review paths are closed. Product review pages are not closed by a general rule | Not read |
| Google Maps (google.com/intl/en/help/terms_maps/) | Not read for this tool | Google's Terms of Service bar automated access against robots.txt, and the Maps terms bar bulk downloading |
| Google Play (play.google.com/robots.txt) | The paths that fetch reviews are closed | The Play terms (play.google.com/intl/en_us/about/play-terms/, dated 17 November 2026) do not mention robots. They say that Google's Terms of Service apply as well, and those bar automated access against robots.txt, which closes the paths that fetch reviews. Content is for personal, non-commercial use |
| Apple App Store (apps.apple.com/robots.txt) | App pages are open, `/api/` and `/v1/` are closed | Apple's website terms bar robots, spiders and page scraping. They do not name the host of the App Store |

The addresses of the terms stand in the next list. For this tool the answer is the same for all nine: files only. That is this tool's choice. "Not read" is no permission.

**On copying by hand, and on reuse** (read on 2026-12-30):

- **G2** (legal.g2.com/terms-of-use, last updated 5 November 2026, sections 2, 8 and 9). Apart from what is expressly permitted, nobody may copy or use the site's content without G2's written consent. The wording is not limited to tools. Selling, publishing or commercially exploiting the content is forbidden too, and so is using it to train, test or benchmark a machine-learning model without consent. The reviewer keeps the ownership of a review. The terms give a vendor no right to use reviews in its own marketing. They also cover SoftwareAdvice.com and GetApp.com.
- **Trustpilot** (corporate.trustpilot.com/legal/for-reviewers/terms-of-use-for-consumers/oct-2026, version 8.0, in effect from 1 October 2026, sections 4 and 6 to 8). Collecting content by any means, automated or otherwise, is barred unless the platform provides it or Trustpilot approves it. Text mining and data mining for any purpose need express permission. That can cover this tool too, when it reads Trustpilot reviews that a person copied. Copying or using the platform or its content in ways that are not expressly permitted is barred, and reviews by others are named. The reviewer owns the review.
- **Yelp** (terms.yelp.com/tos/en_us/, effective 1 January 2026, sections 5.3 and 7.2). Content other than one's own may not be reproduced or distributed without authorisation. Users own what they write.
- **Google** (policies.google.com/terms, effective 30 July 2026). A review is named as an example of the user's own content. Another person's content may not be used without permission unless the law allows it.
- **Apple** (apple.com/legal/internet-services/terms/site.html, no date printed). No similar manual process may be used to access, copy or monitor the site either, and no part of it may be copied or republished without written consent. The terms do not name the host of the App Store.

No page names a person who copies a few reviews by hand for research. But the terms of G2, Trustpilot, Yelp and Apple are wide enough to cover one, so show them to the user first. Whether the user copies is then their decision. No page that was read says that this use is allowed.

## Exports and fields

These pages were read on 2026-12-30.

**Google Play Console, reviews export** (help page "Download and export monthly reports", support.google.com/googleplay/android-developer/answer/6135870). One CSV file for each app and month, named `reviews_[package_name]_YYYYMM.csv`, for account users with access. Its 16 columns: `Package Name`, `App Version Code`, `App Version Name`, `Reviewer Language`, `Device`, `Review Submit Date and Time`, `Review Submit Millis Since Epoch`, `Review Last Update Date and Time`, `Review Last Update Millis Since Epoch`, `Star Rating`, `Review Title`, `Review Text`, `Developer Reply Date and Time`, `Developer Reply Millis Since Epoch`, `Developer Reply Text`, `Review Link`. The title and the text are optional, so a row can hold stars and no words. A tip on the page says that the files must be converted from UTF-16 before they go into another Google product. The page does not state the encoding of the reviews file outright, so the tool looks at the bytes.

**Google Business Profile API, the Review resource** (developers.google.com/my-business/reference/rest/v4/accounts.locations.reviews). Its fields: `name`, `reviewId`, `reviewer` (with `profilePhotoUrl`, `displayName`, `isAnonymous`), `starRating` (`STAR_RATING_UNSPECIFIED`, `ONE` to `FIVE`), `comment`, `createTime`, `updateTime`, `reviewReply`, `reviewMediaItems`, `reviewReplyUrl`. The tool calls no API. It can read a JSON file that the owner got from one by themselves.

**App Store Connect** (help page "View ratings and reviews", under developer.apple.com/help/app-store-connect/). It names no download in the web interface, and links to an API. Part of it was read only as a summary.

## Personal data

European Commission, "Data protection explained" (commission.europa.eu/law/law-topic/data-protection/data-protection-explained_en, no date printed, read on 2026-12-30): personal data is any information about an identified or identifiable living person. A name and surname, a home address and an email address are among its examples. The tool's choice to store no column of names or addresses, and to refuse a quote with an email address or a phone number, rests on this. The page does not say whether the text of a review is personal data in a given case, and the tool does not decide it.

## Rules on fake and altered reviews

Context only, read on 2026-12-30. The tool makes no finding that says anybody breaks a rule, and this is no legal advice.

| Page | What it says |
|---|---|
| US, Federal Trade Commission, questions and answers on the Consumer Reviews and Testimonials Rule (ftc.gov/business-guidance/resources/consumer-reviews-testimonials-rule-questions-answers) | In effect from 21 October 2024. A business can be liable when it writes or creates fake reviews, or buys reviews that it knew or should have known were false. Something may be given for a review unless a particular sentiment is required. A review by an insider needs a clear disclosure. The answers are not binding. Part of the page was read only as a summary |
| UK, Competition and Markets Authority, "Fake reviews" (CMA208, published 4 April 2025) | For any trader that publishes consumer reviews. Banned are fake reviews, reviews with a concealed incentive, and false or misleading review information. The landing page and the short guide were read, and not the guidance of 29 pages |
| EU, Your Europe, "Unfair commercial practices" (under europa.eu/youreurope/business/) | The page says nothing on reviews. Part of it was read only as a summary |

Not found in what was read: anything on shortening or editing the text of a review.

## The statistics

NIST/SEMATECH e-Handbook of Statistical Methods (itl.nist.gov/div898/handbook, sections 7.2.4.1 and 7.3.3, read on 2026-12-28): Fisher's exact test for two proportions from small samples, and the hypergeometric probability of one 2 by 2 table with fixed margins. Its three example tables, with the probabilities 0.26515, 0.04419 and 0.00126, test the code. The test assumes two independent random samples.

Not in these sections: which tables are added up for a two-sided result, which is this tool's own choice, and the 5% level, which is a convention. No source is named for it.

## What a paid report does otherwise

One public product page was read, on 2026-12-30. It names three review sites as its sources and takes up to 110 public reviews for each product, of the last two years. It does not say how it gets them. It says that points rest on passages quoted word for word, and that a rival's strength is listed only when the gap passes a standard statistical test. It names neither the test nor the line. It says that reviews which a site labels as incentivised or invited are marked. It does not say how a quote is checked, or how themes are kept consistent.

This tool's script collects nothing: it reads files. A file may still come from a page that another tool saved, with `--how page`, and the report then says so. If a file has a column on incentives, keep it with `--keep`.

## What no page that was read says

- That a tool may read the review pages of a site.
- That there is a plain export of a business's own reviews at G2, Capterra, TrustRadius, Trustpilot, Yelp, Amazon, Google Business Profile or the App Store. There may be one. Ask the user to look in their account.
- How many reviews are enough, how many themes a set should have, or how long a quote may be. The tool's limits are its own choices.
- How a difference between two sets of reviews is to be tested.
- Whether a company may quote a review of a rival in its own marketing, beyond the terms above. Those of G2, Trustpilot, Yelp and Apple bar copying, publishing or reuse without consent or permission, and Google's ask for permission unless the law allows it.
- Who writes reviews. No study was read. That reviewers are not a sample of all customers is plain reasoning: nobody is drawn at random.

Say "not found" when somebody asks for one of these. The one on quoting a rival is the exception: there, say what the terms above bar.
