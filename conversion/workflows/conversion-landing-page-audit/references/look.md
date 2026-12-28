# The look

The HTML gives the order of a page. It does not say what is drawn on the first screen, whether something covers it, or how big a button is. A look in a browser does. Any browser tool that can set the size of the window and run a script on the page will do.

## Steps

1. Open the page at **phone size**. Set the size by hand, about 390 by 844. Use the tool's phone mode if it has one, not only a narrow window, because a phone treats a page that was not built for it differently.
2. Load it fresh, and do not scroll or click. A banner that you close would be missing from the look.
3. Wait until the page has stopped changing, then run the script below.
4. Take a screenshot and read it. The script lists what is there. It cannot say that a picture hides the headline or that pale text cannot be read. What you saw goes into `--note`.
5. Store the script's whole answer, unchanged, with the `look` command:

   ```bash
   python3 "SKILL_DIR/scripts/landing_audit.py" look --out page-audit-out --page 1 --file phone.json --note "The cookie banner covers the lower third"
   ```

   `--file -` reads the answer from standard input. The command tells the phone from the computer by the width, refuses a look that `finalize` would refuse, and replaces an earlier look of the same device.
6. Do the same at **computer size**, 1366 by 768. Set this by hand too. A browser pane's "desktop" setting can be narrower than 1000 pixels, and such a look is refused: read `width` in the answer.

The answers stand in `03_audit.json` in this form, and pasting them there by hand works too:

```json
"looks": [
  {"device": "phone", "look": { }, "note": "The cookie banner covers the lower third"},
  {"device": "computer", "look": { }, "note": ""}
]
```

The script reads the page and changes nothing. It sends no request.

## The script

```js
(() => {
  const vv = window.visualViewport, root = document.documentElement;
  const w = Math.round(vv ? vv.width : root.clientWidth), h = Math.round(vv ? vv.height : root.clientHeight);
  const scale = vv ? Math.round(vv.scale * 100) / 100 : 1;
  const shown = (el) => {
    const s = getComputedStyle(el);
    if (s.display === "none" || s.visibility === "hidden" || Number(s.opacity) === 0) return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  };
  const clean = (t) => (t || "").replace(/\s+/g, " ").trim();
  const box = (r) => ({ top_px: Math.round(r.top + window.scrollY), left_px: Math.round(r.left + window.scrollX),
                        width_px: Math.round(r.width), height_px: Math.round(r.height) });
  const LOOK_TEXT_MAX = 2500;  // characters; a rule of thumb, a first screen seldom holds more than 300 words
  const covers = [...document.querySelectorAll("body *")]
    .filter((el) => getComputedStyle(el).position === "fixed" && !(Number(getComputedStyle(el).zIndex) < 0) && shown(el))
    .map((el) => {
      const r = el.getBoundingClientRect();
      const width = Math.max(0, Math.min(r.right, w) - Math.max(r.left, 0));
      const height = Math.max(0, Math.min(r.bottom, h) - Math.max(r.top, 0));
      return { el, r, share: Math.round((width * height) / (w * h) * 100) / 100 };
    })
    .filter((c) => c.share >= 0.1);
  const lies_under = (node, r) => {
    const x = (r.left + r.right) / 2, y = (r.top + r.bottom) / 2;
    const over = covers.filter((c) => !c.el.contains(node) && x >= c.r.left && x <= c.r.right && y >= c.r.top && y <= c.r.bottom);
    if (!over.length) return false;
    const top = document.elementFromPoint(x, y);  // what is drawn there on top; nothing when the point is off the screen
    return top ? over.some((c) => c.el.contains(top)) : !covers.some((c) => c.el.contains(node));
  };
  const cut = (t) => t.length <= LOOK_TEXT_MAX ? t : t.slice(0, LOOK_TEXT_MAX + 1).replace(/\s+\S*$/, "").slice(0, LOOK_TEXT_MAX);
  const lines = [], under = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n = walker.nextNode(); n; n = walker.nextNode()) {
    const el = n.parentElement, text = clean(n.textContent);
    if (!text || !el || /^(SCRIPT|STYLE|NOSCRIPT|TEMPLATE)$/.test(el.tagName)) continue;
    let up = el, visible = true;
    while (up && up !== document.documentElement) { if (!shown(up)) { visible = false; break; } up = up.parentElement; }
    if (!visible) continue;
    const range = document.createRange();
    range.selectNodeContents(n);
    const r = range.getBoundingClientRect();
    if (r.bottom > 0 && r.top < h && r.right > 0 && r.left < w) (lies_under(n, r) ? under : lines).push(text);
  }
  const actions = [...document.querySelectorAll("a[href], button, input[type=submit], input[type=button], [role=button]")]
    .filter(shown)
    .map((el) => ({ text: clean(el.innerText || el.value || el.getAttribute("aria-label")), ...box(el.getBoundingClientRect()) }))
    .filter((a) => a.text)
    .slice(0, 80);
  const covering = covers.map((c) => ({ text: clean(c.el.innerText).slice(0, 120), share: c.share, ...box(c.r) }));
  const seen = lines.join("\n"), covered = under.join("\n");
  return JSON.stringify({ width: w, height: h, scale, scroll_y: Math.round(window.scrollY),
    page_width: root.scrollWidth, first_screen_text: cut(seen), covered_text: cut(covered),
    ...(Math.max(seen.length, covered.length) > LOOK_TEXT_MAX ? { text_cut: true } : {}), actions, covering });
})()
```

## What each field is

| Field | What it is |
|---|---|
| `width`, `height` | What the visitor sees at first, in the page's own pixels |
| `scale` | 1 when the page is shown at full size. Below 1 the phone shows the page shrunk |
| `scroll_y` | How far the page was scrolled. It must be 0 |
| `page_width` | How wide the whole page is. More than `width` means that it scrolls sideways |
| `first_screen_text` | The text drawn on the first screen, one piece in each line, 2,500 characters at most (a rule of thumb: a first screen seldom holds more than 300 words) |
| `covered_text` | Text that would stand on the first screen but lies under one of the elements in `covering`, with the same limit. The words of the covering element itself are in `first_screen_text` |
| `text_cut` | `true` when one of the two texts was longer than the limit and was cut. Otherwise it is left out |
| `actions` | Links and buttons with text, 80 at most, with their place and size in the page's own pixels |
| `covering` | Elements fixed to the screen that take a tenth of it or more. `share` is the part of the screen they take. A layer placed behind the page (a negative `z-index`) is left out |

`covered_text` and `text_cut` are newer than the other fields. An answer without them is still accepted.

**When text counts as covered.** The middle of the line lies inside the covering element, and the browser says that this element is what is drawn there on top.

**Why `scale` is there.** A page without a viewport tag is laid out for a wide screen, and the phone shrinks it to fit. Such a look comes back about 980 wide at a scale near 0.38. The script takes the size from `visualViewport`, because on a phone `innerWidth` reports the width of the page when the page is wider than the screen.

**The shown width** of a look is `width` times `scale`, rounded: about 375 for a phone in both cases. `finalize` takes a look as a phone up to a shown width of 480, and as a computer from 1000. A look of the wrong size is refused.

## What the looks decide

| Check | From the look |
|---|---|
| J1, J2, J3 | A quote for a `pass` must stand in `first_screen_text` of one of the looks. One that stands only in `covered_text` is refused, because the visitor does not see it |
| A2 | The main action must start above the end of the first screen on each device, and must not lie under something fixed |
| A8 | The main action on the phone, `width_px` and `height_px` times `scale`, against 24 by 24 |
| R12 | On the phone: fails when `page_width` is more than 1 pixel above `width`, or when `scale` is below 0.99 |
| J12 | You judge it, with `covering` and the screenshot. Without a look it can only be `not_checked`. A `pass` needs no quote |

Lines of the first screen that are not in the HTML come up as a caution. A script adds them, so the rest of the reading is incomplete. Save the rendered page and measure again with `--html`.

## What a look cannot show

- A pop-up that opens later, or when the visitor is about to leave.
- What visitors from another country or with cookies already set are shown.
- A cover that is not fixed to the screen. `covering` lists fixed elements only, so read the screenshot.
- Whether the text has enough contrast. The tool does not check this.

## Without a browser tool

Leave `looks` empty. The report then says that the first screen is an estimate, and A8, R12 and J12 stay "not checked". Asking the user for a screenshot from their phone helps you judge, but it is not a look: do not fill in the fields by eye.
