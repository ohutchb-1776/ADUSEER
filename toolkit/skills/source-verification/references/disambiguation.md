# Disambiguation, version and extraction traps

## Same-name entities
| Trap | Example | Check |
|---|---|---|
| Same-name cities | Portland, ME vs. Portland, OR. Also Manchester NH/UK, Springfield (many), Columbia SC/MO, Kansas City KS/MO, Arlington VA/TX | Domain (`portlandmaine.gov` vs `portland.gov`), state code chapter names (ME "Chapter 14 Land Use Code" vs OR "Title 33"), zone names (ME "RN-1" vs OR "R5/RM1"), ZIP prefix (ME 041xx vs OR 972xx) |
| Same-name counties or towns within a state | Many "Washington County"s; New England "town" vs "village" | Use FIPS codes |
| Same-name programs | "Section 8" (HUD voucher vs. other uses), "LD 2003" (a Maine bill number, not a year) | Name the issuing body |
| Bill numbers reused each session | Maine "LD 1829" exists in several legislatures (130th, 131st, 132nd) | Always record the session (e.g. "132nd Legislature") |
| Agency renames | Maine DECD guidance on LD 2003 vs. later MOCA guidance | Record the publisher and date of each guidance document |

## Law version traps
- **Bill text ≠ chaptered law ≠ codified statute.** Amendments adopted on the floor change the bill, and the chaptered law (e.g. "P.L. 2025, c. 733") is what was enacted. The revisor's codified section folds it into the code, sometimes as one of several "CONFLICT" versions when two laws amended the same section in one session. Cite the codified section and the public law that last amended it.
- **Enacted vs. effective vs. application date.** Non-emergency Maine laws take effect 90 days after adjournment. Individual sections can carry their own application dates, for example different deadlines for council-governed and town-meeting municipalities. Record which date you mean.
- **Local adoption lag.** A state preemption floor can apply even where local code text has not been updated. Local text can also be more permissive than the state floor. Cite both, and state which one governs.
- **Code consolidations.** Municipal codes are republished with a "Record of Amendments" table at the front. Check the latest order number and date against the code's own "effective" date stamp.
- **Informational handouts** (e.g. a permitting office's "basic dimensional table") say "verify official requirements in the ordinance". Treat them as `primary_snippet` until you have checked them against the ordinance.

## Document extraction traps
- **Two-column PDFs** produce interleaved text in plain extraction. Use a column-aware extraction (`pdftotext -layout`, or per-column cropping) and confirm by reading the page image if numbers matter.
- **Tables** lose alignment. Re-check every per-zone value against the column header, because a shifted column silently assigns RN-3's value to RN-4.
- **Footnotes** often carry the exceptions, e.g. "65 ft (b)". Find the footnote.
- **Scanned PDFs** need OCR. OCR digits (5/6/8, 1/7) are unreliable, so verify them visually.

## Data traps
- Wrong vintage (ACS 1-year vs. 5-year; FMR fiscal year vs. calendar year).
- Wrong geography (metro vs. city vs. county; HUD FMR area definitions differ from Census CBSAs).
- Nominal vs. real dollars; monthly vs. annual; gross vs. contract rent.
- Wrong coordinate system: a state with several state-plane zones (e.g. Maine East vs. West) has a same-name trap for CRS codes too. Check the EPSG area of use against the county, prefer the data publisher's native CRS, and check the units (US survey ft vs. m).
