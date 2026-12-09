# RS03A — Scottish voice dataset audit

Audited locally on **9 December 2026**. RS03A is complete as an audit and preparation milestone. The library passes structural validation; the recordings need owner listening and transcript review before being called training-ready. The existing **500 prompts, original 30, all 21 recording records and all 42 WAV/spool files are preserved**. Eight optional prompt replacements are proposed, not applied. No recording, playback, training, conversion, master editing, deletion, commit, push or publication was performed.

## 1. Actual library, loading and database

The source is [the local prompt JSON](../gregg/studio/prompts.json), loaded by `gregg.studio.store.load_prompts()` when the studio starts. An already open studio retains its in-memory list. SQLite under `private/studio/studio.sqlite3` is canonical for recordings, transcripts and progress. Schema version **3** passes SQLite integrity and foreign-key checks.

| Check | Result |
| --- | --- |
| Prompt count / unique IDs | **500 / 500** |
| Original IDs and order | `rs01-01` through `rs01-30`, unchanged |
| New IDs and order | `scot-0031` through `scot-0500`, contiguous and unique |
| Original wording and categories | All 30 match the checked-in HEAD library and the pre-audit snapshot |
| Recording statuses | **14 accepted, 7 retained retakes**; no unfinished captures |
| Other tables | 9 sessions, 8 settings, 1 calibration; 0 derivatives, 0 review-later notes |
| Recording-to-prompt linkage | All 21 rows resolve to the same ID, original text and category; zero mismatches |
| Accepted coverage | `rs01-01`–`rs01-14`: 14 unique prompts, **2.8%** of the library |
| Protected wording | All original 30 plus any prompt associated with any recording status; currently 30 protected IDs |

Canonical JSON SHA-256, using sorted keys, compact separators and UTF-8 without ASCII escaping:

```text
Original 30: b62a9d12b8862cee0ffa283988f75f7650d8849f24567b3f50349184facb5f87
All 500:     171f0428cf4421f4398ae07c8432194d01830d7d80563e4cfcee2efb9d86cd41
```

The all-500 hash identifies the audited version; it does not certify phonetic balance. No prompt JSON changes were made during RS03A. The earlier 470-prompt expansion remains existing local work.

## 2. Restart and preservation checks

Saved zero-based `prompt_index=14` resolves to **prompt 15 / 500, `rs01-15`**. There is no pending review-resume recording. A **private metadata-only SQLite clone** was opened and closed twice with the actual studio window, offscreen, with device discovery, microphone capture and playback mocked. Both launches restored prompt 15, showed 14 accepted clips and remained idle. No voice files were copied for this check. Synthetic tests separately cover corrected-transcript review resume and crossing original prompt 30 into prompt 31.

The real database was opened with SQLite `mode=ro`, `query_only=ON` and transaction snapshots. `Store` and `Controller` were never constructed against the owner's database, because those classes can migrate metadata or create sessions. Before/after comparisons cover every row in all six application tables, schema version, and SHA-256 hashes of **all 42 WAV/spool files**, including retakes. They match the start-of-RS03A snapshot. No concurrent source changes were detected.

## 3. Sentence quality, duplicates and reading duration

All 500 sentences were screened for normalised exact duplication, near text, length, punctuation, repeated phrases and initial-sound bursts, with a desk review of phrasing. **Zero exact duplicate groups, zero near-text candidates and zero blocking grammatical/mechanical problems were identified.** This is a review finding, not a formal grammar or semantic-uniqueness certification.

Normalisation uses Unicode NFKC, case folding, apostrophe removal and word tokens; hyphen/space and straight/curly apostrophe variants group together. The near screen requires character similarity at least **0.82**, token-set Dice at least **0.70**, and character-length ratio at least **0.70**. It can miss paraphrases and repeated themes. A supplementary looser lexical screen also found no high-overlap pairs.

| Text measure | Result |
| --- | ---: |
| Tokenised words, whole library | **8,210** |
| Words per prompt: minimum / median / mean / maximum | **12 / 16 / 16.42 / 21** |
| Text-only reading time at 120 / 150 / 180 words per minute | **68.4 / 54.7 / 45.6 minutes** |
| Per-prompt range across 120–180 words per minute | **4.0–10.5 seconds** |
| Over 24 words, roughly 12s at 120 words per minute | **0** |
| Short prompts below 10 words / multi-sentence turns | **0 / 0** |
| Final punctuation | **440 full stops, 60 question marks** |

These duration estimates exclude setup, retakes and pauses. Number/place-name readings can take longer. They are neither delivery-speed targets nor measured usable speech; the current recordings average considerably less detected activity per take.

Findings worth addressing selectively:

- **Rhythm and openings:** 158 prompts start with “The” (31.6%), 69 with “We”, and 66 with “I”. Similar-length declarative clauses dominate. Contractions and connected clauses are present, but short acknowledgements, tag questions and multi-sentence turns are scarce. The two rhythm proposals below improve this modestly without rebuilding the collection.
- **Themes:** domestic objects, small/old items and photographs recur. For example, “photograph” occurs in 19 prompts. This is thematic similarity rather than an exact duplicate, but the library should not be described as 500 unrelated topics.
- **Potential phonetic awkwardness:** `scot-0098` has the small/silver/spoon/slipped sequence. It is grammatical, but may invite a tongue-twister delivery; a replacement is proposed.
- **Intentional repetition:** `scot-0388` repeats “the quiet carriage” as its joke. Retain it; this is not an accidental duplicate sentence.
- **Proper names:** unfamiliar distant places can reduce natural delivery. Owner familiarity should govern the optional Fife substitutions. Do not change a recorded prompt to repair a reading; retain its original text and document the actual spoken transcript.

## 4. Scottish English and possible Fife coverage

There is no single prescribed Scottish accent here. Regional and local variation includes differences within Fife, including East Neuk and west Fife communities. The owner's own speech is the target; a possible Fife accent has not been diagnosed from this audit. [Scots Language Centre: East Central North](https://www.scotslanguage.com/n/41).

Rhotic realisations, pre-R vowels and vowel-length patterns vary by speaker. Fir/fern/fur can be useful lexical probes without requiring a particular merger or distinction. Scottish vowel-length environments include voiced fricatives, /r/ and morphological boundaries; ordinary contexts can sample them without asking the speaker to exaggerate length. [Stuart-Smith, “Scottish English: phonology”, especially the vowel and rhotic discussion](https://api.pageplace.de/preview/DT0400.9783110197181_A19971649/preview-9783110197181_A19971649.pdf).

The following are **counts of prompts containing selected spelling cues**, not exhaustive phone inventories or observed sound contrasts. Accepted counts use stored transcripts. A zero means none of the selected words occurred, not that the sound is acoustically absent.

| Coverage probe | Library prompts | Accepted transcripts | Assessment |
| --- | ---: | ---: | --- |
| Post-vocalic R candidates, e.g. car/door/work | 130 | 4 | Broad opportunities; no prescribed rolled R or R strength |
| Pre-R KIT / DRESS / STRUT cue sets | 37 / 7 / 8 | 0 / 1 / 0 | Many KIT hits are “first”; fir occurs once, fern/fur are absent |
| FLEECE / KIT cue sets | 50 / 10 | 1 / 0 | Both broader sets occur; ship/sheep themselves are absent |
| DRESS / TRAP cue sets | 17 / 27 | 2 / 1 | Ordinary contexts present; no forced pen/pan-style contrast |
| FOOT / GOOSE / STRUT cue sets | 33 / 38 / 22 | 1 / 1 / 1 | Include put/wood/room/spoon contexts; retain the owner's natural vowel system |
| Vowel-length contexts: voiced fricatives / comparison stops / morpheme boundary | 27 / 15 / 2 | 1 / 0 / 0 | Morphological examples are sparse; bead/sleeve proposal adds contexts, not a controlled acoustic test |
| Consonant clusters, e.g. first/next/street/asked | 79 | 0 | Available in the library; selected cluster cues under-recorded |
| WH / W cue sets | 99 / 20 | 1 / 1 | Both spellings present; do not force a distinction the owner does not use |
| Loch/lochs | 3 | 1 | Existing opportunities; no instruction to force a fricative |
| Everyday household vocabulary | 76 | 3 | Good lexical presence; broaden delivery and topics during collection |

There are 60 question-category prompts and 60 question endings. Requests and information questions are present, but tag-question rhythm merits the small proposal below. Connected speech appears through contractions, function words and clauses; this audit does not measure linking, reductions, glottal variants, stress or intonation acoustically. It does not establish comprehensive FACE/GOAT/PRICE/MOUTH or other vowel coverage. A later phone/stress annotation and listening pass may refine coverage after there is more accepted speech.

Existing place cues include Fife, Kirkcaldy, Dunfermline, Cupar, Auchtermuchty, Culross, Crail, Pittenweem, Anstruther and St Andrews, each once. Kirkcaldy/Dunfermline already occur in accepted original `rs01-13`. Glenrothes, Leven and Methil are absent; optional replacements introduce them. Place-name spelling is a lexical opportunity, not evidence of a Fife accent. Read naturally; retain personal mergers, variants and familiar local pronunciations. Do not imitate stereotyped Scots spelling or alter the voice to satisfy the category label “phonetic diversity”.

## 5. Targeted proposals — no changes applied

[Machine-readable proposals](RS03A_PROMPT_PROPOSALS.json) include current-wording hashes and reasons. All eight IDs are new, unrecorded prompts in the live snapshot, including **no retake/review association**. An in-memory validation preserves 500 prompts, the original 30 and every category total, with no exact or near-text candidate duplicates. Original wording remains in the library; the hash guard detects stale proposals. Recheck the live database immediately before any later approved application, because an owner might record one in the meantime.

| ID | Proposed wording | Justification |
| --- | --- | --- |
| `scot-0098` | I watched the ship pass the field where the sheep were grazing near the shore. | Add ship/sheep contexts; remove the initial-sound burst |
| `scot-0101` | Her fur-lined coat brushed the fern as she reached beneath the fir tree. | Sample fir/fern/fur contexts with no prescribed distinction |
| `scot-0141` | Leave the green bead beside the sleeve, and I'll finish the stitching later. | Add vowel-length-relevant stop/fricative contexts |
| `scot-0166` | I pulled on my boots and put the full bag beside the door. | Broaden everyday FOOT/GOOSE contexts |
| `scot-0147` | We'll meet in Leven, then drive through Methil to see your aunt. | Optional familiar Fife locations; replaces distant-place reading |
| `scot-0240` | I left the keys in Glenrothes, so we'll stop there before heading towards Lochgelly. | Optional Fife route in connected speech |
| `scot-0031` | That's fine. I'll give you a ring when I get back to the house. | Short acknowledgement followed by a longer phrase |
| `scot-0233` | You'll bring the keys, won't you? I'd like to open the hall before everyone arrives. | Tag question and a second sentence |

These are modest substitutions, not a claim of complete phonetic balancing. The owner should decide whether the local names and wording feel natural. An associated recording of **any status** makes that ID ineligible for rewriting, regardless of whether the audio will eventually be used for training.

## 6. Read-only recording health and duration

All **14 accepted masters are intact, mono 48kHz PCM24 WAVs**. No accepted file is missing or corrupt. Total WAV time is **77.504s (1m17.504s)**; energy-based estimated speech activity is **58.920s**. Retakes and derivatives are excluded from these accepted totals. There are no derivatives in this database.

| Distribution, seconds | Min | P10 | Q1 | Median | Q3 | P90 | Max |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Accepted WAV duration | 4.395 | 4.678 | 5.019 | 5.227 | 6.171 | 6.434 | 7.509 |
| Estimated speech activity | 3.480 | 3.728 | 4.015 | 4.081 | 4.465 | 4.778 | 5.140 |

| Category | Library | Accepted unique prompts | WAV seconds | Estimated speech seconds |
| --- | ---: | ---: | ---: | ---: |
| Conversation | 100 | 4 | 20.736 | 15.328 |
| Phonetic diversity | 100 | 4 | 24.107 | 18.583 |
| Places | 60 | 5 | 27.499 | 20.987 |
| Questions | 60 | 1 | 5.163 | 4.023 |
| Numbers and dates | 60 | 0 | 0 | 0 |
| Technical | 45 | 0 | 0 | 0 |
| Storytelling | 45 | 0 | 0 | 0 |
| Dry humour | 30 | 0 | 0 | 0 |
| **Total** | **500** | **14** | **77.504** | **58.920** |

Rows are rounded independently. **14/14 transcripts are populated and match their original prompt after normalisation; none are recognised placeholders.** This checks metadata completeness only. Default prompt text can remain present even after a missed word, hesitation or changed reading. Actual spoken correspondence remains unverified: no playback, ASR or forced alignment was performed.

Signal findings from fresh read-only analysis:

- **14/14 below the peak and activity-RMS guides.** Median peak **−21.38dBFS**, range −31.14 to −16.03. Median estimated activity RMS **−37.82dBFS**, range −46.30 to −33.67. Whole-clip median RMS is −38.66dBFS. The unchanged default guides are peak −12 to −6 and activity RMS −24 to −18dBFS.
- Fresh and saved advice agree: **13 “Retake recommended”, 1 “Review recommended”**. All 14 were accepted with an override. These advisory thresholds do not prove that a quiet recording is unusable; no acceptance state was changed.
- **0 clips with near-full-scale samples**, 0 DC-offset warnings, 1 clip with a long internal pause, 3 with possible digital gaps, and 5 with more than 0.8s of trailing quiet. Flags can overlap. A gap flag is not a diagnosis of lost speech; listen before deciding.
- Median estimated quiet-frame level **−83.42dBFS** and estimated SNR **46.02dB**, with SNR minimum 19.29dB. Very low digital quiet-frame levels can reflect headset/driver gating or processing. These estimates do not certify room noise, echo, distortion, effective hardware resolution or overall voice quality.

The existing analysis uses 20ms energy windows, adaptive quiet/activity gates and short hangover; long-pause and digital-gap checks are heuristic. No speech recogniser or acoustic accent classifier is involved. The saved calibration can help interpretation but does not establish that the hardware setup was identical for every take.

Private per-clip measurements and identifiers are in [the local health sheet](../private/rs03a/final-2026-12-09/HEALTH.md), with [aggregate JSON](../private/rs03a/final-2026-12-09/health-summary.json) and the fuller private `audit.json`. Those files are ignored local artifacts, not repository deliverables for publication. Keep all existing masters. Resolve signal advice and exact words by listening before reference selection or training export.

## 7. Training/evaluation separation

A **proposal-only** split groups connected families before assigning roles:

1. Every prompt ID joins all its recording rows, including retakes, review/error states and accepted takes.
2. Derived audio joins its parent recording even when trimming changes PCM bytes.
3. Equal normalised library/original/actual transcript text joins families across IDs. Detected near-text candidates also join conservatively.
4. Identical decoded PCM payloads join families across filenames and labels. Paths escaping the private studio root are reported.
5. A configured personal conditioning reference is forced into training. Future reference selection must likewise use training groups; evaluation audio must not condition the model.

For this snapshot the proposal has **450 training / 50 evaluation prompt identities**. Evaluation categories are conversation 10, phonetic diversity 10, places 6, questions 6, numbers/dates 6, storytelling 5, technical 4, humour 3. Of today's accepted clips, **13 fall in training and 1 in evaluation**. This is too little accepted evaluation speech for a representative quality judgement. No training manifest, model input codes or training audio were exported; the private split JSON is explicitly labelled a proposal.

The split validator finds **zero known identity/text/PCM/family crossings**. Tests deliberately introduce retake/trim crossings, duplicate actual transcripts, equal PCM under different labels, near-text pairs, and missing frozen assignments; each is grouped or rejected. Adding a retake or derivative alone does not move its prompt's role. Actual derivatives are absent, so their behaviour is verified using synthetic fixtures.

A supplementary read-only check compares Studio labels with the **nine local synthesis evaluation turns**, their sentence spans, and **29 legacy metadata rows** across `metadata.csv` (21), `metadata_val.csv` (4) and `metadata-export.csv` (4): **zero normalised exact cross-source matches and zero near-text candidates**. This does not validate the legacy corpus's own internal splits, nor authorise merging it. Existing evaluation/benchmark files were not modified.

Before later export, approve any wording changes, verify actual transcripts, select any conditioning reference, then review and freeze the grouped split and source hashes. Validate new/changed labels against the frozen assignment; conflicting connections require a conscious regrouping decision, not silent reshuffling. Number readings, abbreviations, paraphrases, processed copies without provenance and external corpora can escape lexical/PCM matching. No global semantic or near-audio leakage guarantee is claimed. A separate session holdout may also be useful for checking setup drift; the present proposal establishes prompt/transcript separation only.

## 8. Privacy and reproducibility

All detailed audit metadata, per-clip IDs, source tables, hashes and the metadata-only restart clone remain beneath ignored **`private/rs03a/`**. `git check-ignore` confirms protection; `git ls-files` lists no current private files, WAVs, spools or SQLite databases. The report contains aggregates and already-local synthetic library sentences, not private recording transcripts or audio copies. Voice data was not uploaded or sent to an external service; research used generic phonology queries only.

Git ignore is accidental-staging protection, not encryption or control of system backups. The existing [historical voice exposure report](GIT_VOICE_EXPOSURE.md) still applies; this milestone did not inspect or rewrite historical blobs. No public voice copy was created.

The new [read-only audit module](../gregg/studio/dataset_audit.py) writes only to a **new directory beneath `private`**, outside the Studio data directory; it refuses existing outputs. Example for a future fresh snapshot:

```powershell
./.venv-studio/Scripts/python.exe -m gregg.studio.dataset_audit --output-dir private/rs03a/next-review --proposals docs/RS03A_PROMPT_PROPOSALS.json
```

It reads the database without migration, recomputes measurements without saving them into recording rows, checks preservation, and writes `audit.json`, `health-summary.json`, `HEALTH.md` and `split-proposal.json`. Exit 0 means structural/preservation checks passed, **not** that listening, transcript alignment or all signal advice passed. Output includes potentially sensitive metadata and must stay private. Supplementary restart and external-label results for this run sit alongside those files.

Focused verification passed: **17 RS03A audit tests + 4 prompt-expansion/resume tests**, Ruff and whitespace checks. The two-launch metadata-clone check also passed. Tests use synthetic temporary audio and mocked capture/playback; there was no microphone activation, screenshot testing or model execution. No dependencies were installed. Source-row and all-file hash preservation was checked again after verification.

## 9. What to record next and owner decisions

1. **Review setup before bulk collection.** Listen to a few existing originals at a consistent comfortable playback level, checking quiet consonants, digital gaps, background artifacts and exact words. Compare a few new takes using familiar sentences while adjusting microphone position or supported input gain if needed. Use the same natural speaking voice; do not strain or chase RMS by speaking unnaturally. Keep the old takes. Do not normalise or overwrite masters to hide the difference.
2. **Finish the original pilot:** `rs01-15`–`rs01-16` questions, `rs01-17`–`rs01-20` numbers/dates, `rs01-21`–`rs01-24` technical, `rs01-25`–`rs01-27` storytelling, and `rs01-28`–`rs01-30` humour. These fill the four currently empty recorded categories. Confirm each transcript against what was actually said before acceptance. Break into comfortable sessions.
3. **Approve or decline the eight proposals before recording their IDs**, especially nearby `scot-0031`. Choose Fife names only if familiar and natural. Until that decision, a varied unrecorded batch is `scot-0038` conversation, `0032` sound contexts, `0033` question, `0034` numbers, `0035` places if familiar, `0036` story, `0037` technical and `0040` humour. The original library remains usable if all proposals are declined.
4. **Review again around 30 and 100 accepted originals**, using actual usable speech, checked transcripts, category coverage and session consistency. Broaden under-recorded contexts rather than only repeating place sentences. Freeze a representative evaluation set before any future model preparation. Five hundred accepted prompts is a collection target, not an automatic fine-tuning readiness gate.

Owner decisions remain: whether the existing quiet clips are acceptable after listening or merit preserved retakes; which setup sounds natural and clean; whether to accept the eight wording proposals and the suggested Fife names; and, later, which training-only references and held-out prompts to freeze. This audit does not choose a specific Fife variety for the owner. RS03A stops here. Training, inference experiments and further recording features require separate scope.

## 10. Change list and roadmap

| Change | Purpose |
| --- | --- |
| `gregg/studio/dataset_audit.py` | Read-only library/SQLite/signal audit, private health sheet, protected-prompt proposal validation and grouped split proposal |
| `tests/studio/test_dataset_audit.py` | Focused preservation, corrupt-source, transcript, leakage, proposal and private-output checks |
| `docs/RS03A_PROMPT_PROPOSALS.json` | Eight guarded optional replacements; none applied |
| This report and README/library/architecture links | Findings, evidence, owner decisions and next collection gate |
| Ignored private RS03A artifacts | Detailed local measurements, preservation evidence, split proposal and metadata-only restart check |

The 500-prompt JSON, recording implementation, database, calibration, saved settings, master WAVs and spools were not changed by RS03A. Other local benchmark/integration work and the pre-existing expansion were left intact.

Roadmap: **RS03A audited → owner listening/setup and proposal decisions → complete and review the 30-prompt pilot → balanced collection with 100/250/500 review points → exact-transcript/coverage review and frozen grouped holdout → separately authorised reference-conditioning evaluation → only then consider a separately authorised fine-tuning feasibility pilot.** Combined RS01/RS02/RS02A hardware/listening acceptance and existing GREGG-02 listening gates remain pending; this audit does not advance them. See the [main roadmap](ARCHITECTURE.md).
