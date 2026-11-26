# Structure

How the Marshall Islands law is laid out in this repository. Names are in English, the language the Nitijela publishes its law in. One file holds one section.

| Folder | What it holds | Path pattern | Example |
| --- | --- | --- | --- |
| `constitution/` | The Constitution of the Republic of the Marshall Islands, as amended | `constitution/preamble.md`, `constitution/article-NN/article.md`, `constitution/article-NN/section-NN.md`, `constitution/amendments.md` | `constitution/article-02/section-04.md` (Bill of Rights, Due Process and Fair Trial) |
| `revised-code/` | The Marshall Islands Revised Code (MIRC): each principal Act in the title and chapter the Code gives it | `revised-code/title-NN/chapter-NN/chapter.md` (title, long title, commencement, source note, parts), `revised-code/title-NN/chapter-NN/section-NNN.md`, `.../endnotes.md` | `revised-code/title-31/chapter-01/section-001-02.md` (Criminal Code, 31 MIRC Ch. 1, §1.02) |
| `acts/` | Principal Acts the Nitijela publishes without a MIRC title and chapter | `acts/<title>/chapter.md`, `acts/<title>/section-NNN.md` | `acts/rules-of-procedures-of-the-nitijela/` |
| `subsidiary/` | Regulations and rules listed under their parent Act | `subsidiary/<legislation number>-<title>/text.md` or `section-NNN.md` | `subsidiary/2002-0001-anti-money-laundering-regulations-2002/` |
| `public-laws/` | Public Laws as enacted (the Nitijela's Public Laws by year), one file per law, dated by the certificate printed with it or else the date the Nitijela's page gives the file | `public-laws/<year>/pl-<year>-<NNN>.md` | `public-laws/2002/pl-2002-049.md` |
| `repealed/` | Acts the Nitijela lists as repealed, in the last text it publishes | `repealed/<legislation number>-<title>/...` | `repealed/1975-0008-emergencies-act-1979/` |
| `catalogue/`, `treaties/`, `legal-system/` | The earlier WIPO Lex and Wikidata records (titles, dates and treaty actions, no text) | unchanged | `treaties/treaty-19793.md` |

Section numbers keep the Code's own numbering, padded to three digits so files sort in order: §901 is `section-901.md`, §1.02 is `section-001-02.md`, §104A is `section-104a.md`. Two Acts the Code places in the same chapter keep their own folders: the second gets its legislation number after the chapter (`chapter-18i-2023-0087`).

## Commits

- One commit per published version of an Act (the Nitijela's point-in-time versions `_1`, `_2`, ...). A version whose text does not differ from the one before adds no commit.
- Dated at noon Pacific/Majuro (UTC+12). Dates before 1970 are clamped to 1970-01-01 in git; the real day is in the `In-force:` trailer.
- `In-force-basis:` says where the date comes from:
  - `commencement`: an Act with no amendment yet, dated by the commencement its text and the Nitijela's listing give;
  - `reprint-date`: a consolidation that includes amendments, dated by the day that consolidation was produced (the PDF's creation date), because the Nitijela does not print the amending laws' commencement days. The amending law's own day is earlier or the same;
  - `retrieved`: no date in the source; the day it was read.
- Author: the amending law, `P.L. YYYY-NN <pl-YYYY-NN@rmiparliament-org.invalid>`, being the newest Public Law the version cites that the version before did not. Several new laws in one version: `Kind: several-acts` with a `Candidate:` trailer. No new law cited: the Office of the Legislative Counsel, `Kind: unexplained`. Constitution: the referendum that approved the amendments.
- Committer: Lexifina.

## Corpus

`corpus.json` names this corpus `mh/national/acts`.
