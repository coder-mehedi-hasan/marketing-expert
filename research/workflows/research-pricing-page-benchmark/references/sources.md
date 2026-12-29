# Sources

What goes in, what each page says, and what no page says. All pages were read on 2026-12-29. They can change, so look again before you quote one.

## What you give the tool

| Input | Option | What it adds |
|---|---|---|
| The own pricing page | `--own` | The findings. Without it the run compares rivals only |
| The rivals' pricing pages | `--rival` | The comparison |
| A second address of a site | `fetch` | The other billing view, or a full comparison page |
| What a browser or a person saw | `look` | Prices that a script draws, or a page that no tool may open |
| An earlier run | `--previous` | The rows are carried over, and changes are listed |

## Price markup

**schema.org** (its footer says version 30.1, 2026-09-16).

- `Offer` has `price`, `priceCurrency`, `priceSpecification` and `priceValidUntil`. The usage notes ask for "." as the decimal point, digits 0 to 9, no currency symbol in the value and no separators. `priceCurrency` is in ISO 4217 format, such as USD.
- `PriceSpecification` adds `minPrice`, `maxPrice`, `valueAddedTaxIncluded`, `validFrom` and `validThrough`.
- `UnitPriceSpecification` adds `billingDuration` (how long the price is billed), `billingIncrement`, `billingStart` (after how much time this price becomes valid), `referenceQuantity`, `unitCode` and `unitText`.
- `AggregateOffer` has `lowPrice`, `highPrice` and `offerCount`.

**Google Search Central.**

- Structured data policies: do not mark up content that the page does not show to the reader. Structured data must be a true representation of the page's content. Finding G8 rests on this.
- Software app markup: `name` and `offers.price` are required, with a rating or a review. A free app has the price 0. A paid app also needs `offers.priceCurrency`. The page says nothing about subscription prices.
- Product snippet: product rich results support only pages that focus on a single product or on variants of one product.

Not found on these pages: a Google feature for a page that lists several subscription plans, and anything on billing periods.

## Rules on showing prices

Context only. The tool makes no finding that says a page breaks a rule, and this is no legal advice.

| Page | What it says | Its scope |
|---|---|---|
| EU, Your Europe, "Pricing and payments" (last checked by its owner on 2026-01-27) | A consumer has to be clearly informed about the total price, including all taxes and additional charges. An extra payment needs the consumer's consent, and a pre-ticked box is no consent. Prices may differ between the country versions of a website. A consumer cannot be charged more only because of nationality or country of residence. For electronically supplied services, such as cloud services or website hosting, a consumer is entitled to the same prices as local buyers | Consumers who buy in the EU. It says nothing about business customers |
| UK, Competition and Markets Authority, "Price transparency" (CMA209, published 2025-11-18, updated 2026-01-07) | Hiding fees, taxes or charges that the customer must pay until later in the purchase is illegal. The total price should normally include unavoidable charges, taxes such as VAT among them. For a rolling monthly contract: the total monthly price. For a contract with a minimum term: the price of the whole term, or the monthly price with the number of months | Its examples are subscriptions, gym memberships and broadband. The landing page and the summary page were read, and not the full guidance of 58 pages. The pages read do not say from which date this applies, or what holds between businesses |
| US, Federal Trade Commission, Rule on Unfair or Deceptive Fees (staff questions and answers, May 2025) | In effect from 2025-05-12. The total price is shown up front. Taxes, shipping and optional extras may be left out of the total | Live-event tickets and short-term lodging, and nothing else. It says nothing about software subscriptions |

## Research

Four abstracts were read on the publisher's pages, all in the Journal of Consumer Research. `method.md` says what each one says and how far it reaches.

- Huber, Payne and Puto (1982), 9(1), 90 to 98.
- Simonson (1989), 16(2), 158 to 174.
- Thomas and Morwitz (2005), 32(1), 54 to 64.
- Scheibehenne, Greifeneder and Todd (2010), 37(3), 409 to 425.

## Currencies

The list of codes is EUR and the 29 currencies of the European Central Bank's euro reference rates: USD, JPY, CZK, DKK, GBP, HUF, PLN, RON, SEK, CHF, ISK, NOK, TRY, AUD, BRL, CAD, CNY, HKD, IDR, ILS, INR, KRW, MXN, MYR, NZD, PHP, SGD, THB, ZAR. Only the list is used, and no rate.

## What a paid benchmark does otherwise

One public product page was read. It says that the product reads each page in a real browser as a visitor from a country the user picks from a list, opens both billing views, works out the annual discount from the two listed prices, never converts a price, and lists plans sold through sales as not published. It does not say how prices in different units are compared, which rules stand behind its moves, or what happens when a page cannot be read.

This tool reads the HTML. The browser part is yours, for one country at a time.

## What no page that was read says

- A number of plans that is right, a place where the highlighted plan must stand, or a size of annual discount that is usual.
- What a change to a pricing page brings.
- Which currency sign stands for which currency. The reading of signs is this tool's choice.

Say "not found" when somebody asks for one of these.

## What the tool cannot see

- **Prices drawn by a script**, until a look is stored.
- **What a country, a login or a test changes.** It is one visitor, in one place, with no cookies. It asks for English pages.
- **Words in pictures and tooltips**, and signs such as a tick in a table that are drawn as an icon.
- **What customers pay**, what a rival earns, and whether a price works.
