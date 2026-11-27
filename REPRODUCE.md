# How this repository was made (Marshall Islands)

Written at the law-text build of 2026-11-26, the day the Nitijela's legislation was read.

## Sources

| Source | Address | Retrieved | Terms |
| --- | --- | --- | --- |
| Nitijela of the Republic of the Marshall Islands, Office of the Legislative Counsel: Acts of the Nitijela by title, repealed Acts, and each Act's version PDFs | <https://rmiparliament.org/cms/legislation/acts-of-nitijela/by-title.html>, <https://rmiparliament.org/cms/legislation/repealed.html> | 2026-11-26 | "Legislation can be downloaded and printed for private use. Any commercial entity is required to obtain permission to reuse the data from the Marshall Islands Attorney General's Chambers." (page metadata `rights`) |
| WIPO Lex member profile (earlier catalogue and treaty records) | <https://www.wipo.int/wipolex/en/members/profile/MH> | 2026-10-30 | CC BY 4.0; facts only |
| Wikidata (legal-system pages) | <https://www.wikidata.org/> | 2026-10-30 | CC0 |
| Internet Archive (Wayback Machine) captures of Nitijela and Judiciary files the live sites no longer serve | <https://web.archive.org/> | 2026-11-27 | the publisher's own terms apply to the text; each commit names its capture |

Checked and not used:
- PacLII (paclii.org/countries/mh.html) answers every request with a Cloudflare challenge page ("Just a moment..."). It was not got round.

The site's robots.txt answered 502 on 2026-11-26. The PDFs were fetched with the user agent `LexifinaLawArchive/1.0`, at most three requests at a time, backing off on 5xx; 538 PDFs in about 12 minutes.

## Lexifina's decision on the terms

The Nitijela's rights statement allows download for private use and asks commercial entities for permission to reuse. Under Lexifina's rule for official sources whose terms only restrict commercial use (2026-11-18), the text is taken: this repository is public and free, the text is kept as published, and every commit names its source PDF. The earlier version of this repository held metadata only for this reason; that hold is lifted. If the Attorney General's Chambers objects, the text will be withdrawn.

## How the text is read

`tools/fetch.py` reads the listings into `index.json` (each Act's legislation number, title, commencement, category, every version PDF, and child entries) and downloads every PDF. `tools/parse.py` reads each PDF's text layer with PyMuPDF: it drops the running header and footer (above 80 pt and below 728 pt), the Code's seal, and the arrangement of sections; it starts a section at each bold `§N.` heading and a paragraph at each subsection marker or vertical gap. `tools/build.py` writes one file per section and one commit per version with `git fast-import`, appended to the existing history.

No OCR: a PDF without a text layer is listed below and not built.

## What is in it

- Constitution: 3 versions (reprints of 2021-11-04, 2024-12-10 and 2025-08-19; the last records the referendum of 25 April 2025).
- Revised Code: 303 Acts in 51 titles, 496 versions.
- Other principal Acts: 1 (Rules of Procedure of the Nitijela, 3 versions).
- Subsidiary legislation with a text layer: 12, of which 11 remain (the Anti-Money Laundering Regulations 2002 were removed by a correction; see Held).
- Repealed Acts, in their last published text: 15.

## Public Laws as enacted

`tools/rmiparliament/pl_index.py` reads the Public Laws by year pages (2000 to 2026, 26 year pages with their `?start=` pages): 542 files. `fetch_pl.py` downloads them (501 PDFs; 41 links return an HTML page instead of a file). `pl_build.py` keeps the 80 with a text layer, one file per law under `public-laws/<year>/`, one commit each, credited to the law itself. Date (`In-force-basis:`): the certificate date printed with the law where found (12), else the date the Nitijela's page gives the file, which is its upload day (68; corrected in the third pass, see below). These commits were appended after the Revised Code's, so they are not in date order with it. 421 are scanned images and are not built (no OCR): 2000 15, 2001 26, 2002 2, 2003 32, 2006 10, 2007 18, 2008 9, 2010 13, 2012 2, 2013 14, 2014 7, 2015 17, 2016 17, 2017 24, 2018 46, 2019 14, 2020 9, 2021 12, 2022 16, 2023 37, 2024 18, 2025 38, 2026 25.

## Second pass (2026-11-26): acts by year, regulations, the Judiciary and FAOLEX

Scripts in [`tools/second-pass/`](tools/second-pass/); one request at a time per host, about a second apart, user agent `LexifinaLawArchive/1.0`.

- `aby_index.py` reads the Nitijela's "Acts passed in the year" lists (POST `year=1930..2026`; 503 rows, 178 amending) and the RMI Regulations library by ministry (58 files). `fetch2.py` downloads them: 132 amending-Act links answer 404, 10 library links give "File not found on server". Of the amending-Act PDFs that open, 41 are scans and 7 are consolidations of the principal Act (already in `revised-code/`); none added a new law as enacted.
- The Judiciary (rmicourts.org) publishes court rules and orders, regulations and local government constitutions. Court rules are the Judiciary's own text (dated by the yymmdd on its file name, else the date printed in them). Its regulations and constitutions are copies of other bodies' texts: `Source-status: secondary copy`. Forms, guides, policies, plans and books on the same pages are not legal records and were skipped.
- FAOLEX: the 179 Marshall Islands records in `https://faolex.fao.org/sitemaps/documents-*.xml` (ISO3 `mhl`); each record page's JSON gives the date of the text and the PDF. Policies, plans and strategies were skipped. Laws are taken only where FAOLEX's title names the Public Law (as enacted); other Act copies (73) are consolidations of unknown date and are held. FAOLEX's "1 January" dates are treated as year-only.
- `build2.py` writes 67 commits: 38 Public Laws as enacted (FAOLEX), 12 regulations (Nitijela library 3, Judiciary 4, FAOLEX 5), 15 court-rule editions (Traditional Rights Court Rules 2006 from FAOLEX, the rest from the Judiciary) and 2 local government constitutions. A copy is not added where the same regulation or Public Law is already here (36 skipped as duplicates); official copies were taken before secondary ones.
- Held: scans without a text layer (79), undated items (67, among them 28 local government constitutions whose OCR layer shows no adoption date), FAOLEX Act consolidations (73) and dead links (140). The list is `data/second-pass-held.json`.

PacLII, CommonLII and WorldLII answer 403 behind Cloudflare and were not used.

## Third pass (2026-11-27): files the sites no longer link

Scripts in [`tools/third-pass/`](tools/third-pass/): `fetch3.py` takes a list of file addresses from the Internet Archive's index of rmiparliament.org and rmicourts.org, tries the live site first (one request at a time, about a second apart) and uses the Archive's capture only where the live site answers 404 (`Source-status: secondary copy (Internet Archive capture ...)`); `build3.py` writes the commits.

- Nitijela files no longer listed: 109 amending Acts, 161 Public Laws in the site's old download area, 25 regulations and 20 principal Acts; 302 still answered on rmiparliament.org, 11 came from the Archive. Most are scans without a text layer (257, not built) or consolidations of a principal Act already in `revised-code/` (24). Built: 1 amending Act and 1 Public Law as enacted, dated by the Nitijela's acts-by-year list.
- Public Laws and regulations the Judiciary once posted (29 files): built 3 Public Laws as enacted (dated by the acts-by-year list, else the certification date printed in them) and the Prisoner Release Regulations 1993 (date printed in them). Undated: the Protected Areas Network Regulations 2020 and the Anti-Money Laundering Regulations in their 2002, 2010 and 2018 copies (the 2018 file name says approved 16 May 2018, the text says revised 16 May 2019), held.
- The Constitution as adopted in 1979, in Marshallese, from the Judiciary's scan of the typed original (its own text layer, `Text-source: publisher OCR`, not corrected): `constitution/marshallese/constitution-1979.md`, dated 1 May 1979, the day its closing section sets.
- Not used: the Maritime Administrator's Maritime Regulations (MI-108), published by International Registries, Inc. at register-iri.com, whose terms say "Reproduction of any material on the Site, other than for personal use, is prohibited without the prior written consent of IRI"; held until that consent is given. ILO NATLEX answers with a Cloudflare challenge and was not used. The Judiciary's MIRC 2014 edition (per-chapter PDFs linked from rmicourts.org) answers 404 and the Archive holds only its Constitution chapter.
- The held list with reasons is written to `build3-held.json` beside the scratch files.
- Correction (`tools/third-pass/fix_pl_dates.py`): 68 Public Laws from the first build had been dated by the day the Nitijela uploaded the file (its Public Laws page date), not a day of certification or commencement. A `Kind: correction` commit removes them; 27 are added back under the commencement in the acts-by-year list (or the certificate printed with them), and 41 (most of 2002, 2004 and 2011) are held until a date is found.
## Held (not built)

- No text layer (image-only PDFs; OCR not used): Earthmoving Regulations 1989; Solid Waste Regulations 1989; Election and Referenda Regulations 1993; Marshall Islands Fisheries Regulations 1998; Citizenship Regulations 2002; Sustainable Development Regulations 2006; Social Security Rule No. 2010-01; Sea Cucumber Regulations 2012; Aquarium Fishery Regulation 2015; Economic Substance Regulations 2018; Fish Harvest Regulations 2020; Anti-Money Laundering Regulations (Revised 2023); Decentralized Autonomous Organization Regulations 2024. Since built from secondary copies (second pass): Solid Waste Regulations 1989, Earthmoving Regulations (1994 text), Marshall Islands Fisheries Regulations 1998, Sea Cucumber Regulations 2012.
- No reliable date: Anti-Money Laundering Regulations 2002 (`2002-0001`). The Nitijela's consolidation (adds CFT and FATF measures after 2002) prints no date, the listing gives no commencement, and its PDF is a Word file titled "FIRST DRAFT" created 2010-09-16. It was first committed under our retrieval day and then removed by a `Kind: correction` commit.
- Not found (the site's links answer 404): Limited Liability Company Act of 1996, versions 1 to 4 (`1990-0091`); Sale of Tobacco to Minors Act 1966 (in-force listing `1966-013`; its repealed entry is built).

## Dates

See [STRUCTURE.md](STRUCTURE.md). In short: an Act not yet amended is dated by its commencement; a consolidation that includes amendments is dated by the day the Office of the Legislative Counsel produced it (the PDF's creation date), because the Nitijela does not print when each amendment came into force. Commits are at noon, Pacific/Majuro.

## Limits

- The amending laws' own commencement days are not stated, so amendments are dated by their reprint, which can be later than the day they took effect.
- A consolidation that picked up several amending laws at once is credited to the newest (`Kind: several-acts`, others in `Candidate:`).
- The first published version of an amended Act already includes earlier amendments; it is credited to the newest law it cites.
- The PDFs' text layer splits some words ("am ended", "GOVERNM ENT"); the text is kept as the layer gives it.
- Tables and schedules are flattened to paragraphs.

## What AI did and did not do

No model wrote, translated or corrected legal text, and none runs at build time. The scripts are in [`tools/rmiparliament/`](tools/rmiparliament/).
