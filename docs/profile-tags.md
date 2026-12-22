# Profile tags added for the full legal texts

The tags in `schemas/system-profile.schema.json` drive which controls, provisions and articles
apply to a system. Most are self-explanatory (`chatbot`, `credit`, `children`). The tags below
were added so that statute triggers can be expressed without a reviewer decision on every
review. Set them with `aigov set <system> --tag T` (or in the app's Settings). A tag that is
missing makes the articles that need it **not applicable**, so record them carefully.

| Tag | Set it when | Used by (examples) |
|---|---|---|
| `consumer-reporting-agency` | The organisation assembles or evaluates consumer credit or other information to furnish consumer reports to third parties. | FCRA 1681e, 1681g, 1681i (US) |
| `uses-consumer-reports` | The organisation obtains or uses consumer reports or credit scores from a credit reference agency for decisions about individuals. | FCRA 1681b, 1681m (US); CCA s. 157 (UK); Privacy Act Part IIIA (AU) |
| `furnishes-credit-data` | The organisation regularly reports information about its customers to credit bureaus. | FCRA 1681s-2 (US) |
| `telephone-outreach` | The system places calls, voice messages or text messages (SMS, MMS) to people, including AI or prerecorded voices. Narrower than `outbound-communications`. | TCPA 227, 47 CFR 64.1200 (US); PECR regs. 19–21 (UK) |
| `recruitment` | The system screens, ranks, interviews or selects job candidates, or writes or targets job postings. Narrower than `employment`. | NYC LL144; Ontario ESA s. 8.4; Title VII, ADA, ADEA hiring rules (US) |
| `employee-monitoring` | The system monitors workers (activity, productivity, communications, location). | Ontario ESA s. 41.1.1; platform-work rules |
| `hipaa-covered` | The organisation is a HIPAA covered entity (health plan, clearinghouse, provider doing standard transactions) or a business associate of one. | 45 CFR 164 (US) |
| `federal-financial-assistance` | The organisation receives US federal financial assistance (e.g. Medicare/Medicaid payments, federal grants) for the health programme in which the system is used. | ACA §1557 rule, 45 CFR 92 (US) |
| `federal-institution` | The system is used by a federal government institution (e.g. a Canadian department subject to Treasury Board policy). Narrower than `public-sector`. | Directive on Automated Decision-Making (CA) |
| `age-restricted-social-media` | The service is a social media platform subject to minimum-age rules (its sole or significant purpose is online social interaction between users). | Online Safety Act s. 63D (AU) |
