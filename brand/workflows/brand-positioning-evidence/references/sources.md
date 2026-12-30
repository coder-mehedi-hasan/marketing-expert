# Sources

What goes in, what each page that was read says, and what no page says. The pages were read on 2026-12-30 and are given in our own words. They can change, so look again before you rely on one. This file is context and no legal advice.

## What you give the tool

| Input | Command | What it adds |
|---|---|---|
| `04_mining.json` or `points.csv` of `research-review-mining` | `add-reviews` | Customer words from reviews |
| `lines.csv` of `research-competitor-teardown` | `add-claims` | What the own pages and rivals' pages say |
| Notes of one conversation, as plain text | `add-notes` | Customer words from interviews, calls, threads and answers |
| A pasted page text, or a draft | `add-page` | Claims that no teardown run holds |
| An earlier run | `prepare --previous` | The coding is carried over, and changes are listed |

The script opens no web page, calls no API and sends no request. What sites say about being read by a tool stands in the `sources.md` of the two neighbours.

## Claims need a basis

**United States, Federal Trade Commission, "FTC Policy Statement Regarding Advertising Substantiation"** (ftc.gov/legal-library/browse/ftc-policy-statement-regarding-advertising-substantiation, dated 23 November 1984, the whole text was read). The page says:

- An advertiser needs a reasonable basis for an objective claim before the claim goes out. This holds for what is stated and for what is implied.
- An advert that states a level of support is expected to have at least that level.
- What is reasonable otherwise depends on factors that the statement lists.

This tool weighs none of those factors. The page names no sample size and no fixed amount of evidence. It does not mention customer testimonials or customer research as support, and names consumer surveys only as a way to show what consumers expect.

So no mark of this tool says that a claim meets or fails that standard. `backed` means that 3 or more sources said it, and the 3 is this tool's own choice.

## Using a customer's words

**United States, Federal Trade Commission, "FTC's Endorsement Guides: What People Are Asking"** (ftc.gov/business-guidance/resources/ftcs-endorsement-guides-what-people-are-asking). About the first three quarters were read as written, the rest only as a summary. In the part as written the page says:

- An endorsement has to reflect the honest opinion and experience of the person who gives it.
- Neither the endorser nor the advertiser may make a claim that would need proof the advertiser does not have.
- When an advert shows an exceptional result, and the advertiser has no proof that people generally get it, the advert has to make clear what is generally expected.
- When a marketer alters a review, the reviewer can ask the marketer to stop.

The part that was read does not say whether a business needs a customer's permission to use the customer's words, and says nothing on shortening them.

For a move that puts a customer's words into copy, this tool's own advice is:

1. Ask the customer for leave. Whether you must is for you to settle with your own rules and your own adviser.
2. Keep the meaning. Do not cut a sentence so that it says more than the customer did.
3. What one customer tells of may not be the result that buyers generally get. Do not write it as if it were.
4. For words from a review, look at the terms of the site too. The `sources.md` of `research-review-mining` says what the terms of some sites hold.

## Notes about people

**European Commission, "Data protection explained"** (commission.europa.eu/law/law-topic/data-protection/data-protection-explained_en, no date printed, the whole text was read). The page says:

- Personal data is any information about an identified or identifiable living person. A name and an email address are among the examples.
- Pseudonymised data stays personal data when it can be used to identify the person again.
- Collecting, storing, consulting and using all count as processing, by machine or by hand.

This tool treats a copy with names replaced as such pseudonymised data.

The page says nothing on notes of interviews with customers, on a business that uses its own notes for research, or on AI services. So this tool does not say what the law asks of you here. Its own choices are: names of a list are replaced in notes, and email addresses and phone numbers in notes and pages without being asked, where the script finds them. Some will be missed. The copies are not for passing on, and the user is told where the notes go before one is read.

## What a paid report does

One public product page of a paid positioning evidence report was read. The product is not named here, as in the other tools of this library. Nothing was bought or downloaded. The page says:

- It costs 9 US dollars a run. Its own estimate of the same work by hand is about 19 hours.
- The user gives addresses of sites. It reads up to six pages of the user's site and of each of up to three rivals by itself, and takes up to 80 claims for each company.
- The buyers' side comes from searches, the questions Google shows and passages from public forums.
- It hands over eight files, among them a report, a sheet of claims and a paper with up to three positioning options.

The page names no reviews, interviews or call notes as input. It does not say how a quote is checked against its page, or how an idea is defined.

The difference: this tool reads no page by itself, has no search data and no forum passages, and writes no positioning options. It works from the customer words the user already has.

## Not found

- A rule or an official page that says how many customers, interviews or quotes make a claim well founded.
- An official page on how many interviews are enough for research of this kind.
- Any official word on whether a business needs a customer's permission to quote the customer's words in its marketing.
- Any official word on giving notes of customer interviews to an AI service.
- A definition of positioning, of a claim or of proof. The words are used in their plain sense.

## Could not be read

- The UK CAP Code. Both addresses tried for the terms of asa.org.uk answered 404, so the code was not opened. Nothing here rests on it.
- The last quarter of the FTC's page on the Endorsement Guides, as written.
- The European Commission's further page on controllers and processors (404).
