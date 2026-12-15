# Lot Check Portland: customer discovery kit (v1.1, builders first)

Everything you need to run the 4-week go/no-go test.

**v1.1 (2026-12-14):** the primary customer is now **ADU builders, modular/prefab dealers and design-build firms**. They buy site pre-checks and permit-ready packets. Homeowners are a secondary track whose main call to action is "get matched with a builder". Realtors are an exploratory track.

**Keep going (GO) if, within about 4 weeks:**
- **3 or more builders commit in writing to pay** us, per pre-check or by subscription. An email reply saying yes is enough; a verbal yes is only a Maybe. **And:**
- **2 or more builders use a sample permit packet on a real job**: an actual bid, estimate or permit application, with a job reference.

**Supporting metrics, not needed for GO:**
- homeowners paying $79;
- homeowners asking for a builder match;
- builder trial signups;
- dead site visits per month;
- prices named.

**Pricing hypotheses to test (not final):**
- $15–$49 per pre-check;
- $99–$299 a month subscription;
- $199–$399 per permit-ready packet.

**Competition to know:** the free Maine ADU Guide "ADU Wizard" (maineaduguide.org; GPCOG, state Housing Opportunity Program funding, built by FutureLot) already answers "might an ADU fit?" with an AI gut-check, rough costs and a draft email to the town. We sell what it doesn't give:
- code-cited rules with confidence;
- the drawn buildable area;
- best use of the whole lot;
- ledge and crane access;
- the permit-ready packet;
- Portland rental rules;
- published accuracy against real permits.

## What's in the kit

| File | What it's for |
|---|---|
| `interview-scripts.md` | **Script A** builders, modular dealers, design-build (25 min, primary): dead-site-visit costs, pre-check and permit-packet value, willingness to pay, written commitment ask. **Script B** homeowners (12 min, secondary): includes "have you used the Maine ADU Guide?" and the builder-match ask. **Script C** realtors (10 min, exploratory): "ADU potential" listing report. |
| `builder-landing-page.html` | One-page builder offer: 5 free pre-checks / waitlist, pricing hypotheses, sample packet preview. Single file, same look as the homeowner page. |
| `landing-page.html` | Homeowner page: the $79 offer plus a waitlist form. Now secondary. |
| `go-no-go-tracker.xlsx` | Every conversation, commitment, packet used and weekly page number. The **Go-No-Go** tab shows GO / NO-GO / In progress automatically, from the builder targets. |
| `screenshots/` | Both pages at desktop (1280px) and iPhone 13 sizes. Homeowner page: `before-*` / `after-*` (layout and contrast fixes), `*-confirmation` (waitlist message). Builder page: `builder-desktop-1280*.png`, `builder-mobile-iphone13*.png`. |

### Using the tracker
- **Blue text** = type here. **Black text** = formulas, don't overwrite. **Yellow fill** = targets and the test deadline.
- The grey row **EX-1** on Homeowners and Builders is an example. Any ID starting with `EX` is left out of every count.
- **Builders tab, new v1.1 columns:**
  - Commitment type (Pre-checks / Subscription / both / Per lead / None);
  - Price per pre-check and Subscription $/mo;
  - Free pre-checks run;
  - Dead site visits per month and Hours per dead visit;
  - Sample permit packet sent? and Used packet on a real job?, plus a job reference;
  - Used Maine ADU Guide?
- Log realtors here too, with Type = Realtor.
- **Homeowners tab, new columns:** Used Maine ADU Guide?, Wants builder match?, Matched to builder.
- **Funnel tab, new columns:** Builder page visitors, Builder trial / waitlist signups, Builder signup rate.
- A builder counts toward the first GO target only when **Willing to pay us? = Yes** and **Commitment type** is Pre-checks, Subscription or both. A per-lead-only yes doesn't count.

## Before launch: fill in the placeholders

**Builder page (`builder-landing-page.html`):** set `const FORM_ENDPOINT = "";` near the bottom to your form service URL. Until you do, trial and waitlist signups are confirmed on screen but **not saved anywhere**. Replace the sample-packet preview image only with a real packet whose address you have permission to show.

**Homeowner page (`landing-page.html`):**

1. **Payment link.** In `landing-page.html`, find the button `id="pay-link"` (search for "Replace href"). Set `href` to your payment link (for example a Stripe Payment Link for $79) **and delete `data-placeholder="true"`**. Until you do, the button only shows "Payments open soon" and takes no money.
2. **`FORM_ENDPOINT`.** Near the bottom of `landing-page.html`, set `const FORM_ENDPOINT = "";` to your form service URL (Formspree, Tally, a Google Apps Script web app, etc.). Until you do, waitlist signups are confirmed on screen but **not saved anywhere**.

Then submit a test signup and make a test payment (and refund it) to confirm both work.

## Running the 4-week test

### Week 0: set up (1–2 days)
1. Fill in both placeholders above and publish the page.
2. Open the tracker. On **Go-No-Go**, set the **Test deadline** (yellow cell) to your real end date, 4 weeks from launch. On **Funnel**, set the week 1 start date.
3. Prepare a sample pre-check report and a sample permit packet (site plan PDF marked "PRELIMINARY — NOT FOR CONSTRUCTION", checklist, reviews triggered, fee estimate) for a real Portland address, on your phone and printed.
4. Copy the commitment email from Script A so you can send it the same day as each call.

### Recruiting (weeks 1–3, ongoing)
- **Builders (aim for 10+ interviews, primary):** use city permit records, Houzz and Maine homebuilder and remodeler association directories, and ask every builder and homeowner for names. Include at least two modular/prefab dealers (for example BrightBuilt in Portland, Backyard ADUs in Brunswick) and two design-build firms. Send each the builder page link after the call.
- **Homeowners (aim for about 8, secondary):** neighborhood Facebook groups and Nextdoor (Deering, Back Cove, North Deering, Riverton, Rosemont, Munjoy Hill, Peaks Island), library branches, senior centers, and homeowners builders mention. Offer a $25 gift card or a free report. Ask whether they've used the Maine ADU Guide.
- **Realtors (3–5, exploratory):** listing agents in Deering, Back Cove, Rosemont and Munjoy Hill.
- Log each person on the Builders or Homeowners tab when you first contact them, with **Date contacted** and **How found**.

### Scheduling
- Book 20-minute calls or coffee; set **Interviewed?** to *Scheduled* with the date.
- Aim for 3–4 builder and 2 homeowner conversations a week. Ask every person for an introduction at the end; that's usually the fastest source of the next interview.

### Logging (same day as every call)
- Follow the script's "Scoring after the call" table. Write the person's exact words in **Best quote**.
- **Builders:** send the commitment email and the 5 free pre-checks the same day. Set **Willing to pay us?** to Yes only when they reply in writing; record the date, **Commitment type** and price. A verbal yes is Maybe; follow up within a week. When a builder names a real Portland job, prepare a sample permit packet for it, set **Sample permit packet sent?** = Yes, and set **Used packet on a real job?** = Yes only after they've used it on that bid, estimate or application.
- **Homeowners:** set **Paid $79?** to Yes only once money has arrived. Log **Used Maine ADU Guide?** and **Wants builder match?**. Pass details to a builder only with explicit consent.
- **Every Friday:** copy the week's numbers for both pages into **Funnel**, then check the **Go-No-Go** tab. If a supporting number lags (few builder interviews, no packets sent, many Maybes), fix that next week.

### When to decide
- **As soon as both targets are met**, the Decision cell reads **GO**. You can stop the test early.
- **On the deadline**, if it still reads In progress, it switches to **NO-GO / rethink**. Don't extend the deadline just to keep going. First read the deal-killers, dead-site-visit numbers and objections: do builders want pre-checks but not at these prices, do they want the packet but not the pre-check (or the reverse), or is the free Maine ADU Guide good enough for them? Decide what to change (price, audience, offer) before running a second round.

## Cautions (from the scripts)
- Charge **flat fees** (per pre-check, per packet, or subscription), **never a percentage** of a job or a sale, and confirm the model with a Maine attorney before charging.
- We don't produce stamped drawings or structural design, and we don't submit permits on anyone's behalf.
- Never give legal or zoning advice in an interview. The City of Portland's Permitting & Inspections office makes the final call.
