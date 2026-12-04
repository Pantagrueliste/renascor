# Maintaining Renascor

## Build and check

```bash
python3 -m pip install -e .
python3 scripts/build_site.py
python3 -m unittest discover -s tests -v
python3 -m http.server 8000 --directory docs
```

The build validates every entry and generates `docs/data.json`, `docs/renascor.csv`, `docs/renascor.json` and `docs/renascor.bib`, and the library formats `docs/renascor.mrc` (MARC 21), `docs/renascor-marcxml.xml` and `docs/renascor-mods.xml` (`scripts/library_exports.py`). For these, `python3 scripts/match_institutions.py` matches the institution of new or changed entries to ROR and records the result in `data/institutions_ror.json`; check the new lines before committing. It also updates the figures, charts, static catalogue records and search metadata in `docs/index.html`, and generates `docs/sitemap.xml`. Rebuilding unchanged data is deterministic.

For a scratch build:

```bash
python3 scripts/build_site.py --entries-dir /path/to/entries --out-dir /tmp/renascor-site
```

The public data date and commit link come from the most recent commit that changed `data/entries`. After committing entries, rebuild and commit the generated provenance update.

## Collection sizes and corpus contributions

Catalogue `words` and `texts` count resource text instances within 1450–1700 before content deduplication. `corpus_statistics` separately preserves the original Renascor Corpus contribution after its duplicate filter. Partial harvests must be identified; omitted counts mean unknown. Totals across resources include overlaps. The headline corpus total instead sums the complete audit’s deduplicated corpus counts, before grouping collections into catalogue records. It uses the latest working snapshot and never adds later resource censuses to that total without corpus deduplication.

The Renascor Corpus is ongoing and unreleased. Historical `rq` script names and paths remain for reproducibility. To refresh figures from the exact frozen June working database, with recovery from checksum-locked staging files:

```bash
python3 scripts/rq_statistics.py --db /path/to/corpus_master_FROZEN_2026-06-26.sqlite --rq-root /path/to/RQ
python3 scripts/build_site.py
```

The recount reads the corpus without changing it and writes its audit to [data/rq_statistics.json](../data/rq_statistics.json). Material excluded before saved harvests remains unknown. Imports use the recount only when its database checksum matches.

## Snapshot v2026.10

Snapshot v2026.10 is the frozen June database (v2026.06) plus the October 2026 harvest of the catalogued resources it did not hold, one collection per record named `Renascor_<record id>`. The frozen database itself is never modified: the snapshot is built on a copy. See [harvest/README.md](../harvest/README.md) for the harvest, its deduplication and the records that could not be counted.

```bash
python3 scripts/rq_statistics.py --db /path/to/corpus_master.2026-10-27.v2026.10.sqlite --rq-root /path/to/RQ --snapshot v2026.10 --source https://github.com/Pantagrueliste/renascor/blob/main/docs/MAINTENANCE.md#snapshot-v202610
python3 scripts/language_breakdown.py --db /path/to/corpus_master.2026-10-27.v2026.10.sqlite
python3 scripts/corpus_timeline.py --db /path/to/corpus_master.2026-10-27.v2026.10.sqlite
python3 scripts/build_site.py
```

With a later snapshot, records from the frozen corpus are relabelled, not recounted, because their collections are copied unchanged (some records hold hand-split shares of one collection). Harvested records get their words and texts from their own harvest and keep their curated languages and period, since the harvest assigns some languages and dates by approximation. The language breakdown leaves harvested collections out for the same reason. A record that also holds frozen copies of the same files (OpenEDGeS) takes its size from the harvest; both count towards its deduplicated corpus contribution.

## Snapshot v2026.11

Snapshot v2026.11 is the v2026.10 snapshot plus the November 2026 harvest (`renascor_2026-11`) of the TEITOK projects newly added to the catalogue: `cta-ancient-texts` and `cordican`. Deduplication ran against a fingerprint index of the whole v2026.10 snapshot (`harvest/duplicates_2026-11.json`): 363 unique in-window texts and 1,156,289 unique words were added; 4 CORDICan files near-duplicating other CORDICan files were marked `is_dup=1`. Two further harvested TEITOK projects, CORDINA and NOSTOI, contributed no in-window texts (all their dated documents fall outside 1450–1700), so they were moved to `review_pending` in `data/rejected.json` instead of getting catalogue records; their staged rows remain in the snapshot with `in_core=0` and do not affect any count.

```bash
python3 scripts/rq_statistics.py --db /path/to/corpus_master.2026-11-05.v2026.11.sqlite --rq-root /path/to/RQ --snapshot v2026.11 --source https://github.com/Pantagrueliste/renascor/blob/main/docs/MAINTENANCE.md#snapshot-v202611
python3 scripts/language_breakdown.py --db /path/to/corpus_master.2026-11-05.v2026.11.sqlite
python3 scripts/corpus_timeline.py --db /path/to/corpus_master.2026-11-05.v2026.11.sqlite
python3 scripts/build_site.py
```

## Snapshot v2026.11d

Snapshot v2026.11d is v2026.11c with the corrected harvests of batch `renascor_2026-11d` and the corrections of `harvest/corrections_2026-11d.json` (see [harvest/README.md](../harvest/README.md#batch-renascor_2026-11d-2026-11-29)): seven resources re-staged from their censuses replace their earlier rows, the French Emblems and Ms. Fr. 640 texts held twice are marked as duplicates, and the harvests of records removed from the catalogue leave the scope. Records whose size comes from a census keep it in `resource_statistics`; the recount updates only their corpus contribution.

```bash
python3 scripts/rq_statistics.py --db /path/to/corpus_master.2026-11-29.v2026.11d.sqlite --rq-root /path/to/RQ --snapshot v2026.11d --source https://github.com/Pantagrueliste/renascor/blob/main/docs/MAINTENANCE.md
python3 scripts/language_breakdown.py --db /path/to/corpus_master.2026-11-29.v2026.11d.sqlite
python3 scripts/corpus_timeline.py --db /path/to/corpus_master.2026-11-29.v2026.11d.sqlite
python3 scripts/build_site.py
```

## Snapshot v2026.11e

Snapshot v2026.11e is v2026.11d with the corpus-wide duplicate pass (see [harvest/README.md](../harvest/README.md#corpus-wide-duplicate-pass-snapshot-v2026-11e-2026-11-29)). Frozen collections whose duplicate flags changed are listed in `harvest/dedup_changed_2026-11e.json`, so that their records are recounted rather than relabelled:

```bash
python3 scripts/rq_statistics.py --db /path/to/corpus_master.2026-11-29.v2026.11e.sqlite --rq-root /path/to/RQ --snapshot v2026.11e --source https://github.com/Pantagrueliste/renascor/blob/main/docs/MAINTENANCE.md --dedup-changed harvest/dedup_changed_2026-11e.json
python3 scripts/language_breakdown.py --db /path/to/corpus_master.2026-11-29.v2026.11e.sqlite
python3 scripts/corpus_timeline.py --db /path/to/corpus_master.2026-11-29.v2026.11e.sqlite
python3 scripts/build_site.py
```

## Snapshot v2026.11f

Snapshot v2026.11f is v2026.11e with the incremental duplicate pass for the restored texts (see [harvest/README.md](../harvest/README.md#restored-texts-and-incremental-pass-snapshot-v2026-11f-2026-11-29)), built with `RQ_CORRECTIONS=harvest/corrections_2026-11f.json` and recounted with `--snapshot v2026.11f --dedup-changed harvest/dedup_changed_2026-11f.json`. A recount of a frozen record also rewrites its period from the texts left after deduplication: restore a curated period afterwards (done for estilometria-siglooro and fabulasmitologicas).

## Snapshot v2026.11g

Snapshot v2026.11g is v2026.11f plus the harvest of `artempire` (batch `renascor_2026-11g`, see [harvest/README.md](../harvest/README.md#batch-renascor_2026-11g-2026-11-30)). No duplicate flag of an earlier collection changes, so the recount needs no `--dedup-changed` list and only relabels the other records (`--snapshot v2026.11g`).

## Snapshot v2026.12a

Snapshot v2026.12a is v2026.11g plus the harvest of `lettres-catherine-de-medicis-1564-1566` (batch `renascor_2026-12a`, see [harvest/README.md](../harvest/README.md#batch-renascor_2026-12a-2026-12-02)). No duplicate flag of an earlier collection changes, so the recount only relabels the other records (`--snapshot v2026.12a`).

## Snapshot v2026.12b

Snapshot v2026.12b is v2026.12a plus the harvests of batch `renascor_2026-12b` (thirteen resources from the reviews of *Renaissance and Reformation*, see [harvest/README.md](../harvest/README.md#batch-renascor_2026-12b-2026-12-03)), deduplicated with the corpus-wide rule. Some older collections lose texts to the new editions, so the recount takes `--snapshot v2026.12b --dedup-changed harvest/dedup_changed_2026-12b.json`; the curated period of rhythmiccorpus-sga was restored afterwards.

## Snapshot v2026.12c

Snapshot v2026.12c is v2026.12b after a second duplicate pass for batch `renascor_2026-12b`, against the texts restored for v2026.11f (see [harvest/README.md](../harvest/README.md#restored-texts-in-the-local-index-snapshot-v2026-12c-2026-12-04)). The recount takes `--snapshot v2026.12c --dedup-changed harvest/dedup_changed_2026-12c.json`; the curated period of estilometria-siglooro was restored afterwards.

## Period graph

The graph uses deduplicated words from the same working snapshot. Recorded harvest years, which can themselves be inferred, remain separate from newly estimated dates. Dates are not consistently composition or publication dates. Other filters select catalogue collections, including all languages in a multilingual collection.

For missing Gutenberg years, the estimator reads the author lifespan from saved harvest metadata and checks it against the selected author's death-year evidence. A single complete lifespan wholly within 1450–1700 is accepted as a broad proxy for the underlying work. No ebook release dates, modern edition filename dates, arbitrary point dates or collection-wide date spans are substituted. Missing or conflicting lifespans and ranges crossing the scope are retained for review.

For display, estimated words are allocated equally per year across the lifespan, then aggregated by decade. Integer largest-remainder allocation preserves each text's exact word count, including 1700 in the last bin. This is a visual convention, not evidence that production was uniform or a statistical probability model. Estimated words appear in the same solid bars as recorded-year words; the methodology and hover labels explain their contribution. Catalogue coverage derived from these ranges is labelled approximate. Words without usable evidence stay unallocated; the frozen database and corpus totals remain unchanged.

Detailed estimated and unallocated word totals remain in the text-free audit; the page gives only a brief explanation that the graph is approximate. The period controls show a brief message only when the selected collections have no chronological corpus counts.

```bash
python3 scripts/corpus_timeline.py --db /path/to/corpus_master_FROZEN_2026-06-26.sqlite
python3 scripts/build_site.py
```

The text-free [period audit](../data/period_word_counts.json) conserves the complete corpus counts and records date-confidence labels, each inferred range, source metadata evidence and review reasons. The displayed graph covers only mapped catalogue collections; internal or excluded sources remain in the audit. Later collection censuses, restored pre-deduplication texts and collections without date evidence do not enter this graph. Regenerate the audit after changing `scripts/rq_families.json`; normal site builds need neither the private database nor its texts.

## Sefaria source census

```bash
python3 scripts/sefaria_catalogue.py --update-entry
python3 scripts/build_site.py
```

The census uses Sefaria’s API inventory and composition dates from official export indexes, with API fallback. It counts individual Hebrew source editions whose complete recorded composition-date range falls within 1450–1700, including repeated content. Generated merged copies and translations are excluded. Composition dates take precedence over later printing dates.

Downloads are cached locally. Re-running replays the cached sources; add `--refresh` to fetch fresh data. The text-free audit [data/sefaria_statistics.json](../data/sefaria_statistics.json) records retrieval dates, checksums, undated and boundary-crossing works, and works without a counted source edition. The separate June corpus contribution is preserved by later source and corpus refreshes.

## Licences and formats

Each record gives the edition text’s licence, independently of the catalogue metadata’s CC0 licence. Publisher evidence is stored in [scripts/rq_licenses_verified.json](../scripts/rq_licenses_verified.json). Legacy corpus `copyright_status` values are not licence evidence; unestablished rights appear as “Not stated”.

Encoding describes the richest publicly available text format. Internal XML used for search or storage does not establish an XML download. Record multiple downloadable formats in `data_formats` and official API documentation in `api_url`.

## Discovery and funding

The [weekly discovery agent](../agent/README.md) proposes candidates as pull requests for human review. See [CONTRIBUTING.md](../CONTRIBUTING.md) and the [schema guide](../schema/README.md).

The [CORDIS review](CORDIS_REVIEW.md) records the first search for missing EU-funded text collections. Its [metadata audit](../data/cordis_review_2026-10-09.json) preserves coverage, archive checksums, search expressions and candidate evidence. Review candidates before creating files in `data/entries`; the audit itself does not add catalogue records.

[.github/FUNDING.yml](../.github/FUNDING.yml) configures GitHub’s Sponsor button to link to [Ko-fi](https://ko-fi.com/clementgodbarge).

## Languages per entry

Multilingual entries harvested into the Renascor Corpus record how many texts and words each language contributes (`language_counts`); a language with three texts or fewer names them, from `scripts/isolated_titles.json`. Regenerate after changing `scripts/rq_families.json` or the titles file:

```
python3 scripts/language_breakdown.py --db /path/to/corpus_master.sqlite
python3 scripts/build_site.py
```

## Search visibility

The build supplies a canonical URL, sharing metadata and Dataset JSON-LD for the public CC0 catalogue (CSV, JSON and BibTeX downloads listed as `DataDownload`). The dataset description does not describe the unreleased Renascor Corpus. All records are readable in the initial HTML; JavaScript replaces this fallback after the interactive list renders successfully.

For LLM crawlers, the build also writes `llms.txt` (summary, scope, licence and links, per [llmstxt.org](https://llmstxt.org)) and `llms-full.txt` (the complete catalogue as Markdown, one line per resource) next to the page; `data.json` is fetched with default HTTP caching so repeat visits revalidate instead of re-downloading.

The canonical deployment URL is `SITE_URL` in `scripts/build_site.py`. Update it if hosting changes. The sitemap lists the single catalogue page: record fragments and filter combinations are not separate pages. It deliberately omits `lastmod` because data commit dates do not capture all page changes.

After deployment, submit `https://pantagrueliste.github.io/renascor/sitemap.xml` in Google Search Console and inspect the homepage with URL Inspection and the Rich Results Test. Dataset markup follows [Google’s dataset documentation](https://developers.google.com/search/docs/appearance/structured-data/dataset). Indexing and ranking remain search engine decisions.

GitHub Pages hosts this project under `/renascor/`. A robots.txt inside that directory would not control crawling; robots rules must live at the origin root (`https://pantagrueliste.github.io/robots.txt`). No project-level robots.txt is generated.
