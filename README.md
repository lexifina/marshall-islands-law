# Marshall Islands: law history in git

<picture>
<source media="(prefers-color-scheme: dark)" srcset="data/effort-dark.svg">
<img alt="Marshall Islands law in this repository: what it holds, changes by the year they took effect, completeness against the official sources, and the correctness of what is held" src="data/effort-light.svg" width="880">
</picture>

The law of the Marshall Islands as a git history: one file per section, one commit per published version of each Act, and the amending law as the commit's author. `git blame` names the law behind each paragraph; `git log` lists every change; picking a date gives the text as published that day.

Part of [lexifina/global-law](https://github.com/lexifina/global-law), one git history for every country's law: this is the Marshall Islands' national law, which global-law reads at `marshall-islands/national/acts/`.

**What is in it now:** the Constitution as amended (3 published versions) and as adopted in 1979 in Marshallese, the Revised Code (303 Acts in 51 titles, 496 versions), 15 repealed Acts in their last text and 80 Public Laws as enacted, all from the Nitijela's own PDFs; 43 more Public Laws and Acts as enacted (1983 to 2024) and 24 regulations, partly from FAOLEX and the Judiciary's site, some read from the Internet Archive where the site no longer serves the file; the court rules (15 editions) and two local government constitutions from the Judiciary; layout in [STRUCTURE.md](STRUCTURE.md), sources and held items in [REPRODUCE.md](REPRODUCE.md). Alongside, [`catalogue/`](catalogue/README.md) lists 6 laws as WIPO Lex records them (title, subject, date and link), among them the Constitution and the Business Corporations Act; [`treaties/`](treaties/README.md) records the Marshall Islands' part in 27 treaties WIPO Lex tracks, 26 of them ratified, acceded to or similar and one only signed, from 1988 to 2025; and [`legal-system/`](legal-system/README.md) holds five pages of facts on the legal system (constitution, legislature, courts, official languages, sources). [`data/laws.csv`](data/laws.csv) lists every dated entry.

**Source and terms.** The Nitijela's Office of the Legislative Counsel publishes the Marshall Islands Revised Code at [rmiparliament.org](https://rmiparliament.org/cms/), with this rights statement: "Legislation can be downloaded and printed for private use. Any commercial entity is required to obtain permission to reuse the data from the Marshall Islands Attorney General's Chambers." The text is reproduced unaltered and free of charge; Lexifina's decision on these terms is in [REPRODUCE.md](REPRODUCE.md).

Each section is one file: `constitution/article-02/section-04.md` is Article II, Section 4 of the Constitution (Due Process and Fair Trial), and `revised-code/title-31/chapter-01/section-001-02.md` is §1.02 of the Criminal Code (31 MIRC Ch. 1). Each WIPO Lex record is one file, named by its record number: `catalogue/law-08131.md` is WIPO Lex's record of the Constitution of the Marshall Islands, `catalogue/law-11363.md` that of the Unauthorized Copies of Recorded Materials Act 1991, and `treaties/treaty-19793.md` the Paris Agreement.

The law is in English, as the Nitijela publishes it.

## Questions as git commands

| Question | Command |
| --- | --- |
| Every published version of the Constitution, and who made each change | `git log --format="%h %(trailers:key=In-force,valueonly,separator=) %an" -- constitution` |
| Which law wrote each paragraph of the Criminal Code's §1.02 | `git blame revised-code/title-31/chapter-01/section-001-02.md` |
| What has the Marshall Islands ratified or joined, and on what day? | `git log --format="%h %(trailers:key=In-force,valueonly,separator=) %an" -- treaties ':!*/README.md'` |
| The record of one treaty (the Paris Agreement) and the commit that added it | `git log -p -- treaties/treaty-19793.md` |
| Each law in the catalogue, under the date WIPO Lex records for it | `git log --reverse --format="%(trailers:key=In-force,valueonly,separator=)" --name-only -- 'catalogue/law-*'` |
| The treaty actions on record on 1 January 2010 | `python tools/on.py 2010-01-01 treaties` |

**Outside git**, we also host this record publicly, for free:

- **[Ask Claude about Marshall Islands law](https://global-law.lexifina.com/v1/try_claude?country=marshall-islands)**: opens Claude with a first question ready.
- **[Ask ChatGPT](https://global-law.lexifina.com/v1/try_chatgpt?country=marshall-islands)**: the same question in ChatGPT.
- **[Search the Marshall Islands record on our site](https://lexifina.com/law?country=marshall-islands&q=Paris+Agreement)**: a search for "Paris Agreement" in its catalogue of titles, no account needed.
- **[Developer REST API](https://global-law.lexifina.com/v1/search_law?query=Paris+Agreement&jurisdiction=marshall-islands)**: the same search as JSON, with no key. See the [documentation here](https://lexifina.com/api/global-law).

Both assistants read the record through the free Global law connector (MCP, `https://global-law.lexifina.com/mcp`); the first time, the chat gives you the link that adds it. Ask in English.

**Host it yourself easily.** All it takes is git and Python, and the tools run on your machine:

```sh
git clone --depth 1 https://github.com/lexifina/global-law && cd global-law
python3 tools/countries.py add marshall-islands/national/acts
python3 tools/law.py show 2026-01-01 marshall-islands/national/acts/treaties/treaty-19793.md
```

Opened in Claude Code, Cursor, VS Code or Codex, the clone also starts a local MCP server with the same tools ([MCP.md](https://github.com/lexifina/global-law/blob/main/MCP.md)).

## Dates

Each commit is dated at noon, Pacific/Majuro, on the day recorded for the entry, and carries it in its `In-force:` trailer:

- an Act not yet amended, by its commencement; a consolidation that includes amendments, by the day the Office of the Legislative Counsel produced it (its PDF's creation date), credited to the newest Public Law it cites that the version before did not (details in [STRUCTURE.md](STRUCTURE.md));

- a Public Law, regulation or court rule added from FAOLEX or the Judiciary, by the date FAOLEX records for the text, the commencement in the Nitijela's acts-by-year list, the date printed in it, or the yymmdd date on the Judiciary's file name, in that order; items with none of these are held;

- a treaty, by the Marshall Islands' own action: its ratification, accession or similar instrument, else the treaty's entry into force for it, else its signature (only the WIPO Treaty on Intellectual Property, Genetic Resources and Associated Traditional Knowledge, signed on 24 May 2024);
- a law, by the date WIPO Lex records (promulgation, entry into force, commencement or adoption, in that order); its "January 1" dates are placeholders, not known days: two laws dated 1 January 1970 and one 1 January 1990;
- the Unfair Business Practices Act, for which WIPO Lex records no date, and the legal-system pages, by 30 October 2026, the day they were read.

Each entry is credited to a key naming its record, with an e-mail address that cannot exist: a treaty action to the treaty (`treaty-19793@wipo-int.invalid`), catalogue entries to their day (`Catalogue entries of 1979-05-01`); these are not laws. The legal-system pages are credited to the publishers, WIPO Lex and Wikidata. The committer is always Lexifina.

## How it is checked

- `tools/check_repo.py` reads every version back from git on the day it took effect and on the day before, and both must match the corpus the history was built from; it also checks that every commit's trailers parse, that there are no merge commits and that no commit is dated in the future.
- `tools/build.py` writes the history from that corpus in one pass, and the same corpus always gives the same commit hashes. The corpus is not in the repository; [`data/corpus.sha256`](data/corpus.sha256) gives its hash.
- [`REPRODUCE.md`](REPRODUCE.md), written at the build on 2026-10-30, records the checks as not yet run for that build and no second build compared.
- [vulnerabilities/](vulnerabilities/): possible drafting mistakes in this law, found by global-law's detectors and checked by hand. Not run yet.

## What it does not show

- **Exact days of amendments.** The Nitijela does not print when each amending law came into force, so a consolidation is dated by the day it was produced (`In-force-basis: reprint-date`); the amendment took effect on or before that day.
- **History before the Nitijela's first published version.** Each Act starts at the oldest consolidation the site publishes, which already includes earlier amendments.
- **Two Acts and some regulations.** The Limited Liability Company Act 1996 PDFs answer 404; regulations that exist only as scanned images (not OCR'd) or carry no date are listed in REPRODUCE.md.
- **Most Public Laws as enacted.** [`public-laws/`](public-laws/) holds the 80 the Nitijela publishes with a text layer (2002 to 2020) and 38 FAOLEX copies; the rest are scanned images (not OCR'd) or links that give no file. Case law is in a separate repository.
- **Most local government constitutions.** The Judiciary's copies are scans whose text layer carries no adoption date; only Ailuk and Kili/Bikini/Ejit are dated and built.
- **Treaties outside WIPO Lex's list**, and the reservations and declarations made on those in it.

## Sources

| Source | Kind | Past versions | Notes |
| --- | --- | --- | --- |
| [Nitijela legislation](https://rmiparliament.org/cms/legislation/acts-of-nitijela/by-title.html) (Office of the Legislative Counsel) | Constitution, Revised Code, regulations, repealed Acts | yes, each Act's published versions | PDFs with a text layer; read on 26 November 2026 |
| [RMI Judiciary](https://rmicourts.org/selected-regulations/) | Court rules and orders; secondary copies of regulations and local government constitutions | yes, where editions differ | PDFs with a text layer; read on 26 November 2026 |
| [FAOLEX](https://faolex.fao.org/) (Food and Agriculture Organization) | Secondary copies of Public Laws as enacted and regulations | no | PDFs, many with the publisher's OCR layer; read on 26 November 2026 |
| [WIPO Lex](https://www.wipo.int/wipolex/en/members/profile/MH) (World Intellectual Property Organization) | Catalogue of laws; treaty actions | no, one record per law or treaty | Title, subject, dates and link; no text; read on 30 October 2026 |
| [Wikidata](https://www.wikidata.org/) | Legal system: legislature, courts, official languages | no | Open facts; read on 30 October 2026 |

## Licence

See [`LICENSE`](LICENSE). The law text is the Nitijela's, reproduced unaltered under its terms (see REPRODUCE.md); copies taken from FAOLEX and the Judiciary's site say so in a `Source-status:` trailer, and FAOLEX is credited as its terms ask. From WIPO Lex and Wikidata only facts are copied: WIPO Lex content is published under CC BY 4.0 and credited to WIPO, which does not endorse this repository; Wikidata's facts are CC0. The history, commit messages, tables and tools are CC0 1.0.

No AI model wrote, translated or corrected legal text, and none runs when the history is built; the scripts were written by an AI model (see [`REPRODUCE.md`](REPRODUCE.md)).

## Visualisations

- [visualisations/](visualisations/): charts drawn from this repository. Not drawn yet.

## More

From [lexifina/global-law](https://github.com/lexifina/global-law):

- [FEATURES.md](https://github.com/lexifina/global-law/blob/main/FEATURES.md): every feature, and what every corpus must support (`git blame`, `law.py`, the MCP tools)
- [FAQ.md](https://github.com/lexifina/global-law/blob/main/FAQ.md): questions and answers · [CONTRIBUTING.md](https://github.com/lexifina/global-law/blob/main/CONTRIBUTING.md): proposing changes · [MCP.md](https://github.com/lexifina/global-law/blob/main/MCP.md): the MCP server · [REPRODUCE.md](https://github.com/lexifina/global-law/blob/main/REPRODUCE.md): how it was built · [CHANGELOG.md](https://github.com/lexifina/global-law/blob/main/CHANGELOG.md)
- [FRESHNESS.md](https://github.com/lexifina/global-law/blob/main/FRESHNESS.md): how current each corpus is · [Monitoring](https://github.com/lexifina/global-law/tree/main/monitoring): whether updates are running · [WATCHING.md](https://github.com/lexifina/global-law/blob/main/WATCHING.md): how each official source is watched for changes
- [performance/](https://github.com/lexifina/global-law/tree/main/performance): how fast the tools are, measured
- [visualisations/](https://github.com/lexifina/global-law/tree/main/visualisations): charts and bridges across the world's law
- [Vulnerabilities](https://github.com/lexifina/global-law/tree/main/vulnerabilities): mistakes in legislation as published
