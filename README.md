# Marshall Islands: law history in git

<picture>
<source media="(prefers-color-scheme: dark)" srcset="data/effort-dark.svg">
<img alt="Marshall Islands law in this repository: what it holds, changes by the year they took effect, completeness against the official sources, and the correctness of what is held" src="data/effort-light.svg" width="880">
</picture>

The law of the Marshall Islands as a git history, so far as a record of its laws and treaties without their text: one file per law or treaty, one commit per entry on the day recorded for it, and a key naming the record as the commit's author. `git log` lists every entry with its day; picking a date gives what the record held that day.

Part of [lexifina/global-law](https://github.com/lexifina/global-law), one git history for every country's law: this is the Marshall Islands' national law, which global-law reads at `marshall-islands/national/acts/`.

**What is in it now:** no law text. [`catalogue/`](catalogue/README.md) lists 6 laws as WIPO Lex records them (title, subject, date and link), among them the Constitution and the Business Corporations Act; [`treaties/`](treaties/README.md) records the Marshall Islands' part in 27 treaties WIPO Lex tracks, 26 of them ratified, acceded to or similar and one only signed, from 1988 to 2025; and [`legal-system/`](legal-system/README.md) holds five pages of facts on the legal system (constitution, legislature, courts, official languages, sources). [`data/laws.csv`](data/laws.csv) lists every dated entry.

**Why there is no law text.** The Nitijela's Office of the Legislative Counsel publishes the Marshall Islands Revised Code at [rmiparliament.org](https://rmiparliament.org/cms/), with this rights statement: "Legislation can be downloaded and printed for private use. Any commercial entity is required to obtain permission to reuse the data from the Marshall Islands Attorney General's Chambers." Lexifina is a commercial entity, so only facts are taken until that permission is given.

Each entry is one file, named by its WIPO Lex record number: `catalogue/law-08131.md` is WIPO Lex's record of the Constitution of the Marshall Islands, `catalogue/law-11363.md` that of the Unauthorized Copies of Recorded Materials Act 1991, and `treaties/treaty-19793.md` the Paris Agreement.

The record is in English, as WIPO Lex and Wikidata print it; the Revised Code itself is published in English.

## Questions as git commands

| Question | Command |
| --- | --- |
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

- **Any law or treaty text.** The Nitijela's site lists 306 principal acts of the Revised Code; none is here until the Attorney General's Chambers permits reuse.
- **Most laws.** Only the six WIPO Lex records, a collection centred on intellectual property; no other act, no regulations and no case law.
- **The Constitution's amendments.** The record dates the Constitution 1 May 1979, as WIPO Lex does, and does not follow later changes.
- **Treaties outside WIPO Lex's list**, and the reservations and declarations made on those in it.

## Sources

| Source | Kind | Past versions | Notes |
| --- | --- | --- | --- |
| [WIPO Lex](https://www.wipo.int/wipolex/en/members/profile/MH) (World Intellectual Property Organization) | Catalogue of laws; treaty actions | no, one record per law or treaty | Title, subject, dates and link; no text; read on 30 October 2026 |
| [Wikidata](https://www.wikidata.org/) | Legal system: legislature, courts, official languages | no | Open facts; read on 30 October 2026 |

## Licence

See [`LICENSE`](LICENSE). Only facts are copied (titles, numbers, dates, links), and no text of any law or treaty: WIPO Lex content is published under CC BY 4.0 and credited to WIPO, which does not endorse this repository; Wikidata's facts are CC0. The history, commit messages, tables and tools are CC0 1.0.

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
