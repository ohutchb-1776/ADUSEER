# Open questions to confirm (as of 2026-12-14)

Each question is tied to rule ids in `rules/portland-maine-adu-rules.yaml`.
- **City** = Portland Permitting & Inspections, zoning@portlandmaine.gov, (207) 874-8709.
- **MOCA** = Maine Office of Community Affairs, Housing Opportunity Program.

## For the City of Portland (zoning@portlandmaine.gov)

1. **Lot size versus state cap** (`city_zone_min_lot_area_sqft`, `state_lot_size_density_caps`). Since 7/1/2026, does the city apply the 5,000 sq ft cap on minimum lot size from 30-A §4364-A(2-A) (P.L. 2025 c.385) to RN-1 (6,500) and RN-2 (6,000) lots on public water and sewer? Is an amendment pending?
2. **Existing lots in RN-5, RN-6 and B zones** (`city_zone_max_units_per_lot`, `city_zone_permitted_dwelling_types`). These zones do not permit new 1–4 family dwellings. Can an existing legal 1–4 family lot there add units or ADUs, and does the Sec. 6.2.3(B) 4-unit cap apply?
3. **Front setback** (`city_zone_front_setback_ft`). For RN-1 to RN-4, is the required front setback the *lesser* of the base number (20/20/15/5 ft) and the average of the adjacent front yards minus 5 ft?
4. **Setback table details** (`city_zone_rear_setback_principal_ft`, `city_zone_side_setback_principal_ft`).
   - Is an accessory structure of exactly 250 sq ft "small"?
   - Is the Table 7-B island side-setback label "(<250 SF footprint)" on the principal-structure row a typo?
5. **"Between the house and the front lot line"** (`city_adu_no_front_placement`). How is this drawn for corner lots (front = shorter street line), through lots and irregular lots?
6. **Accessory-use cap** (`city_zone_accessory_use_limits`). Does a detached ADU count toward the Sec. 6.6.1(C) cap of 25% of unbuilt lot area?
7. **Separation distance** (`city_adu_separation_from_principal`). Is there a minimum distance between a detached ADU and the house or other buildings, under zoning or building/fire code?
8. **Flood exemption** (`state_adu_flood_exemption_option`). Has the city adopted, or does it plan to adopt, the optional exemption of special flood hazard areas, coastal sand dunes and coastal barriers from the ADU and 3–4 unit mandates?
9. **Shoreland per-unit minimums** (`shoreland_per_unit_lot_area_frontage`). Do DEP Ch. 1000 per-dwelling-unit lot area and shore frontage minimums (e.g., 30,000 sq ft and 150 ft tidal) apply when adding an ADU or second unit in the Shoreland Overlay? Article 11 has no such standard. *(Audit 2026-12-15: the YAML now holds the secondary DEP values with `verification: secondary` and the conflict left open; the city has issued ADU permits on shoreland lots far below them, e.g. 6 Samuel Rd in 2024, which suggests the answer may be "no" for ADUs. 38 M.R.S. §439-A was read in full: no per-unit standard there.)*
10. **Legacy zone codes** (`island_zones`). Does the official zoning layer still contain IR-3 or other legacy codes (e.g., Diamond Cove contract zone)? Which standards apply there?
11. **Impact fees** (`city_impact_fees_residential`). Which fee category applies to an ADU? What are the 2026 inflation-adjusted fees, and what wastewater meter size is typical?
12. **ADU definition and condos** (`city_adu_allowed_lots`). Which definition of "accessory dwelling unit" applies, given none was found in Article 3? Can ADUs be condominiumized separately?
13. **STR on a house plus ADU** (`str_new_adu_cap_exemption`, `str_single_family_rule`). For an owner-occupied single-family house with a new detached ADU, can the ADU be a non-owner-occupied STR under the 5-year cap exclusion? Or does Sec. 6-153(f) block it? Do the building limits apply per building or per lot?
14. **Clean STR text** (`str_building_limits`). Please provide the clean codified Sec. 6-153(g) per-building STR limit table in effect for 2026.
15. **Current fees** (`str_registration_fees`, `rent_registration`). What are the current STR and long-term rental registration fees per unit?
16. **Vouchers** (`rent_exempt_categories`). Is a unit leased to a tenant-based Housing Choice Voucher holder "publicly subsidized" and so exempt from rent-increase limits? Housing Safety Office / Rent Board.
17. **Tenant protections for exempt units** (`rent_tenant_protections`, `rent_exempt_categories`).
    - Do the 90-day notice, security-deposit cap and other Art. XII protections apply to ADUs and owner-occupied 2–4 unit buildings?
    - Does an ADU count toward the "2–4 unit building" size for the owner-occupied exemption?
18. **Multi-family in mixed-use zones** (`city_zone_permitted_dwelling_types`). Please confirm Table 6-C/6-D: multi-family is permitted in all B and TOD zones, and single-family is not permitted in B zones after the 3/16/2026 amendments.

## For MOCA (state housing office)

19. **Which text governs now** (`state_lot_size_density_caps`, `state_min_units_per_lot`). For a council-ordinance city like Portland, which text of §4364-A(1) and (2-A) governs from 7/1/2026 to 6/30/2027: the P.L. 2025 c.385 text or the c.733 replacement? Does c.733 §26 delay all c.733 changes to 7/1/2027?
20. **Growth areas** (`state_lot_size_density_caps`, `state_parking_max_minimum_growth_area`). Which parts of Portland count as a "designated growth area" under Portland's Plan 2030 (2017)? Do the Casco Bay islands count?
21. **Minimum ADU size** (`state_adu_min_size`). Has the Technical Building Codes and Standards Board adopted an ADU minimum size other than 190 sq ft?
22. **Sprinkler wording date** (`state_adu_sprinklers`). When does the c.733 rewording of 25 M.R.S. §2463-B take effect?
23. **MOCA rule status** (`state_adu_required`). What is the status of MOCA's LD 2173 implementing rule (proposed 8/19/2026)? Does it set anything binding on ADU size or setbacks?
