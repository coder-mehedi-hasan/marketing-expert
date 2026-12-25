# Worked cases: is a sponsor really named?

Four invented cases. The channels, companies and numbers are made up. Each shows a line that is easy to misjudge and how to fill the row.

## 1. A promo code with no sponsor named

**Channel:** Bench & Bracket, woodworking, 38,000 subscribers.

**Description:** "My favourite clamps are from Gripwell. Use code BENCH15 for 15% off: gripwell.example/bench"

It feels like a sponsorship: a brand, a code and a tracked link. But nothing says Gripwell paid for this video. The creator may be an affiliate who earns on each sale, or may have been given a code as a customer.

**What to do.** The script files the line as a weak signal, so there is no row to fill. Leave it there. Do not add a row because the brand looks like a sponsor.

**What would change it.** A line such as "Thanks to Gripwell for sponsoring this video" in the same description. That line is the proof, and it is the one to quote. The code stays a weak signal beside it.

**In the report:** Gripwell can appear under "Channels to look at more closely" as a brand with a code on this channel, described in those words.

## 2. YouTube flags the video, and nobody is named

**Channel:** Slow Kettle, tea and home, 210,000 subscribers.

**Description:** "A quiet morning with a new teapot. Includes paid promotion." The paid-promotion flag is true. The title is "The teapot I use every day", and the thumbnail shows a teapot with a readable logo.

Someone paid. The creator says so and the flag agrees. The logo suggests who, but a logo in a thumbnail is a guess about a contract. The payer might be a shop, an agency or a tea company.

**What to do.** Record no sponsor. The video is listed under "flagged as paid promotion, no sponsor named".

**In the report:** give the number of such videos and say what it means: paid videos exist in this sample beyond those with a named sponsor, so the named share is a low count. A person can watch the video to learn the name, but that finding goes in the text as "seen on camera", not into the counts. Do not say the creator failed to disclose. The disclosure is there.

## 3. A creator promoting their own course

**Channel:** Ledger Lane, bookkeeping for freelancers, 9,200 subscribers.

**Description:** "This video is sponsored by... me! My Clean Books course opens on Monday."

The script finds "sponsored by" and offers a candidate, perhaps with a blank or odd name. The wording is a joke. No outside company paid.

**What to do.**

```json
{"is_sponsor": false, "sponsor": "", "category": "", "note": "own course, not an outside sponsor"}
```

**The harder version.** "This video is sponsored by Clean Books", with no "me". Now the name looks like a company. Check whether it belongs to the creator: the channel's other descriptions often say "my course, Clean Books", and the link may lead to the creator's own site. If it is theirs, mark it `false` and say how you know. If you cannot tell, mark it `true`, because the words do name a sponsor, set the category to `unclear`, and write "may be the creator's own product" in the note. List it under "Open questions".

## 4. One daily channel makes a sponsor type look common

**Sample:** six channels between 100,000 and 999,999 subscribers, 50 videos each.

**Counts:** 48 of 300 videos (16%) name a sponsor. Meal kits lead the sponsor types with 41 videos.

Read alone, that says meal kits own this space. The channel count says otherwise: 40 of the 41 meal kit videos come from Daily Plate, which uploads every day and has one long deal with one brand, Forkful. One other channel named a meal kit once.

**What to do.** The judgments are all correct, so nothing changes in the rows. The script adds a warning, because one channel holds more than half of the group's sponsored videos.

**In the report:** lead with channels. "Meal kits are named by 2 of 6 channels. One of them, Daily Plate, accounts for 40 of the 41 videos, all for the same brand." Then look at the other five channels on their own. Their 8 sponsored videos are few, but they say more about how sponsorship is spread than Daily Plate's 40.

**The wrong conclusion** would be "meal kit brands sponsor 14% of videos at this size, so the audience responds to them". The count shows one company's contract, and nothing about response.
