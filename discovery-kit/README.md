# Lot Check Portland: customer discovery kit

Everything you need to run the 4-week go/no-go test.

**Keep going if, within about 4 weeks:**
- **3 or more homeowners pay $79** for a report (money received; refunded orders don't count), and
- **2 or more ADU builders or modular dealers commit in writing** to paying a flat fee per qualified lead (an email reply saying yes is enough; a verbal yes is only a Maybe).

## What's in the kit

| File | What it's for |
|---|---|
| `interview-scripts.md` | Script A (homeowners, 20 min) and Script B (builders, modular dealers, lenders, 20 min), with how to score each call. |
| `landing-page.html` | One-page site: the $79 offer plus a waitlist form. Works as a single file; host it anywhere (for example Netlify Drop or GitHub Pages). |
| `go-no-go-tracker.xlsx` | Where every conversation, payment and weekly page number goes. The **Go-No-Go** tab shows GO / NO-GO / In progress automatically. |
| `screenshots/` | The landing page at desktop (1280px) and iPhone 13 sizes. `before-*` is as received, `after-*` is after the layout and contrast fixes, `*-confirmation` shows the waitlist confirmation message. |

### Using the tracker
- **Blue text** = type here. **Black text** = formulas, don't overwrite. **Yellow fill** = targets and the test deadline.
- The grey row **EX-1** on Homeowners and Builders is an example. Any ID starting with `EX` is left out of every count.
- Dropdowns keep answers consistent (Yes/No/Scheduled, segment, builder type, Yes/Maybe/No).
- The **How to use** tab repeats these rules and defines what counts as paid and as a builder Yes.

## Before launch: fill in two placeholders

1. **Payment link.** In `landing-page.html`, find the button `id="pay-link"` (search for "Replace href"). Set `href` to your payment link (for example a Stripe Payment Link for $79) **and delete `data-placeholder="true"`**. Until you do, the button only shows "Payments open soon" and takes no money.
2. **`FORM_ENDPOINT`.** Near the bottom of `landing-page.html`, set `const FORM_ENDPOINT = "";` to your form service URL (Formspree, Tally, a Google Apps Script web app, etc.). Until you do, waitlist signups are confirmed on screen but **not saved anywhere**.

Then submit a test signup and make a test payment (and refund it) to confirm both work.

## Running the 4-week test

### Week 0: set up (1–2 days)
1. Fill in both placeholders above and publish the page.
2. Open the tracker. On **Go-No-Go**, set the **Test deadline** (yellow cell) to your real end date, 4 weeks from launch. On **Funnel**, set the week 1 start date.
3. Get a printable or on-phone sample report ready to show at the offer step.
4. Draft the one-paragraph builder commitment email from Script B, so you can send it the same day as each call.

### Recruiting (weeks 1–3, ongoing)
- **Homeowners (aim for 15 interviews):** post in neighborhood Facebook groups and Nextdoor (Deering, Back Cove, North Deering, Riverton, Rosemont, Munjoy Hill, Peaks Island); leave flyers at hardware stores, library branches and senior and community centers; ask friends of friends. Offer a $25 gift card or a free report for 20 minutes. Make sure several are downsizers (60+).
- **Builders (aim for 8 interviews):** use city permit records, Houzz and Maine homebuilder association directories, and ask every homeowner which builders they've talked to. Include at least two modular or prefab dealers.
- Log each person on the Homeowners or Builders tab when you first contact them, with **Date contacted** and **How found**.

### Scheduling
- Book 20-minute calls or coffee; set **Interviewed?** to *Scheduled* with the date.
- Aim for 4–6 homeowner and 2–3 builder conversations a week. Ask every person for an introduction at the end; that's usually the fastest source of the next interview.

### Logging (same day as every call)
- Follow the script's "Scoring after the call" table. Write the person's exact words in **Best quote**.
- **Homeowners:** set **Paid $79?** to Yes only once money has arrived, and enter the amount and date. If you refund, set **Refunded?** to Yes. "I'll think about it" is No; put their reason in **Key objection**.
- **Builders:** send the commitment email the same day. Set **Willing to pay us?** to Yes only when they reply in writing, and record the date and price per lead. A verbal yes is Maybe; follow up within a week.
- **Every Friday:** copy the week's visitors, waitlist signups, Pay $79 clicks and paid orders into **Funnel**, then check the **Go-No-Go** tab. If a supporting number lags (few interviews, nobody shown the offer, many Maybes), fix that next week.

### When to decide
- **As soon as both targets are met**, the Decision cell reads **GO**. You can stop the test early.
- **On the deadline**, if it still reads In progress, it switches to **NO-GO / rethink**. Don't extend the deadline just to keep going. First read the objections, deal-killers and need scores: do people want the answer but not at $79, or do they not need it at all? Decide what to change (price, audience, offer) before running a second round.

## Cautions (from the scripts)
- Charge builders **flat fees per lead, never a percentage**, and confirm the model with a Maine attorney before charging.
- Never give legal or zoning advice in an interview. The City of Portland's Permitting & Inspections office makes the final call.
