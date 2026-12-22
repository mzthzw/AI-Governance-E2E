# AI-Gov

**Find out whether your AI app is legal before you launch it.** Point your coding agent at a codebase, a design or just an idea. AI-Gov checks it against AI laws around the world and shows what to fix, with the line of code and the article of law behind each problem.

![Overview of a review: the verdict, what changed since last time and what is overdue](docs/screenshots/02-overview.png)

## Try it in a minute

```bash
git clone https://github.com/mzthzw/AI-Governance-E2E.git
cd AI-Governance-E2E
pip install pyyaml openpyxl jsonschema
./aigov demo --open
```

This opens a finished review of a deliberately flawed AI support agent for a made-up lender. You need Python 3.9 or later. There is nothing to build, and the app works offline.

## What you get

- **A clear answer for each place you launch**, from "cannot lawfully operate" to "no legal blockers found".
- **Problems you can act on**, each linked to the code, the law it affects and a suggested fix.
- **A map from law to code**, so you can see everything one gap puts at risk.
- **A review that stays current.** When your code or the law changes, only the affected parts are checked again.
- **Files to hand over**: an Excel workbook and a page that opens in any browser.

| | |
|---|---|
| ![A finding with its impact, evidence and the laws behind it](docs/screenshots/04-finding-record.png) **A finding.** What is wrong, where it is and which laws it touches. | ![Lines connecting laws, obligations, controls, components and findings](docs/screenshots/08-traceability-lineage.png) **Law to code.** Follow any obligation to the part of the app it depends on. |
| ![Diagram of an AI agent's prompt, model, tools and data with problems marked](docs/screenshots/07-system-map.png) **System map.** Your app as reviewed, with the gaps on each part. | ![Table of legal obligations with dates and status](docs/screenshots/05-obligations.png) **Obligations.** What applies now, what is coming and how you stand. |

## Review your own app

Open this folder in Claude Code, Codex, Cursor, Copilot or Gemini CLI and ask:

```
Use AI-Gov to review ../my-app for the EU and UK.
```

The agent reads your code and never changes it. It records the evidence, asks you what the code can't answer, and builds the review. In Claude Code you can also install it as a plugin and use it in any project:

```
/plugin marketplace add mzthzw/AI-Governance-E2E
```

## Laws covered

| Region | Includes |
|---|---|
| **EU** | AI Act, GDPR, product liability, cyber resilience, digital services and platform work rules |
| **UK** | UK GDPR, Data (Use and Access) Act, Equality Act, Online Safety Act, consumer law |
| **US** | Federal law, plus California, Colorado, Texas, Illinois, New York State, New York City and Utah |
| **Asia-Pacific** | China, South Korea, Japan, Vietnam, Singapore, India, Australia |
| **Americas** | Canada, Brazil |
| **International** | Council of Europe AI Convention |

The official text of 69 laws and rules is included. You can also check against NIST AI RMF, ISO/IEC 42001, the OWASP lists for AI and Microsoft's Responsible AI Standard; these never change the legal answer.

Every entry shows when it was last verified and how confident it is. Colorado, New York's RAISE Act, Vietnam and India are currently marked low confidence.

**This is not legal advice.** AI-Gov prepares the analysis; a qualified person should sign it off.

## Learn more

- [Guide](docs/guide.md): full coverage, commands and how it works
- [Keeping reviews up to date](docs/updating-reviews.md)
- [Adding laws and controls](docs/extending.md)
- [Changelog](CHANGELOG.md)

## Licence

MIT. Legal texts belong to their publishers.
