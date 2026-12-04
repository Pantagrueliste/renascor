# October 2026 harvest

(The November 2026 harvest of `renascor_2026-11` — four TEITOK projects — reused the same helpers with `RQ_HARVEST_TAG=renascor_2026-11`; its dedup report is [duplicates_2026-11.json](duplicates_2026-11.json) and its per-resource reports [reports_2026-11.json](reports_2026-11.json). Only `cta-ancient-texts` and `cordican` became catalogue records; `cordina-north-america` and `nostoi` had no in-window texts and were moved to `review_pending` in [../data/rejected.json](../data/rejected.json). See [docs/MAINTENANCE.md](../docs/MAINTENANCE.md#snapshot-v202611) for snapshot v2026.11.)

The Renascor Corpus snapshot v2026.10 adds to the frozen June working corpus (v2026.06) the texts of the catalogued resources that it did not hold. This directory contains the code and the text-free records of that harvest. The texts themselves stay outside the repository, in `$RQ_ROOT/data/raw/renascor_2026-10/` (`RQ_ROOT` defaults to `../RQ` beside this repository).

## Contents

- `hlib.py`: helpers shared by the harvest scripts (polite fetching, caching, staging records in the RQ ingest format, report).
- `scripts/<id>.py`: one script per catalogue record, plus a few helpers for multi-step harvests. `HARVEST.md` gives the rules the scripts follow: period text only, one diplomatic version when several are offered, dates of the sources, partial harvests documented.
- `reports.json`: what was harvested for each record, its coverage and its known problems.
- `fingerprint.py`, `dedup.py`: duplicate detection against the frozen corpus and between harvested texts.
- `duplicates.json`: every harvested text found to duplicate another text, with the kind of match.
- `build_snapshot.py`: builds the snapshot database; `ingest.json` records what it ingested.

## Counting and deduplication

Texts are counted with the corpus's own tools (`rqfootprint.textstats`, the `ingest_texts` language normaliser, 1450–1700 window and filter for texts under 20 words). Duplicates follow the corpus policy: a harvested text is flagged `is_dup=1` when its normalised word sequence equals another text's, or when it is a near-copy (at least 80% of sampled five-word sequences in common) of a text from the same upstream files. Those are the same resource, or a corpus collection that took its texts from that resource: TextGrid_German for the TextGrid Repository, OpenEDGeS for the OpenEDGeS Bibles, Corpus Corporum for Poeti d'Italia in lingua latina. Independent editions or transcriptions of the same work stay counted as separate witnesses.

Two corrections were applied to the staging files after the harvest. Undated Hartlib Papers files are counted in the window, since Hartlib died in 1662. Three Lüne letters dated 1423-1438 are kept out of it. In the frozen corpus, nine undated texts of the Biblioteca Virtual Miguel de Cervantes turned out to be 18th-century works (Ramón de la Cruz, José Cadalso, Torres Villarroel); `dated_out_of_window.json` lists them with their dates, and `build_snapshot.py` records their year and takes them out of scope.

## Rebuilding

```bash
python3 harvest/scripts/<id>.py                      # for each record (network; cached files are reused)
python3 harvest/fingerprint.py index-rq rq_index.sqlite   # fingerprints of the frozen corpus
python3 harvest/fingerprint.py index-dirs rq_index.sqlite # corpus collections stored as whole raw files
python3 harvest/dedup.py rq_index.sqlite duplicates.json
python3 harvest/build_snapshot.py duplicates.json corpus_master.2026-10-27.v2026.10.sqlite
```

Then refresh the catalogue as described in [docs/MAINTENANCE.md](../docs/MAINTENANCE.md#snapshot-v202610).

## Not counted

Six records have no harvested count: 1641 Depositions (reCAPTCHA), Briefwisseling Constantijn Huygens and the Divisiekroniek (the Huygens server refuses automated clients), The Chymistry of Isaac Newton (robots.txt disallows the manuscript pages), CODEA+ 2022 (its licence forbids reuse in a corpus) and the Rostock matriculation portal (short name records, under the 20-word filter). Some other harvests are partial; `reports.json` and the record notes say which. The Records of the Parliaments of Scotland were harvested at the 20-second crawl delay of robots.txt, then at a faster rate agreed with the RPS team.

The Rostocker Urgichten repository puts its file downloads behind a bot check. Their 50 TEI files, listed through its open OAI-PMH interface, were downloaded once in a browser with `scripts/rostocker-urgichten.download.js` (pasted in the browser console on the repository page); `scripts/rostocker-urgichten.py` stages the saved file. The letter pages of Zwingli's correspondence, which the server refuses to scripted requests although its robots.txt allows them, were fetched the same way with `scripts/zwingli-briefe.download.js`. No bot check is bypassed by the harvest code.

## Standing rule: a renewed catalogue means a renewed corpus

Whenever new entries are added to `data/entries/`, their texts are harvested into the corpus in the same change set (tag `renascor_YYYY-MMx`), deduplicated, and a new snapshot is built, so the catalogue, the corpus and the Atlas never drift apart. Resources without a machine-readable source (bot walls, page-crawl only, auth-gated) stay catalogued but are recorded as "not counted" in the harvest reports, like the six records above.

## Batch renascor_2026-11b (2026-11-28)

Second November harvest: the 54 entries imported from the EMR (earlymodernweb.org) primary-sources list. Harvested with verified bulk sources: alice-thornton-books (GitHub edition branch, TEI), camenae-latin-texts (GitHub, TEI), pulter-project (GitHub, TEI, first rdg of each app), court-depositions-sw-england (verified zip), power-of-petitioning (TPOP CSV, GitHub/Zenodo), letters-of-philip-ii (CONTENTdm API), marinelives (MediaWiki API). Not harvested this pass (no verified bulk source): making-and-knowing-project, cullen-project (moved to data/rejected.json: 18th-century scope), and the page-crawl/bot-wall resources. Reports: `$RQ_ROOT/data/raw/renascor_2026-11b/<id>/report.json`.

```bash
RQ_HARVEST_TAG=renascor_2026-11b python3 harvest/scripts/<id>.py     # per resource
RQ_INDEX_DB=$RQ_ROOT/data/backups/corpus_master.2026-11-05.v2026.11.sqlite \
RQ_SKIP_TAGS=renascor_2026-10,renascor_2026-11 \
python3 harvest/fingerprint.py index-rq rq_index_v2026.11.sqlite
RQ_SKIP_TAGS=renascor_2026-10,renascor_2026-11 python3 harvest/fingerprint.py index-dirs rq_index_v2026.11.sqlite
python3 harvest/dedup.py rq_index_v2026.11.sqlite duplicates_2026-11b.json
RQ_BASE_DB=$RQ_ROOT/data/backups/corpus_master.2026-11-05.v2026.11.sqlite \
RQ_HARVEST_TAG=renascor_2026-11b python3 harvest/build_snapshot.py duplicates_2026-11b.json corpus_master.2026-11-28.v2026.11b.sqlite
python3 scripts/rq_statistics.py --db $RQ_ROOT/data/backups/corpus_master.2026-11-28.v2026.11b.sqlite --rq-root $RQ_ROOT --snapshot v2026.11b --source https://github.com/Pantagrueliste/renascor/blob/main/docs/MAINTENANCE.md
python3 scripts/language_breakdown.py --db ...   # same db
python3 scripts/corpus_timeline.py --db ...       # same db
python3 scripts/build_site.py
```

## Batch renascor_2026-11c (2026-11-29)

Third November harvest: the catalogue records still without a count after 11b — eight TEI records discovered between 9 and 23 November that had never been harvested, and the EMR records with a machine-readable source or public pages. Six harvest agents followed `HARVEST.md` with two overrides: a 300 MB cap per resource (the disk was nearly full) and robots.txt honoured for every host. 23 resources contributed in-window texts (32.6 million words before deduplication; 14,272 unique texts and 18.5 million unique words after it). Reports: `$RQ_ROOT/data/raw/renascor_2026-11c/<id>/report.json`; deduplication: [duplicates_2026-11c.json](duplicates_2026-11c.json).

Not counted, with the reason in each report: Mary Wroth's Poetry and KONDE (robots.txt disallows the whole site), COR2 (server unreachable on 2026-11-29; re-run its script), the Library of Digital Latin Texts (no edition composed 1450-1700 published yet), digiberichte and Art of Travel (bibliographic records only), Correspondence of William of Orange (HTTP 403), Early Print (the EEBO-TCP repositories are tens of GB; their texts are already in the corpus as the EEBO-TCP collections). machyn-chronicle turned out to duplicate the record machyn-provisioners-chronicle and was moved to `data/rejected.json`. After the harvest, the owner removed KONDE, the Library of Digital Latin Texts, digiberichte, Art of Travel, Correspondence of William of Orange and Primeros Libros (uncorrected OCR only) from the catalogue; their reasons are in `data/rejected.json`, and their harvest scripts are kept as a record of the attempt. On 29 November 2026 the owner also removed Opening the Geese Book (facsimile), Bibliothèque bleue and the Digital Quaker Collection (mostly after 1700) and the Elizabethan Star Chamber project (a finding aid), and three duplicates were merged into the records they repeat: camenae-latin-texts into camena, french-emblems-glasgow into glasgowemblems (its count of the 28 French books replaces the French emblems of the earlier harvest), making-and-knowing-project into edition-640. Their harvested texts stay in the corpus snapshot; the duplicated French emblem books and Ms. Fr. 640 entries are to be marked as duplicates in the next snapshot.

The fingerprint index of 11b (`fingerprint.py index-rq` with `RQ_SKIP_TAGS`) held only 9,250 of the 95,568 harvested texts kept in snapshot v2026.11b, because the staging files of the skipped tags are not read. `index_add_harvests.py` adds those texts before deduplicating, so that a new harvest is also compared with the earlier ones.

```bash
mv /tmp/rq_index_v2026.11.sqlite /tmp/rq_index_v2026.11b.sqlite        # the index built for 11b
python3 harvest/index_add_harvests.py /tmp/rq_index_v2026.11b.sqlite $RQ_ROOT/data/backups/corpus_master.2026-11-28.v2026.11b.sqlite \
    renascor_2026-10,renascor_2026-11,renascor_2026-11b
RQ_HARVEST_TAG=renascor_2026-11c python3 harvest/dedup.py /tmp/rq_index_v2026.11b.sqlite harvest/duplicates_2026-11c.json
RQ_BASE_DB=$RQ_ROOT/data/backups/corpus_master.2026-11-28.v2026.11b.sqlite RQ_HARVEST_TAG=renascor_2026-11c \
python3 harvest/build_snapshot.py harvest/duplicates_2026-11c.json $RQ_ROOT/data/backups/corpus_master.2026-11-29.v2026.11c.sqlite
python3 scripts/rq_statistics.py --db $RQ_ROOT/data/backups/corpus_master.2026-11-29.v2026.11c.sqlite --rq-root $RQ_ROOT --snapshot v2026.11c --source https://github.com/Pantagrueliste/renascor/blob/main/docs/MAINTENANCE.md
python3 scripts/language_breakdown.py --db ...   # same db
python3 scripts/corpus_timeline.py --db ...       # same db
python3 scripts/build_site.py
```

Records whose only size was a project-stated census (`resource_statistics`) and that are now harvested (Digital Quaker Collection, Letters of Philip II, Dulwich Manor Court Rolls) take their counts from the harvest; the census was removed.

## Batch renascor_2026-11d (2026-11-29)

Corrected harvests and owner decisions after the review of the EMR records. Seven resources are staged again from documented censuses, so that the corpus holds exactly the texts the catalogue counts (scripts and results in this directory): power-of-petitioning (the BHO transcriptions, 2,525 petitions, 2,148 dated 1573-1700, instead of the Zenodo abstracts), court-depositions-sw-england (the verbatim transcriptions only), pulter-project (manuscript readings, without the template file and XML comments), alice-thornton-books (semi-diplomatic text without encoders' comments and expansions), dulwich-manor-court-rolls (without the editor's summaries and notes), montaigne-project (the 1580 and 1588 editions added to the Bordeaux copy) and mpese (first harvest, 197 transcriptions, 190 dated). `build_snapshot.py` now replaces the rows of a resource staged again, and applies `corrections_2026-11d.json`: the French Emblems crawl is attached to `glasgowemblems` and its 21 books already held by the frozen GlasgowEmblems collection are marked as duplicates, the 857 Ms. Fr. 640 entries of making-and-knowing-project are marked as duplicates of Edition640, and the harvested collections of records removed from the catalogue (Bibliothèque bleue, Digital Quaker Collection) leave the scope. The fingerprint index was rebuilt from v2026.11c (`$RQ_ROOT/data/backups/rq_index_v2026.11d.sqlite`, durable), without the earlier rows of the replaced collections; deduplication: [duplicates_2026-11d.json](duplicates_2026-11d.json).

```bash
TAGS=renascor_2026-10,renascor_2026-11,renascor_2026-11b,renascor_2026-11c
SNAP=$RQ_ROOT/data/backups/corpus_master.2026-11-29.v2026.11c.sqlite
IDX=$RQ_ROOT/data/backups/rq_index_v2026.11d.sqlite
RQ_INDEX_DB=$SNAP RQ_SKIP_TAGS=$TAGS python3 harvest/fingerprint.py index-rq $IDX
RQ_SKIP_TAGS=$TAGS python3 harvest/fingerprint.py index-dirs $IDX
python3 harvest/index_add_harvests.py $IDX $SNAP $TAGS
sqlite3 $IDX "DELETE FROM sh WHERE doc IN (SELECT doc FROM docs WHERE collection IN ('Renascor_pulter-project', \
  'Renascor_alice-thornton-books','Renascor_dulwich-manor-court-rolls','Renascor_montaigne-project', \
  'Renascor_court-depositions-sw-england','Renascor_power-of-petitioning')); DELETE FROM docs WHERE collection IN (...same list...)"
RQ_HARVEST_TAG=renascor_2026-11d python3 harvest/scripts/<id>.py     # or <id>.11d.py / <id>-census.py --stage
RQ_HARVEST_TAG=renascor_2026-11d python3 harvest/dedup.py $IDX harvest/duplicates_2026-11d.json
RQ_BASE_DB=$SNAP RQ_HARVEST_TAG=renascor_2026-11d RQ_CORRECTIONS=harvest/corrections_2026-11d.json \
python3 harvest/build_snapshot.py harvest/duplicates_2026-11d.json $RQ_ROOT/data/backups/corpus_master.2026-11-29.v2026.11d.sqlite
```

## Corpus-wide duplicate pass (snapshot v2026.11e, 2026-11-29)

The fingerprint index used by every deduplication so far was partly wrong. `fingerprint.py` kept only the letters a-z, so Arabic, Hebrew, Greek or Cyrillic texts were fingerprinted on the Latin words of their metadata alone; and it resolved corpus rows to raw files by a name cut at its first dot, taking the first candidate from any collection, or a `.DS_Store` file, so that thousands of texts were fingerprinted with another text. Both are fixed: letters of every script are kept, and a row is resolved only from its own staging record, its recorded path or a file of the same whole name in its collection's folder; anything else is listed as unresolved (`$RQ_ROOT/data/backups/rq_index_v2026.11d.sqlite.unresolved.json`, about 17,800 rows whose raw files are not on this machine, among them most Wikisource Bibles, the Sonetos del Siglo de Oro and the Mazarinades).

On the rebuilt index, `cross_dedup.py` measured duplicate pairs across the whole corpus and `resolve_dups.py` applied the owner's rules ([DECISIONS](../docs/DECISIONS.md#duplicates-across-collections-29-november-2026); policy [dedup_policy_2026-11-29.json](dedup_policy_2026-11-29.json), decisions [dedup_resolved_2026-11-29.json](dedup_resolved_2026-11-29.json)): 7,793 texts (42.5 million words) are marked as duplicates, and 19 texts ingested twice keep one row. Largest flows: DraCor English plays to EEBO-TCP, EMED to EEBO-TCP, TextGrid to DiBiLit and the DTA, CAMENA and CroALa against Corpus Corporum, the three online Shakespeares. 559 editor's texts (2.2 million words) stay beside a much larger aggregator text that contains them. The deduplicated corpus falls from 234,473 texts and 2,248 million words to 226,661 texts and 2,205 million words.

```bash
TAGS=renascor_2026-10,renascor_2026-11,renascor_2026-11b,renascor_2026-11c,renascor_2026-11d
SNAP=$RQ_ROOT/data/backups/corpus_master.2026-11-29.v2026.11d.sqlite; IDX=$RQ_ROOT/data/backups/rq_index_v2026.11d.sqlite
RQ_INDEX_DB=$SNAP RQ_SKIP_TAGS=$TAGS python3 harvest/fingerprint.py index-rq $IDX
RQ_SKIP_TAGS=$TAGS python3 harvest/fingerprint.py index-dirs $IDX
python3 harvest/index_add_harvests.py $IDX $SNAP $TAGS
python3 harvest/cross_dedup.py $IDX $SNAP $RQ_ROOT/data/backups/cross_dedup_v2026.11d.json
python3 harvest/resolve_dups.py $RQ_ROOT/data/backups/cross_dedup_v2026.11d.json harvest/dedup_policy_2026-11-29.json harvest/dedup_resolved_2026-11-29.json $IDX
# harvest/corrections_2026-11e.json = the mark_dup lists of dedup_resolved, plus repeated_rows
RQ_BASE_DB=$SNAP RQ_HARVEST_TAG=renascor_2026-11e RQ_CORRECTIONS=harvest/corrections_2026-11e.json \
python3 harvest/build_snapshot.py empty.json $RQ_ROOT/data/backups/corpus_master.2026-11-29.v2026.11e.sqlite
```

Heavy steps accept `RQ_WORKERS` (default 8); on a laptop, `RQ_WORKERS=3 taskpolicy -c background nice -n 19 ...` keeps the fans quiet.

## Restored texts and incremental pass (snapshot v2026.11f, 2026-11-29)

About 17,800 corpus rows had no raw file on the maintainer's laptop, so the pass of v2026.11e could not compare them. Their texts were restored from two backups: the per-collection Parquet files of snapshot v2026.10 on the external disk Pollux (`RQ-backup/2026-10-14/corpus_private/v2026.10/`, the exact text of each row; 14,372 rows) and, for rows missing there, the archives read by the Atlas NER pipeline on Hypatia (`renascor-atlas-data/ner/layer_v1/archive_in`, checksums verified; 693 rows, matched by file name and accepted only when the word count agrees within 3%, `restore_raw_staging.py`). They are written as staging records (`$RQ_ROOT/data/raw/restored_pollux/restored.jsonl`, `restored_hypatia/_staging/restored_complement.jsonl`). 2,683 rows remain without a text anywhere ([unresolved_raw_2026-11-29.json](unresolved_raw_2026-11-29.json): part of Liber Liber, 189 Wikisource Bibles, SENIE, ReF, the Latin Library...).

The pass ran on Hypatia ([slurm/dedup_incremental.sbatch](slurm/dedup_incremental.sbatch), 6 minutes on 16 cores): `add_restored_docs.py` adds the restored texts to the v2026.11d index, `cross_dedup.py` with `RQ_ONLY_DOCS` finds the duplicates that involve them in both directions, and `resolve_dups.py` applies the same policy. 1,845 texts (11.9 million words) are marked as duplicates ([dedup_resolved_restored_2026-11-29.json](dedup_resolved_restored_2026-11-29.json), [corrections_2026-11f.json](corrections_2026-11f.json)). The deduplicated corpus holds 224,816 texts and 2,194 million words.

## Batch renascor_2026-11g (2026-11-30)

One resource: `artempire`, the database of the ERC project ArtEmpire (Universidad Pablo de Olavide). Its site has no robots.txt and reads its records from a JSON service that needs no login; `scripts/artempire.py` lists the 3,352 historical documents in one request and fetches each record at one request per second. Only the transcription field is staged (the summaries are modern): 1,498 documents have one, 1,494 of them dated 1450–1700 (559,450 words). The database marks most transcriptions as partial. The batch is staged in `$RQ_ROOT/data/raw/renascor_2026-11g/artempire/`; the record carries the size of the resource in `resource_statistics`.

Deduplication ran against the fingerprint index of v2026.11d ([duplicates_2026-11g.json](duplicates_2026-11g.json)); the texts restored for v2026.11f are not in the local copy of that index and were not compared. 73 texts under 20 words are filtered out; of the 1,421 others, none matches a text of another collection and 9 repeat another ArtEmpire record (3 exact, 6 near) and are marked `is_dup=1`. Snapshot v2026.11g is v2026.11f plus these rows: 1,412 unique texts and 552,289 unique words added, for a deduplicated corpus of 226,228 texts and 2,194 million words.

```bash
RQ_HARVEST_TAG=renascor_2026-11g python3 harvest/scripts/artempire.py
RQ_HARVEST_TAG=renascor_2026-11g python3 harvest/dedup.py $RQ_ROOT/data/backups/rq_index_v2026.11d.sqlite harvest/duplicates_2026-11g.json
RQ_BASE_DB=$RQ_ROOT/data/backups/corpus_master.2026-11-29.v2026.11f.sqlite RQ_HARVEST_TAG=renascor_2026-11g \
python3 harvest/build_snapshot.py harvest/duplicates_2026-11g.json $RQ_ROOT/data/backups/corpus_master.2026-11-30.v2026.11g.sqlite
```

## Batch renascor_2026-12a (2026-12-02)

One resource: `lettres-catherine-de-medicis-1564-1566`, the letters of Catherine de Médicis during the royal tour of France (Beatrice Mundo, Université Gustave Eiffel). One page of the site holds the 433 letters; `scripts/lettres-catherine-de-medicis-1564-1566.py` fetches it in one request and keeps the address line and the paragraphs of each letter (120,988 words). Two letters have no year and are counted in the window, as part of the 1564–1566 journey.

Deduplication ran against the fingerprint index of v2026.11d ([duplicates_2026-12a.json](duplicates_2026-12a.json)); the texts added since that index are not compared. No letter matches a text of another collection; one repeats another letter of the same resource and is marked `is_dup=1`. Snapshot v2026.12a is v2026.11g plus these rows: 432 unique texts and 120,830 unique words added.

```bash
RQ_HARVEST_TAG=renascor_2026-12a python3 harvest/scripts/lettres-catherine-de-medicis-1564-1566.py
RQ_HARVEST_TAG=renascor_2026-12a python3 harvest/dedup.py $RQ_ROOT/data/backups/rq_index_v2026.11d.sqlite harvest/duplicates_2026-12a.json
RQ_BASE_DB=$RQ_ROOT/data/backups/corpus_master.2026-11-30.v2026.11g.sqlite RQ_HARVEST_TAG=renascor_2026-12a \
python3 harvest/build_snapshot.py harvest/duplicates_2026-12a.json $RQ_ROOT/data/backups/corpus_master.2026-12-02.v2026.12a.sqlite
```

## Batch renascor_2026-12b (2026-12-03)

Sixteen resources found in the digital-resource reviews of *Renaissance and Reformation / Renaissance et Réforme*. Thirteen are harvested, one script each in `scripts/`: `ahct-comedias`, `calderon-digital`, `digging-into-early-colonial-mexico`, `digital-splitleaf-psalter`, `french-renaissance-paleography`, `furnace-and-fugue`, `italian-paleography-newberry`, `italian-women-writers`, `kit-marlowe-project`, `shakespeare-quartos-archive`, `tasso-in-music`, `thomason-newsbooks` and `who-were-the-nuns`. Three are catalogued without counts: `teatro-clasico-espanol-bvmc` (its pages sit behind a bot check; the script stages nothing), `leonardo-da-vinci-treatise-on-painting` (its transcription pages did not open) and `epistolart` (its database stopped answering after 118 of about 1,300 records; the 22 letters read are kept aside in `staging.partial.jsonl` and not counted).

This batch uses the corpus-wide rule of 29 November 2026 rather than `dedup.py`: the new texts are added to a copy of the v2026.11d fingerprint index together with the harvests of v2026.11g and v2026.12a (`index_add_harvests.py`), `cross_dedup.py` with `RQ_ONLY_DOCS` measures the pairs that involve them in both directions, and `resolve_dups.py` applies the same policy ([dedup_resolved_2026-12b.json](dedup_resolved_2026-12b.json)). 1,321 texts (461,358 words) are marked, most of them exact repeats inside Tasso in Music (the same poem in several musical settings). Eleven texts of older collections give way to the new editions, among them five Gutenberg plays covered by comedias.org and fourteen Interregnum acts held in Thomason's newsbooks ([corrections_2026-12b.json](corrections_2026-12b.json), [dedup_changed_2026-12b.json](dedup_changed_2026-12b.json)). 86 new texts lie inside a larger aggregator text that they cover by less than half (65 Tasso poems in Biblioteca italiana volumes, 18 comedias.org plays in Estilometría files); both stay, and the overlap is listed. The texts restored for v2026.11f are not in the local index and were not compared. Snapshot v2026.12b holds 232,463 texts and 2,207,370,244 words, 5,803 texts and 13,141,385 words more than v2026.12a.

```bash
TAG=renascor_2026-12b; B=$RQ_ROOT/data/backups
RQ_HARVEST_TAG=$TAG python3 harvest/scripts/<id>.py
RQ_BASE_DB=$B/corpus_master.2026-12-02.v2026.12a.sqlite RQ_HARVEST_TAG=$TAG python3 harvest/build_snapshot.py empty.json prov.sqlite
cp $B/rq_index_v2026.11d.sqlite $B/rq_index_v2026.12b.sqlite
python3 harvest/index_add_harvests.py $B/rq_index_v2026.12b.sqlite prov.sqlite renascor_2026-11g,renascor_2026-12a,$TAG
# new_docs.json = the index doc ids of the collections of this batch
RQ_ONLY_DOCS=new_docs.json python3 harvest/cross_dedup.py $B/rq_index_v2026.12b.sqlite prov.sqlite $B/cross_dedup_v2026.12b.json
python3 harvest/resolve_dups.py $B/cross_dedup_v2026.12b.json harvest/dedup_policy_2026-11-29.json harvest/dedup_resolved_2026-12b.json $B/rq_index_v2026.12b.sqlite
# harvest/corrections_2026-12b.json = the mark_dup lists of dedup_resolved; applied after the new rows are in
RQ_BASE_DB=prov.sqlite RQ_HARVEST_TAG=none RQ_CORRECTIONS=harvest/corrections_2026-12b.json \
python3 harvest/build_snapshot.py empty.json $B/corpus_master.2026-12-03.v2026.12b.sqlite
```

## Restored texts in the local index (snapshot v2026.12c, 2026-12-04)

The texts restored for v2026.11f had been compared on another machine, with its own copy of the fingerprint index, so the local index used for later batches did not hold them. `add_restored_docs.py` adds them to the local index of v2026.12b (15,064 texts), and the texts of batch `renascor_2026-12b` are compared again with the same rule ([dedup_resolved_2026-12c.json](dedup_resolved_2026-12c.json)). 58 more texts (694,809 words) are marked: older copies of comedias.org plays in Estilometría, DraCor Calderón, BibCerTxt and Wikisource give way to the editor's text, and 13 comedias.org plays already held in BibCerTxt are marked in turn ([corrections_2026-12c.json](corrections_2026-12c.json), [dedup_changed_2026-12c.json](dedup_changed_2026-12c.json)). Snapshot v2026.12c holds 232,405 texts and 2,206,675,435 words. Later batches compare against this complete index.

```bash
B=$RQ_ROOT/data/backups
python3 harvest/add_restored_docs.py $B/rq_index_v2026.12b.sqlite restored_docs.json \
  RESTORED.jsonl RESTORED_COMPLEMENT.jsonl   # the staging records of the restored texts (see above)
RQ_ONLY_DOCS=new_docs.json python3 harvest/cross_dedup.py $B/rq_index_v2026.12b.sqlite $B/corpus_master.2026-12-03.v2026.12b.sqlite $B/cross_dedup_v2026.12c.json
python3 harvest/resolve_dups.py $B/cross_dedup_v2026.12c.json harvest/dedup_policy_2026-11-29.json harvest/dedup_resolved_2026-12c.json $B/rq_index_v2026.12b.sqlite
RQ_BASE_DB=$B/corpus_master.2026-12-03.v2026.12b.sqlite RQ_HARVEST_TAG=none RQ_CORRECTIONS=harvest/corrections_2026-12c.json \
python3 harvest/build_snapshot.py empty.json $B/corpus_master.2026-12-04.v2026.12c.sqlite
```
