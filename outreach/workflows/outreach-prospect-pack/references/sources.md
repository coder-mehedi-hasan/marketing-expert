# Sources

All pages were read on 2026-12-30, once each, unless a line says otherwise. The legal texts are context. Nobody with legal training checked these notes, and the tool makes no finding that a message or a list breaks a rule. Signal S9 cites one definition. They do not tell you whether your message may be sent. That depends on who the recipient is, what the message is for and which country's law applies.

## Unsolicited messages and personal data

### United States: FTC, "CAN-SPAM Act: A Compliance Guide for Business"

`ftc.gov/business-guidance/resources/can-spam-act-compliance-guide-business`, dated August 2023, edited January 2024.

- Scope: all commercial messages, not only bulk email. The guide names no exception for a single message. It makes no exception for email between businesses. A message is commercial when its primary purpose is to advertise or promote a commercial product or service.
- It asks for true header information, a subject line that does not deceive, a sign that the message is an ad, a postal address and a clear way to opt out. An opt-out has to be honored within 10 business days.
- It names harvesting addresses, and generating them by a dictionary attack, among the aggravated violations.
- It does not say: whether consent is needed before a first email, what counts as harvesting, or whether a pitch for a guest article, a link or a partnership is a commercial message.

### European Union: Directive 2002/58/EC, Article 13

`eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:02002L0058-20091219`, the consolidated text of 19 December 2009, which has no legal effect of its own.

- Scope: electronic mail for direct marketing. For subscribers who are natural persons it asks for prior consent, with a narrow exception: details got in a sale, for the seller's own similar products, with a free way to refuse each time.
- For subscribers that are not natural persons it leaves the protection to the member states.
- Marketing email may not hide who sends it, and needs a valid address for a request to stop.
- It does not say: what direct marketing is, how an employee's work address is treated, or what the law of any one country says. No national law was read.

### European Union: Regulation (EU) 2016/679

`eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32016R0679`, the text of 4 May 2016. Only the passages below were read, and later corrections were not looked for.

- Article 4(1): personal data is information relating to an identified or identifiable natural person. A name is one of its examples.
- Recital 14: contact details of a legal person are outside its scope.
- Article 5(1)(c): personal data are to be limited to what the purpose needs.
- Article 6(1)(f) and recital 47: a legitimate interest can be a basis for processing, and it has to be weighed against the interests of the person.
- Article 14: somebody who got personal data from another source than the person has to tell the person certain things, among them the source, at the latest within one month or at the first communication. There are exceptions.
- Article 21(2) to (4): a person can object to processing for direct marketing at any time, and this right has to be brought to the person's attention at the first communication.
- Not read: guidance of any data protection authority on business contacts or work addresses.

This is why the tool masks addresses outside the contact kinds of page and names people only as writers or as the site puts them beside a route. That design is this tool's choice, not a legal reading.

### United Kingdom: Privacy and Electronic Communications (EC Directive) Regulations 2003

`legislation.gov.uk/uksi/2003/2426/regulation/2`, `/regulation/22` and `/regulation/23`.

- Regulation 22 covers unsolicited direct marketing by electronic mail to individual subscribers. It asks for consent given beforehand, with a narrow exception: details got in a sale, for the seller's own similar products, with a free way to refuse each time. Since 2026 there is one for charities too.
- Regulation 23 has no limit to individuals: the sender may not be hidden, and a valid address for a request to stop is needed.
- Regulation 2 says what direct marketing, an individual and a corporate subscriber are.
- They do not say: how a work address with a person's name in it is treated, or what data protection law adds.

### United Kingdom: GOV.UK, "Marketing and advertising: the law", direct marketing

`gov.uk/marketing-advertising-law/direct-marketing`, no date on the page.

- Scope: marketing email to individual customers. It asks for permission, a clear sender and a way to opt out of further email.
- It does not say anything about email to other businesses.

## Links and payment

- **Google Search Central, spam policies, "Link spam"**: `developers.google.com/search/docs/essentials/spam-policies`. It lists buying or selling links for ranking, exchanging goods for links, excessive link exchanges, and paid articles with links that pass ranking credit. Paid links qualified with `rel="nofollow"` or `rel="sponsored"` are no violation. It does not say that a guest post, or asking for a link, is acceptable in itself, and it gives no number that is too many.
- **Google Search Central, qualifying outbound links**, last updated 2025-12-10, read 2026-12-27: links with `sponsored`, `ugc` or `nofollow` will generally not be followed.

## Addresses, feeds and markup

- **RFC 2142**, `rfc-editor.org/rfc/rfc2142.txt`: the mailbox names `info`, `marketing`, `sales` and `support` for business roles. It does not hold `press`, `editor` or `contact`.
- **RFC 6068**, `rfc-editor.org/rfc/rfc6068.txt`: how a `mailto:` link is written, with commas between addresses, fields after a `?` and percent-encoding.
- **RSS 2.0**, `rssboard.org/rss-specification`: `managingEditor`, `webMaster` and an item's `author` hold email addresses. The page does not mention `dc:creator`.
- **RFC 4287 (Atom)**, `rfc-editor.org/rfc/rfc4287.txt`, read in part: a person has one name and may have an email address. An entry's author can come from the feed.
- **schema.org ContactPoint**, `schema.org/ContactPoint`, version 30.1: a contact point has a free text type, an email address and a telephone number.
- **Google Search Central, Article structured data**, `developers.google.com/search/docs/appearance/structured-data/article`: `author`, `datePublished` and `dateModified` for `Article`, `NewsArticle` and `BlogPosting`. No property is required.
- **RFC 9309**, robots.txt, read 2026-12-28: an answer in the 400s means no rules, and a file that cannot be reached means that everything is closed. It does not define `Crawl-delay`.

## Not read

Each of these answered 403 to the reading tool. That is a no to tools, so they were not opened another way, and nothing here rests on them.

- United Kingdom, Information Commissioner's Office: `ico.org.uk`, its pages on business-to-business marketing and on electronic mail marketing.
- Canada, Canadian Radio-television and Telecommunications Commission: `crtc.gc.ca/eng/com500/faq500.htm`, and the Act at `laws-lois.justice.gc.ca/eng/acts/E-1.6/FullText.html`. This tool says nothing about Canadian law.
- Australia, Australian Communications and Media Authority: `acma.gov.au/avoid-sending-spam`. This tool says nothing about Australian law.

Two pages of the European Commission, on data about a company and on legitimate interest, answered 404. They were not read.

If you or a recipient are in one of these places, read the regulator's own page in your browser.

## Not found

- No page read says that a published address may be used for any message.
- No page read says whether a pitch for a guest article, a link, a partnership or press is direct marketing or a commercial message.
- No page read gives a free measure of a site's authority or traffic, so the tool gives none.
- No page read says how old the newest article of an active site may be. The 365 days are this tool's own choice.
- No page read says which pages of a site show how it wants to be contacted. The page kinds, the words that find them and the word lists for a no and for payment are this tool's own choice.
