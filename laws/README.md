# Full legal texts and article triage

This folder holds the **full official text** of the laws AI-Gov reviews against, as a tree
(act → part / title / chapter / section → article or section → paragraph, plus annexes and
schedules), and a **triage** of every node that says whether and when it can bind an
organisation running an AI system.

Every review walks this tree. Each article (or section, annex, schedule paragraph) of every
instrument in scope ends up in one of these states for the system under review:

| State | Meaning |
|---|---|
| `applies` | Binds this system now. Its status (met / partial / gap / unverified) comes from the controls or curated provisions mapped to it, or from a reviewer decision. |
| `upcoming` | Will bind this system from `applies_from`. |
| `not-applicable` | Its conditions (profile tags, roles) are not met, with the reason. |
| `needs-decision` | Only a reviewer can tell from the facts. The review cannot be finished until it is decided (`aigov decide`). |
| `reference` | Not an obligation on organisations: definitions, scope, duties of authorities, penalties, amendments, final provisions. Read for interpretation; not assessed. |

## Files

| File | Written by | Contents |
|---|---|---|
| `manifest.yaml`, `manifest.d/*.yaml` | maintainers | The instruments, their source and the regime (`jurisdictions/registry.yaml` id) they belong to. EU and UK are in `manifest.yaml`; other regions have one fragment each. |
| `<id>/tree.json` | `scripts/law_import.py` | The tree with each node's own text. Do not hand-edit. |
| `<id>/text.md` | `scripts/law_import.py` | The same text as Markdown with an anchor per node (`<a id="art-5.1">`). Read and grep this. |
| `<id>/source.json` | `scripts/law_import.py` | URL, version (consolidation date), licence, retrieval time, sha256. UK: count of amendments the publisher has not applied yet (`unapplied-effects.json`). |
| `<id>/triage.yaml` | maintainers / agents | The triage rules below. |

Refresh the text with `python3 scripts/law_import.py [<id> ...]`. Each `source` in the manifest is a
publisher: `eu-celex` and `uk-leg` are built in, and any other source is a module in
`scripts/law_sources/` (for example `us_code.py` for the US Code from uscode.house.gov). Only official
publishers are used. Texts behind bot challenges or API keys are left out and listed as not
reachable rather than fetched some other way. Then run
`python3 scripts/validate_kb.py`: it fails if a triage rule points at a node that no longer
exists or if any node is left without a triage kind.

## Not imported

| Instrument | Why |
|---|---|
| China, South Korea, Japan, Vietnam, Brazil | No official English text. Summaries in `jurisdictions/` remain. |
| India: DPDP Act 2023, DPDP Rules 2025, IT Rules 2021 as amended | meity.gov.in and indiacode.nic.in refuse automated requests (403); egazette.gov.in fails TLS verification. The parser (`law_sources/in_gazette.py`) and commented-out manifest entries are ready in `manifest.d/apac.yaml`. |
| Singapore: PDPA 2012 | sso.agc.gov.sg and egazette.gov.sg answer 403. |
| Quebec: Law 25 (CQLR c P-39.1) | legisquebec.gouv.qc.ca answers 403; only the amending Act is reachable. |
| Illinois: HB 3773, AI Video Interview Act, BIPA, WOPR Act | ilga.gov fails TLS verification through the proxy. |
| NYC DCWP rules for Local Law 144; California Civil Rights Council ADS rules | Publisher sites answer 403. |

Texts behind bot challenges, API keys or broken TLS are never fetched another way. Import them when the publisher serves them (or, for New York's API, with a key).

## triage.yaml

```yaml
instrument: eu-ai-act-text
rules:
  # node id: rule. A rule applies to the node and everything under it, unless a deeper
  # node has its own rule. Every article/section/annex/schedule must be covered.
  root: {kind: reference}
  art-5:
    kind: prohibition
    applies_from: 2025-02-02
    controls: [GOV-03, SAF-01]
    provisions: [eu-ai-act/art-5]
    decide: reviewer
    note: "Screen every point of para. 1 against the system's purpose and design."
  chap-iii.sec-2:
    kind: obligation
    requires: [high-risk]
    roles: [provider]
    applies_from: 2027-12-02
```

Fields (all optional except `kind`):

| Field | Meaning |
|---|---|
| `kind` | `obligation` (binds organisations: providers, deployers, controllers, platforms, traders, employers…), `prohibition` (a ban; also feeds the prohibited-practice screen), `classification` (decides whether the system is in a regulated category, e.g. AI Act Art. 6 / Annex III), `right` (an individual's right that an organisation must make operable), or the non-assessed kinds `definitions`, `scope`, `authorities` (binds states, regulators, the Commission, notified bodies), `enforcement` (penalties, remedies, supervision), `amending`, `final` (entry into force, transitional, repeal), `reference` (anything else that is not an obligation on organisations). |
| `applies_if` | Profile tags; the node applies if **any** is present. Tags are the enum in `schemas/system-profile.schema.json`. |
| `requires` | Profile tags that must **all** be present. |
| `roles` | Organisation roles bound (any of): `provider`, `deployer`, `gpai-provider`, `importer`, `distributor`, `controller`, `processor`, `developer`, `operator`. If the review has not recorded roles, the node is `needs-decision`. |
| `applies_from` | ISO date the node starts to apply. Omit if already in force. |
| `until` | ISO date the node stops applying (transitional rules). |
| `decide` | `reviewer`: when the tag and role conditions are met, a reviewer still has to confirm from the facts (the trigger is factual or legal, e.g. "very large online platform", "solely automated decision with legal effect"). Omit when the tags are enough. |
| `controls` | Control ids (`controls/control-catalog.yaml`) whose status shows whether the obligation is met. |
| `provisions` | Curated provision ids (`requirements/provisions.yaml`) that summarise this node. |
| `note` | One line for the reviewer. |

Triage at the **highest level that is true for everything below it** (a whole chapter on
market surveillance is `authorities`), and override deeper where an article or paragraph
differs. Keep the result honest: when the tags in the schema cannot express a condition,
use `decide: reviewer` rather than guessing.

## What this is not

The text is authoritative only as published by the official source on the retrieval date.
The triage is an analytical aid prepared for legal review, not legal advice. Directives bind
organisations through national transposing law, which can add to or differ from the
directive's text; the triage of a directive reflects the directive.
