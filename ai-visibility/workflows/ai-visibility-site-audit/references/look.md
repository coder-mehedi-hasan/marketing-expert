# The look

The tool reads the HTML the server sends. A look in a browser shows what a visitor gets after the scripts have run. The difference is what a crawler that runs no scripts misses. Without a look, R2 and R4 stay "not checked".

## Which pages first

1. Key pages where R1 failed, or whose R1 names signs that a script builds the page. These matter most.
2. The rest of the key pages, if there is time. A page nobody looked at keeps `null`, and its R2 and R4 stay "not checked".

## Steps

1. Open the key page in a browser tool.
2. Wait until it has loaded and stopped changing.
3. Run the script below on the page as it stands. A shortened script gives numbers that cannot be held against the HTML. It changes nothing and sends no request.
4. Save its whole answer to a file and store it as the look of that page:

   ```bash
   python3 "SKILL_DIR/scripts/ai_site_audit.py" look --out ai-audit-out --page 1 --file look-1.json
   ```

   `--file -` reads the answer from standard input. The command refuses an answer from another page or one with a field missing, replaces an earlier look of that page, changes nothing else in `03_audit.json`, and prints what R2 and R4 will say.

Pasting the answer into `03_audit.json` by hand as the `look` of the page works too, as a text in quotation marks or as an object.

## The script

```js
(() => {
  const clean = (t) => (t || "").replace(/\s+/g, " ").trim();
  const count = (t) => (clean(t).match(/[\p{L}\p{N}]+/gu) || []).length;
  const main = document.querySelector("main, [role=main], article") || document.body;
  const headings = [...document.querySelectorAll("h1, h2, h3")]
    .map((h) => ({ level: Number(h.tagName[1]), text: clean(h.innerText).slice(0, 200) }))
    .filter((h) => h.text)
    .slice(0, 60);
  const types = [];
  const walk = (v) => {
    if (Array.isArray(v)) { v.forEach(walk); return; }
    if (!v || typeof v !== "object") return;
    [].concat(v["@type"] || []).forEach((t) => { if (typeof t === "string" && !types.includes(t)) types.push(t); });
    Object.values(v).forEach(walk);
  };
  let broken = 0;
  document.querySelectorAll('script[type="application/ld+json"]').forEach((s) => {
    try { walk(JSON.parse(s.textContent)); } catch (e) { broken += 1; }
  });
  return JSON.stringify({ url: location.href, title: clean(document.title), words: count(document.body.innerText),
    main_words: count(main.innerText), headings, text_start: clean(main.innerText).slice(0, 200),
    jsonld_types: types.slice(0, 40), jsonld_broken: broken });
})()
```

## What each field is

| Field | What it is |
|---|---|
| `url` | The address the browser ended on. It must be the key page. The scheme, `www.`, a closing slash and the query may differ |
| `title` | The title after the scripts have run |
| `words` | Words a visitor can see on the whole page. R2 compares this with the HTML |
| `main_words` | The same for the main content |
| `headings` | Up to 60 headings of level 1 to 3. R2 names those the HTML does not hold |
| `text_start` | The first 200 characters of the main content, so that you can see it is the right page. No check reads it |
| `jsonld_types` | Types of structured data in the page, up to 40. R4 names those the HTML does not hold |
| `jsonld_broken` | Blocks of structured data that do not parse |

## Reading it

- The browser counts only what is shown. A page whose HTML holds a closed menu can have more words in the HTML than in the look. That is no fault, and only the other direction is judged.
- A cookie banner adds words to the look. When R2 is close to its limit, compare `main_words` and the headings before you call it a fault.
- Text that only the browser shows is still found by a crawler that renders. Google, Bing and Apple say that theirs can. The others do not state it.

## Without a browser tool

Leave `look` as `null`. R2 and R4 stay "not checked", and the summary says so. You can ask the owner to open the page, turn scripts off in the browser and tell you what is missing. That goes into the report in words. It does not go into `look`.
