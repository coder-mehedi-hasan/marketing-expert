# Worked cases

Three invented cases. The channels, titles and numbers are made up. Each one shows a place where the counts point one way and the right answer needs a second look.

## Case 1: near-identical titles, different questions

**Channel:** Loam & Ladder, a two-person gardening channel.

| Video | Title | Opening of the description |
|---|---|---|
| A | How to water tomato plants | You have just planted them out and the leaves are drooping by noon |
| B | How to water your tomato plants | Going away for two weeks in August? Three ways to keep them alive |

The titles alone score 1.0: after stopwords, both come down to "water tomato plant". The descriptions share almost nothing, so titles and descriptions together score only 0.23. The script uses the higher figure, so the pair is grouped and you have to judge it. The gap between the two figures is the hint to read the descriptions.

**The judgment.** Write the question behind each. A answers "how much water does a new plant need?" B answers "how do I keep plants alive while I am away?" A viewer of A would still need B. This is not a repeat, so `same_promise` is `false`.

**What to recommend.** The content is fine, but the titles hide the difference. Retitle B so it says what it is for, such as "Keep tomatoes watered while you are on holiday". Do not list the pair under videos that promise the same answer. Mention it in the summary as a labelling problem.

**The lesson.** A high score means shared words. Compare the questions.

## Case 2: a weekly series with a good frame and one worn-out demonstration

**Channel:** Pocket Ledger, one presenter explaining bookkeeping to freelancers in a Friday series. Ten transcripts were read.

The script finds two house lines:

| Passage | Transcripts | Position | Words |
|---|---|---|---|
| "It is Friday, the kettle is on, and this is ten minutes with your books so Monday feels lighter ..." | 10 of 10 | start | 22 |
| "Open a blank sheet, put the date in the first column, the client in the second, and the amount ..." | 7 of 10 | middle | 140 |

The script gives both the same label, because both are common.

**The judgment.** The first is a signature. It takes about eight seconds, tells regular viewers where they are, and says what the show is for. Keep it. The second is a lesson. A viewer who has followed the series has built that sheet seven times, and each time it delays the thing the episode is about.

**What to recommend.** Choose the episode that explains the sheet best and make it the reference. In later episodes, open with the sheet already filled in and say in one line where to learn how to build it. The minute saved goes to the week's own subject. An idea for the next shoot: start from a sheet with a mistake in it and find the mistake, which teaches something the seven demonstrations never did.

**The lesson.** "House line" is a count. Position and content decide whether it is a frame or a lesson. Familiar framing is good, and the same demonstration every week is not.

## Case 3: a remake that should stay

**Channel:** Northlight Darkroom, a film photography school.

| Video | Title | Published | Words shared, without house lines |
|---|---|---|---|
| A | Develop black and white film at home | 2021 | 31% |
| B | Develop black and white film at home (new chemicals) | 2025 | 28% |

Same question, same order of steps, and nearly a third of the words in common. It looks like the clearest repeat on the channel.

**The judgment.** Read what changed before writing it up. In B the presenter says that the developer used in A is no longer sold, and gives new times and temperatures. The shared passages are the safety instructions and how to load the tank, which have not changed. Someone who follows A today cannot buy what it asks for. The remake was deliberate and useful.

**What to recommend.** Record it as the same promise in `02_judgments.json`, with a note that it is a planned remake, because the count should be true. In the report, put it under videos that promise the same answer with "Keep both". Then fix the path between them: a pinned comment and a first line in A's description that send viewers to B. If the user did not mention the remake, ask, and put it under "Open questions" until they confirm.

**The lesson.** A repeat is a problem when the second video gives the viewer nothing the first did not. New facts, a corrected mistake or a discontinued product are all good reasons to answer a question again.
