---
name: youtube-hook-writer
description: Writes the first 30 seconds of a YouTube video as three different hooks, each timed line by line with what is said and what is shown, a word count and a check that it delivers what the title and thumbnail promised. Use this whenever someone needs a video intro or opening, asks how to start a video, wants a hook rewritten, says viewers leave in the first seconds or that intro retention is low, or is about to film and has no opening yet. Works for long-form videos. For Shorts, the first two seconds follow the same rules compressed.
---

# YouTube hook writer

Write the opening 30 seconds. Return three hooks of different types, each ready to film, then recommend one.

The opening decides the video's reach. A viewer who clicked is asking one question: "is this what I was promised?" If the answer is not obvious within a few seconds they leave, and a steep early drop tells YouTube the video does not satisfy the people it was shown to. A good hook answers that question fast and gives a reason to stay to the end.

## What to collect

Read `youtube-channel-brief.md` from the working folder if it exists.

Then make sure you have:

1. **The title and thumbnail** (or the planned ones). The hook exists to confirm them.
2. **What the video covers**: script, outline or summary, including the best moment or result.
3. **Proof available**: a result, a demonstration, a number with a source, relevant experience.
4. **Who is on screen** and what can be shown: face, screen recording, product, location.
5. **How long the video is and where viewers will come from** (search, recommendations, Shorts, an email list). Both change the hook: a searcher wants the answer confirmed, and a short video needs a shorter opening.

Ask once for anything missing. If no answer comes, write the hooks anyway and list what you assumed under "Open questions".

If there is no title yet, write hooks against the video's main promise and note that the hook should be rechecked once the title is final.

## The four beats

A strong hook does four things in order. Timings are a guide for a video of five minutes or more. Compress them for shorter videos.

| Beat | Time | Job |
|---|---|---|
| **1. Confirm the click** | 0:00 to 0:05 | Say or show the main thing the title and thumbnail promised: the subject and the result. Use the same words. |
| **2. Raise the stakes** | 0:05 to 0:15 | Why this matters to the viewer now: what it costs to get wrong, or what they gain. |
| **3. Show proof** | within the first 20 seconds | Why believe this. Show the result, the demo or the evidence. Showing beats claiming. |
| **4. Preview and open a loop** | 0:15 to 0:30 | What is coming, and one thing to wait for. Then start. |

Then begin the content. Do not add a logo animation, a welcome, a channel introduction or a request to subscribe here. Each of those delays the thing the viewer came for, and every second of delay costs viewers. Ask for the subscription after delivering value, not before.

## Writing rules

- **First sentence of 12 words or fewer.** It should make sense with no context.
- **About 75 spoken words for 30 seconds: 65 to 85 is fine.** Natural speech runs near 150 words a minute. Count the words: a hook that reads fine on paper often runs 50 seconds aloud.
- **Write figures the way they are said.** "$2,800" is one word on paper and five aloud ("two thousand eight hundred dollars"). Spell figures out in the Says column, so the word count is true and the presenter does not stumble.
- **Echo the title.** The main promise comes in the first 5 seconds (beat 1). Every other important word in the title should be said or shown by 15 seconds. This is the "right place" signal.
- **Speak to one person.** Use "you". Cut "hey guys", "in this video I'm going to" and "before we start".
- **Change the picture often.** Plan a visual change every few seconds: a cut, a zoom, on-screen text, a clip of the result. A static shot through the whole hook feels slow even with good words.
- **Use real proof only.** A statistic needs a source the user can name. Never invent a number, a customer or a result. If the user's own numbers do not agree with each other, do not pick one quietly: use the figure they stated most directly and list the conflict under "Open questions".
- **Open one loop.** Tease one specific thing that arrives later ("the third fix takes ten seconds and almost nobody uses it"). The video must pay it off.

## Hook types

Write three hooks, each a different type. Choose types that fit the material.

| Type | Opens with | Fits |
|---|---|---|
| **Result first** | The end result, shown | Tutorials, builds, case studies |
| **Problem** | The viewer's problem, named precisely | Fix-it and how-to videos |
| **Mistake** | A common error and its cost | Advice and warnings |
| **Contrarian** | A claim that goes against usual advice | Opinion, when you can back it |
| **Cold open** | The most interesting moment of the story | Stories, experiments, vlogs |
| **Demonstration** | The thing happening, live | Products, tools, techniques |
| **Question** | A question the viewer cannot answer yet | Explainers |

For a search-led video, favour Result first, Problem or Demonstration. A searcher wants confirmation that the answer is here, so clarity matters more than intrigue.

## Output

Save as `hooks.md`. Write each hook as a table so the editor sees words and pictures together. The Says column holds only the words to be spoken. Put notes, sources and anything to confirm under the table, where nobody will read them aloud or count them.

```markdown
# Hooks: [video title]

Promise to confirm: [what the title and thumbnail say the viewer will get].
Best moment in the video: [the payoff to tease].

## Hook A: [type]

| Time | Says | Shows |
|---|---|---|
| 0:00 | ... | ... |
| 0:05 | ... | ... |
| 0:12 | ... | ... |
| 0:20 | ... | ... |

- Words: [count]. Estimated time: [seconds] at 150 words a minute.
- Loop opened: [what the viewer is waiting for], paid off at [where in the video].
- Title words confirmed by 0:15: [list].

## Hook B: [type]
...

## Hook C: [type]
...

## Recommendation
Use [X] because [reason tied to the viewer and the traffic source].
Film [Y] as a spare opening if time allows, so the editor can swap it.

## Open questions
- [What you assumed, facts to confirm before filming, numbers that conflict. "None" if nothing.]
```

Count the words for each hook instead of estimating. If a shell is available, save the spoken lines to a file and run `wc -w` on it, since counting by eye is unreliable. `wc -w` counts "$2,800" as one word, which is the reason to spell figures out first.

## Reviewing an existing opening

When the user shares a script or transcript, time the current opening first:

1. At what second does the viewer first get confirmation of the title's promise?
2. How many seconds pass before the content starts?
3. What in the opening could be cut without losing meaning?

State those three findings, then rewrite. Often the best fix is deletion: start the video at the sentence where the content begins and move one line of proof to the front.

## Common failures

- **The slow welcome**: greeting, name, channel description, then the topic at 0:20.
- **The table of contents**: listing every section with no reason to care.
- **The unproven claim**: "this will change everything" with nothing shown.
- **The mismatch**: the title promises one thing and the opening talks about another.
- **The spoiled payoff**: giving the full answer in the first line of a video whose only value was that answer. Confirm the answer exists and show it is worth the watch. For short fix-it videos, giving the answer fast is correct, and the rest of the video earns its time with detail.

## Ground rules

- If the video cannot deliver the title's promise, say so. The fix is a different title or a different video, not a cleverer hook.
- Mark any fact the user must verify with [CHECK].
