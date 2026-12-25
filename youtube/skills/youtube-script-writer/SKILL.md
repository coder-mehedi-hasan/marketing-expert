---
name: youtube-script-writer
description: Writes a complete long-form YouTube video script with a hook, segmented body, re-engagement points, call to action and ending, laid out as what is said and what is shown, with a timed outline, asset list, draft chapters and a fact-check list. Use this whenever someone wants a YouTube script, a video outline, a tutorial, explainer, comparison, case study or product demo written for video, wants a blog post or webinar turned into a video script, or asks for help structuring a video so people keep watching, even if they only say "help me plan this video". For 60-second vertical videos use a Shorts script instead.
---

# YouTube script writer

Write a script a presenter can read aloud and an editor can cut from. Deliver a beat outline, the full script in SAY and SHOW lines, and the supporting lists.

A video script is written for the ear and the eye, not the page. The viewer cannot reread a sentence, and can leave at any second. So the script's structure has one aim: at every point the viewer knows why the next minute is worth their time.

## What to collect

Read `youtube-channel-brief.md` from the working folder if it exists. It gives the viewer, the goal and the viewer action.

Then make sure you have:

1. **Topic and promise.** The title if chosen, or what the viewer will be able to do or know by the end.
2. **Source material.** The facts, steps, examples, product details or the article or webinar being adapted. A script is only as accurate as its inputs.
3. **Format and length.** Tutorial, list, comparison, case study, product demo or explainer, and a target length. If no length is given, let the content decide and say what you chose.
4. **What can be shown.** Presenter on camera, screen recording, product, location, existing footage.
5. **The call to action.** From the brief, or ask.
6. **The next video** to point to at the end. If none exists yet, write the pointer with a `[NEED: next video]` marker.

Ask once for anything missing. If no answer comes, write the script anyway and mark the gaps.

If source material is thin, write the script with clear markers instead of filling gaps with invented detail: `[CHECK: what to confirm]` for a fact you supplied, `[NEED: what is missing]` for something only the user has. Put the marker straight after the sentence it belongs to, so the user sees which sentence is in doubt. The stats script leaves markers out of the word count and reports how many are still open.

## Step 1: choose the format

Each format has a shape that viewers expect. Read `references/formats.md` and follow the beat structure for the chosen format. Mixing formats is fine when deliberate, such as a case study that ends in a short tutorial.

## Step 2: write the beat outline

Outline before drafting. For each segment write one line: what it covers and why the viewer cares. Put the timing next to each.

Order matters:

- **Tutorials**: the order of the task. If an early step is dull but necessary, say what it unlocks.
- **Lists**: a strong item first, the strongest last, the weakest in the middle. Cut items that only pad the number.
- **Arguments and explainers**: each segment should raise the question the next one answers.

If the user is present, show the outline and ask for changes before the full draft. If working unattended, continue and say on the Notes line of the output that the outline was not reviewed.

## Step 3: write the script

### The hook (first 30 seconds)

Four beats: confirm what the title and thumbnail promised, raise the stakes, show proof, preview what is coming and open one loop. Then start. No greeting, no logo, no request to subscribe. If `youtube-hook-writer` has already produced a hook, use it.

### Each segment

Build every segment the same way:

1. **Why this matters**: one line that earns the next minute. If the user gave the step but not the reason, give the widely accepted reason in plain words and mark it `[CHECK]`. Do not attach a number, a study or a product claim to it.
2. **The content**: the step, point or evidence.
3. **The payoff**: the result, shown.
4. **The bridge**: one line that points to what comes next.

The bridge is what keeps viewers through the transition, the point where most leave. "That fixes the echo. But there is a setting that stops it happening at all, and it is next" holds more viewers than "Okay, moving on".

### Keeping attention

- **Change the picture every 20 to 40 seconds**: a cut, a screen recording, a graphic, on-screen text, a new angle. Mark each one with a SHOW line.
- **Re-engage every two to three minutes**: remind the viewer what is still to come, ask a question, or bring in an example or short story. Long stretches of even pacing are where retention sags.
- **Pay off the loop** opened in the hook, late in the video, and say so when you do.

### The call to action

- **One primary call to action**, matching the viewer action in the brief. Several asks compete and none gets done.
- **Place a short mention after the first real value has been delivered**: one sentence, at a moment where it is relevant, for example when the product solves the step just shown. An ask before any value feels unearned.
- **Make the full ask once, after the last payoff** and before the pointer to the next video: what to do, why it helps, where the link is.
- **Put the link in the description**, and in the pinned comment if the channel uses one, and say where it is.

### The ending

- Stop soon after the last payoff. Aim for under 30 seconds from the last payoff to the final word, with the full ask and the pointer to the next video inside that time.
- Point to **one specific next video** and give a reason to watch it. This starts another view on the channel, which matters more to its growth than a long goodbye.
- Do not signal the end before that pointer. Phrases such as "that's it for today" and "thanks for watching" tell viewers to leave, and they do, before the next video is offered.

### Writing for the ear

- Short sentences. One idea each. If a sentence needs a comma to breathe twice, split it.
- "You" and "your". Speak to one person.
- Plain words. Explain any necessary term the first time, with an example.
- Concrete examples over general statements. Numbers the viewer can picture.
- Read it aloud in your head. Anything hard to say gets rewritten.

## Script layout

Use this layout exactly. The stats script reads it.

```markdown
## [0:00] Hook
SAY: Your podcast sounds echoey, and it is costing you listeners.
SHOW: Presenter to camera. Cut to waveform with echo tail.

SAY: Here are three fixes. The last one takes ten seconds.
SHOW: On-screen text: "3 fixes". Quick preview of the final setting.

## [0:30] Fix 1: move the microphone
SAY: ...
SHOW: ...
```

- Each segment starts with `## [m:ss] Segment name`.
- `SAY:` lines hold spoken words only. A `[CHECK: ...]` or `[NEED: ...]` marker after a sentence is the one exception: it is a note to the writer, it is not read aloud and it is not counted.
- `SHOW:` lines describe what is on screen.

## Step 4: check the numbers

Save the whole deliverable as `script.md` (the stats script reads only the segments and ignores the rest) and run the command below. Run it from the user's working folder, so their files stay where they expect them. `SKILL_DIR` in the command stands for the folder that holds this SKILL.md: put the full path in its place and keep the quotes, because folder names often contain spaces.

```bash
python3 "SKILL_DIR/scripts/script_stats.py" script.md
```

It counts spoken words per segment, estimates timing at 150 words a minute (change with `--wpm`), recalculates the timeline, and flags a hook that runs long, stretches without a visual change, and sentences too long to say comfortably. Figures count the way they are said, so "$2,800" is five words. Word counts done by eye are unreliable, so use the script.

Fix what it flags. Then run it once more with `--retime` added: it rewrites the `[m:ss]` in every segment heading of `script.md` to its timeline, so those cannot go stale. Copy the same times into the beat outline, the Length line and the draft chapters. The script prints the chapter list ready to paste. Run `--retime` again after any later edit to the spoken words.

Length guide at 150 words a minute:

| Video length | Spoken words |
|---|---|
| 5 minutes | about 750 |
| 8 minutes | about 1,200 |
| 12 minutes | about 1,800 |

Do not pad to reach a length. A tight six-minute video is better than the same content stretched to ten.

## Output

Deliver one file, `script.md`, with these parts in order:

```markdown
# Script: [title]

- Promise: [what the viewer gets]
- Viewer: [one line]
- Format: [format]. Length: [m:ss] ([words] words at 150 wpm)
- Call to action: [action and where it appears]
- Notes: [what you assumed, and whether the outline was reviewed. "None" if nothing.]

## Beat outline
| Time | Segment | Why the viewer cares |
|---|---|---|

## Script
[Segments in the SAY / SHOW layout]

## Assets to capture
- [Screen recordings, B-roll, graphics, thumbnail photo]

## Draft chapters
0:00 [name]
...

## To verify before filming
- [CHECK] ... (segment name)
- [NEED] ... (segment name)
```

Every marker in the script appears in this list, and every item in this list has a marker in the script.

Draft chapters must start at 0:00, have at least three entries, and be at least 10 seconds apart, or YouTube will not show them.

## Ground rules

- Never invent statistics, quotes, customer names or product capabilities. Mark anything unverified with [CHECK] and anything missing with [NEED], on the line where it is said and again in the list at the end.
- A marker is for everything you added, not only for facts and figures: a technique detail the user did not describe, a reason they did not give, and any first-person line about what the presenter did ("I watered this one yesterday"). The presenter will say these words as their own, so they have to be able to confirm each one.
- Keep the promise. If the material cannot deliver what the title says, flag it and suggest a title the script can honour.
- Write claims the business can stand behind. Avoid guarantees of results.
- When adapting an article or webinar, restructure for video instead of reading the text aloud. Articles put context first. Videos put the payoff first.

## Reference

`references/formats.md`: beat structures for six formats (tutorial, list, comparison, case study, product demo, explainer) with typical lengths and common faults.
