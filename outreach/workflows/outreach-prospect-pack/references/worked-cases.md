# Worked cases

Four invented cases. The sites, people and companies do not exist.

## 1. A site that takes guest articles and refuses links

The user sells head lamps and wants a guest article. Fernway's contributor page says "We publish guest articles on trail running" on line 3 and "We do not accept link requests" on line 5.

- Rows: a route `editors@fernway.test` from the `[mailto]` line, `for` `guest-article`, because the page is of the kind `contribute`. L1 in `accepts`, L2 in `refuses`.
- Verdict: `pitch`, resting on L1 and L2. The no is about links, the user wants an article, and the site sets no limit on who may send one. Had line 3 said "from working guides", the verdict would be `hold`, with the question in `ask` whether the user is one. Without L2 in `rests_on` it is refused.
- What to tell the user: offer an article, and do not ask for a link in the same message. That second half is a reading of line 5, so it goes into the section `caution` and rests on L2.

## 2. A form, a wall and no address

Birch Weekly has a contact form. Its page "Contribute" leads to a sign-in page.

- The tool stores nothing of the sign-in page. The state is `behind a sign-in`. Signals S2 (forms only) and S10 (a page the tool may not read) fire.
- The user says that they have an account and could paste the page. The answer is no for this tool: it keeps to public pages. The user can read it for themselves.
- Verdict: `hold`. Why: the terms for contributors are behind a sign-in. The pack says so below the routes, with the address of the page. The first step is for the user: read them, then decide.

## 3. An address that seems obvious

Cedar Notes names Dana Hale as the writer of three articles on the subject. No page gives an address for that person. Another page shows `info@cedar.test`.

- It is tempting to write `dana.hale@cedar.test`. `finalize` refuses it wherever it stands, in a route, a first step or a note, because the tool never builds an address.
- Rows: W1 with the pieces A1 to A3, and a route with `info@cedar.test`, `for` `general`.
- Verdict: `pitch` through the general address, with the first step "Ask for the message to be passed to the writer of the piece on hill training". The pack names an article, so the request is easy to place.

## 4. A price for a post

Dale Outdoors has a page "Advertise" with the line "Sponsored posts from EUR 200". The user's goal is a link.

- Signal S5 fires. It says what Google's spam policies list as link spam, and which `rel` values make a paid link no violation. It does not say that this deal is one or the other.
- Row: L1 in `asks`, with the words of the line. A text that said "about 250 euros" would be refused, because 250 stands in nothing behind it.
- Verdict: `hold`. Why: the site offers paid posts, and nothing read says how it marks the links in them. The question goes under "Open questions": would the link carry `rel="sponsored"`, and does the user still want it then?
