# Standard housing data sources

| Topic | Source | Geography | Notes |
|---|---|---|---|
| Median gross rent | ACS B25064; by bedrooms B25031 | place, county, tract (5-yr) | Gross = contract + utilities. Includes old leases, so it lags the market |
| Contract rent | ACS B25058 | | |
| Rent burden | ACS B25070 (gross rent as % of income), B25074 (by income) | | ≥30% = cost-burdened, ≥50% = severe |
| Owner costs | ACS B25091 (owner costs % income), B25077 (median value) | | Values are self-reported |
| Tenure | ACS B25003; tenure by age B25007 | | Aging owners = downsizing pool |
| Vacancy | ACS B25002, B25004 (vacancy status: for rent, seasonal...) | | Seasonal or vacation homes matter in coastal and island areas |
| Age structure | ACS B01001; living alone 65+ B09021 / B11007 | | |
| Units in structure, year built | ACS B25024, B25034 | | |
| FMR / SAFMR | huduser.gov/portal/datasets/fmr.html (also the HUD API with a token) | FMR area; SAFMR by ZIP | 40th percentile of recent-mover gross rents. Fiscal year starts Oct 1 |
| Income limits / AMI | huduser.gov income limits | FMR / HMFA area | "AMI" in local ordinances may mean HUD MFI or a local variant. Check the ordinance |
| CHAS | huduser.gov CHAS | place, county, tract | Cost burden by income band; lags ~4 years |
| Voucher payment standards | Local PHA admin plan or payment standard schedule; state housing finance agency for balance-of-state | PHA | Usually 90–110% of FMR or SAFMR. Includes utility allowance schedules |
| Building permits | Census Building Permits Survey (BPS) | place / county / CBSA | By structure size (1, 2, 3–4, 5+). Local records needed for ADUs |
| Local permits / pipeline | City permit open data, planning board agendas | parcel | ADUs are often not a separate category |
| House prices | FHFA HPI (metro, state, ZIP3/5), registry of deeds, realtor-association monthly reports | | Zillow ZHVI / ZORI are useful but secondary |
| Listings rents | Zillow ZORI, Apartments.com, Rentometer, Craigslist samples | | Secondary. Asking ≠ achieved |
| Mid-term rentals | Furnished Finder, Airbnb 30+ night listings | | Secondary; thin samples |
| Employment / wages | BLS QCEW, LAUS, OEWS | | |
| Population projections | State demographer / state economist | | |

Maine-specific: MaineHousing (state HFA) publishes affordability indexes and balance-of-state payment standards. The Portland Housing Authority publishes the city's payment standards. Portland, ME is in the Portland-South Portland HUD Metro FMR Area. Confirm the exact area name in the HUD table.

APIs: the Census API (`api.census.gov`) needs a free key for volume. The HUD API needs a token, so use request_credential or ask the user.
