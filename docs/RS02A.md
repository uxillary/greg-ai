# RS02A — guided recording and visual refinement

Implemented 8 December 2026. **Combined RS01, RS02 and RS02A owner visual, microphone and listening acceptance remains pending. Stop here before RS03.** Owner screen-recording feedback informed the interface; it was not treated as a complete assessment of the audio or hardware.

On 9 December the owner separately authorised [expanding the recording prompts to 500](PROMPT_LIBRARY.md). The original 30 and all existing recordings remain preserved. Reopen the app to load the larger list; this addition does not mark the outstanding hardware acceptance checks as passed.

## Launch and first test

For a fresh install, follow the [Studio quick start](../STUDIO.md). Otherwise, close any older Studio window and run this in PowerShell from the repository folder.

```powershell
.\.venv-studio\Scripts\python.exe -m gregg.studio
```

The existing launcher also works:

```powershell
./scripts/launch-studio.ps1
```

RS02A adds no dependencies. The installed `.venv-studio` is reused. For a fresh checkout, follow [RS01 setup](RS01.md#setup-on-a-fresh-checkout); audio, profiles, transcripts and metadata stay beneath ignored `private/studio/`.

Start with **Calibrate**. For a Corsair VOID ELITE used as a headset, explicitly select **Headset / boom microphone**; Greg starts at **Not sure / other** unless you previously saved a choice. The device name alone does not select a category or imply recording quality. Record one sentence afterwards, listen, correct the transcript and accept or leave it for review.

## YouTube voiceovers

Open **YouTube** (Ctrl+4), choose **New script**, paste the words to read and select **Split script**. Each new line starts a section. Greg splits longer lines into takes of up to 25 words, preferring sentence and clause boundaries. Prepared scripts stay in the local project picker. **Record** returns to the regular prompt list.

1. Select **Open take**. Press Space to start and stop. Leave a short pause at each end.
2. Listen, correct the transcript to match your actual words, then accept or retake. Greg advances one section at a time. **← Script** returns to the list. You can reopen a section and replace its take without losing previous masters.
3. Once every section is accepted, select **Export WAV + data**, then **Open folder**. Each export gets a new folder under `private/studio/youtube/`. Listen through the joins before editing your video.

| Output | Use |
| --- | --- |
| `voiceover.wav` | Import this mono 48 kHz, 24-bit WAV into your video editor. Greg uses the latest accepted take per section, shortens quiet edges, adds 5 ms edge fades and adjusts speech levels with a 12 dB boost limit and −2 dBFS sample peak ceiling. |
| `clips/` | Individual PCM24 WAV copies with conservative edge trimming, a short fade and constant gain targeting −22 dBFS speech RMS. Boost is limited to 24 dB and peaks to −3 dBFS. Some files may still need word review. |
| `candidates.jsonl` | Use this list to select clips. Each entry pairs the processed WAV with the spoken text and records the original path, hash, take ID, boundaries and gain. Paths are local to this computer. |
| `review.jsonl` | Takes with signal concerns, possible clipping, evaluation wording, duration outside 1–30 seconds or unconfirmed wording stay in the voiceover and are held for review. |

Studio looks for short button noises separated from speech by a quiet gap. Listen to first and last words, especially quiet consonants. **Trim edges → Save derived WAV** overrides the automatic boundaries for the video copy only. Other capture rates use local FFmpeg for conversion to 48 kHz. Training copies keep the original rate.

The live meter uses your calibrated natural voice as a lower guide. For quiet takes, the level must be within 6 dB of that calibration and clear both the room and estimated noise by at least 25 dB or your higher configured minimum. Clipping, dropouts, high room noise and long pauses still trigger review.

Studio checks English words offline if the separate `.venv` has Whisper, `~/.cache/whisper/base.pt` is available and FFmpeg is on PATH. It only uses an existing local checkpoint. **Check words** lets you play a prepared clip and confirm or correct the training transcript. Use it for disagreements, uncertain names or unavailable recognition. Export again to apply your corrections. Studio keeps confirmed words for the matching original file. It never substitutes the recogniser’s guess into the transcript.

These lists support later training preparation. Listen for transcription errors and check for duplicate or held-out material before training. Studio never starts a training job or uploads the script or recordings.

## Training progress

Open **Training** (Ctrl+5) for the usable clip count and duration across all microphones. The 30-minute goal and sidebar meter track all usable audio until the library contains usable QuadCast S takes. Then they track that microphone separately. The total includes usable clips provisionally reserved for evaluation. This measures collection progress, not model training.

Studio counts the latest accepted take for each line once. Reviewed library clips and YouTube exports use the prepared WAV duration. New standard prompts use the automatic trim after acceptance and signal checks. YouTube sections await export and word checks. Flagged takes, duplicate masters, missing files and alternates add no time. The dashboard reads local files without changing them.

## Seven calibration steps

| Step | Owner action | Why it matters |
| --- | --- | --- |
| 1 · Prepare | Quiet the room and make your position comfortable | Consistent surroundings help consecutive takes match |
| 2 · Microphone | Select the input, choose/correct its type, position it and check the format | Headset and desktop microphones need different placement |
| 3 · Room | Explicitly start five seconds of quiet | Establishes a measured background reference |
| 4 · Natural voice | Explicitly start eight seconds of ordinary conversation | Checks your normal delivery rather than a performance voice |
| 5 · Louder voice | Explicitly start five seconds of comfortably louder speech | Checks digital room for louder words without shouting |
| 6 · Listen | Explicitly record an eight-second sample, play it and confirm you listened | Signal measurements cannot judge complete words, accent or pronunciation |
| 7 · Save | Review the setup summary and save the profile | Associates measurements, microphone category and test-review metadata with that device/rate |

Each page has one primary instruction, a short explanation, an original vector illustration and a seven-step progress indicator. Timed steps show seconds remaining. Finishing a measurement leaves the microphone off; Continue and Back never start it. Retry clears the current and dependent later measurements, but waits for another explicit Start. Back allows review without discarding successful measurements. Changing microphone/category/format invalidates the unsaved calibration so readings from different setups cannot be combined accidentally.

Close/Escape/window close stops an active measurement before dismissing the wizard. Cancelled steps do not save a partial profile. Room measurements need at least two seconds; speech and test steps need at least three. Calibration audio stays in memory. Only the current listen-back sample is retained until retry, close or save; aggregate measurements and your review acknowledgement are stored privately. Existing saved profiles remain unchanged when you retry or cancel.

## Guidance that fits your microphone

The microphone page supports headset/boom, USB desktop, dynamic, condenser, built-in laptop and unknown types. You choose the type; it is saved per reported device name/host API and in new calibration profiles.

For headsets, the illustration places the boom beside the corner of the mouth, roughly 1–2 cm away where the maker permits, outside the direct breath path. Desktop and condenser guidance suggests appropriate starting distances and a pop filter; dynamic guidance starts closer; laptop guidance emphasises steady posture and distance from fan/keyboard noise. These are starting points: follow your microphone's own instructions. The headset corner-of-mouth principle is consistent with [Shure's positioning guidance](https://www.shure.com/en-US/docs/guide/SM35); the artwork is original, not copied from that guide.

Expandable hardware guidance explains possible automatic gain, noise suppression and wireless bandwidth limits without claiming they are active on a named device. **Saved 48 kHz / mono / PCM24 WAV format is separate from physical capture capabilities.** PortAudio checks driver stream support; it cannot certify ADC resolution or bypass every Windows/device enhancement. The Windows input-settings button opens [the documented Sound settings URI](https://learn.microsoft.com/windows/apps/develop/launch/launch-settings-app). It does not change gain, defaults or processing. If opening fails, a manual route is shown.

## Record with a level coach

The larger coach shows an explicitly labelled dBFS peak meter, a visible configurable speech-peak band, numeric hold and an estimated speech-active level. Text identifies quiet/pause, quiet setup, suitable level, loud input and possible clipping; colour is supplementary. Ordinary advice settles for one second and updates at most about once every 1.5 seconds. Clipping feedback is immediate and latched for the take.

- Peak is the recent 200 ms maximum; hold is the largest peak since the take began.
- Live **speech-active RMS** uses cumulative energy from captured blocks above an activity gate. The gate is 10 dB above the saved room reference, bounded below at −65 dBFS; without calibration it is −50 dBFS. Quiet blocks do not lower this estimate. This is an energy estimate, not speech recognition.
- Whole-recording RMS remains in Measurements. Post-recording activity uses the RS02 20 ms segmentation method; its boundaries can differ slightly from the live block estimate.
- The room step shows measured room RMS and intentionally hides the speech-peak target band. It instructs silence rather than coaching speech.
- A lower peak alone does not make a take unusable. Advice asks you to check positioning/gain and playback while preserving your natural voice. A headset receives boom-position advice, not desktop-distance advice.

The initial guides remain peaks −12 to −6 dBFS, activity RMS −24 to −18 dBFS and preferably room background below −50 dBFS. Edit these in **Settings → Adjust quality guidance**. Guides remain advisory; they do not guarantee excellent speech, pronunciation, Scottish accent fidelity, microphone quality or training suitability.

## Review and keep your place

The review area explains **Looks good**, **Check** and **Next**, alongside an appropriate illustration. Measurements expands the complete numerical report and all reasons. Complete, valid takes can still be accepted despite advice; the existing override flag is retained. Interrupted/corrupt audio and blank transcripts retain the original integrity rules.

**Review later** leaves the take unaccepted, adds a persistent library flag and advances the prompt. It does not increase accepted counts or session-target progress. Retake still preserves the previous recording. The existing original/derived edge-trim workflow remains available and never alters a master.

Settings now offers a 0/3/5-second recording countdown, prompt size from 24–44 px and a session target of 1–200 accepted takes. Countdown defaults off. Pressing Record authorises capture after the selected delay; until then the microphone is off and no take/spool is created. Record again, Escape, or leaving Record cancels the pending countdown. Focus view hides the sidebar and enlarges the prompt by four pixels; F6 restores it.

| Shortcut | Action |
| --- | --- |
| Space | Record / stop / cancel countdown, with ordinary spaces preserved in text fields |
| Escape | Stop capture, pending countdown or playback; cancel calibration safely |
| Ctrl+P | Play the current original or trim preview on Record |
| Ctrl+Enter | Accept a complete take and advance, including an explicit advisory override |
| Ctrl+R | Prepare a retake |
| Alt+L | Leave the current unaccepted take for later and advance |
| Alt+Left / Right | Previous / next prompt |
| Ctrl+1 / 2 / 3 | Record / Voice library / Settings |
| F6 | Toggle focus view |
| Tab / Shift+Tab | Move keyboard focus |

Prompt position and the last unaccepted review/interrupted take are restored on reopening, including exact transcript edits. Reopening starts a new session count and does not activate a microphone. Accept/retake/explicit navigation clears that review-resume selection appropriately.

## Personal reference and voice library

Select an **accepted original** in Voice library and choose **Use as my reference**. Record provides reference playback without replacing the current take. Choosing another accepted original replaces only the reference selection; all originals stay preserved.

Measurements compares device label, saved format, calibration ID, estimated activity level and available background estimate against the reference. It flags condition differences and level shifts over 6 dB. These comparisons establish neither perceptual similarity nor microphone quality equivalence; listen to both recordings. A reference is a consistency aid, not an automatic quality target or rejection rule.

The library defaults to readable spoken words, duration, acceptance/write status, signal guidance and Original/Derived type. UUIDs, precise timestamps and technical JSON are inside Recording details. Selection shows an actual miniature min/max waveform and convenient Play/Stop. Search covers transcripts/categories; filters cover acceptance/status, original/derived type and Review later. Double-click or Open for review returns to the parent original. Derived files show their own ready/error state separately from the parent's acceptance. Existing CSV export remains available and canonical relationships remain in SQLite.

Session progress shows accepted takes against your chosen target, estimated accepted speech time and the current prompt. The library retains compact cross-session condition comparisons, with technical statistics in a tooltip. Counts are descriptive; leaving a take for review earns no progress and there are no streak rewards or quality guarantees.

## Architecture and data preservation

The existing PySide6, SoundDevice, SoundFile, NumPy, PyQtGraph and SQLite stack is unchanged. Capture remains a bounded worker queue; the only capture extension is a read-only speech-active energy statistic. There is no gain processing, resampling, ASR, automatic transcript change, new prompt set, cloud connection or synthesis integration.

`guidance.py` contains category-specific coaching, plain-language report summaries and reference comparisons. `widgets.py` provides a shared accessible level coach, native vector renderer and click-only Windows settings link. `calibration_ui.py` wraps the existing three-measurement calibration core with preparation, positioning and listen-back steps. `controller.py` owns cancellable countdown and review-resume state. `store.py` adds reference selection, flags, library filtering and session summaries.

Schema version 3 adds only `recording_notes`, linked to original IDs. Settings hold category choices, comfort preferences, resume selection and personal reference ID. Existing version-2 libraries get an exclusive private `studio-pre-rs02a-*.sqlite3` backup before transactional migration. Version-1 libraries still pass through the existing version-2 migration/backup first. Original recording rows, accepted states, transcripts, audio and provenance remain unchanged. No file is automatically deleted.

Eleven original task illustrations and nine original control icons live in `gregg/studio/assets/`. They cover positioning, headset boom, room/reflections, noise examples, healthy/clipped signals, quiet edges, trim and consistency. See the [artwork provenance note](../gregg/studio/assets/README.md). No third-party icon pack, raster artwork or embedded font was introduced.

## Verification and visual evidence

See [RS02A validation](RS02A_VALIDATION.md). Run checks with:

```powershell
./.venv-studio/Scripts/python.exe -m unittest discover -s tests/studio -v
./.venv-checks/Scripts/python.exe -m unittest discover -s tests -v
./.venv-checks/Scripts/python.exe -m ruff check gregg/studio tests/studio
./.venv-studio/Scripts/python.exe -m compileall -q gregg/studio tests/studio
./scripts/launch-studio.ps1 --smoke-test --screenshot output/rs02a-native-startup.png
```

Local, ignored visual evidence is available on this checkout under `output/rs02a-*.png` and `output/rs02a-before-after.html`. It includes pre-change startup, revised Record/Review/Voice library, headset positioning, compact windows and a simulated 150% Qt scale. Synthetic preview data is clearly separate from owner recordings. Physical display scaling and acoustic usability still need owner acceptance.

## Combined RS01 + RS02 + RS02A owner acceptance — pending

- [ ] Close the old app and launch the revised version. Approve the prompt, controls, coach, spacing and illustrations. Resize, scroll and move between your real displays at your normal Windows scaling. Check Tab focus, larger prompt sizes and F6 focus view.
- [ ] Open the seven-step wizard from Record and Settings. Confirm navigation/format checks leave the microphone off. Choose/correct the type; for the headset, verify the corner-of-mouth boom guidance rather than a desktop distance.
- [ ] Check the actual device's instructions, Windows rate and any available processing controls. Confirm the app opens Sound settings only when clicked and makes no changes itself. Verify unsupported input settings give a useful error.
- [ ] Explicitly start room, natural and louder measurements. Check countdowns, automatic stop, quiet instructions during the room step, target band during speech, live peak/hold and activity-level feedback. Keep natural delivery; adjust physical/Windows gain only if appropriate.
- [ ] Test Back and Retry. Change a microphone category/device and confirm dependent measurements must be repeated. Cancel an active disposable measurement with Escape/window close and confirm the hardware input stops.
- [ ] Record/play the wizard test sample through the real output device. Check full words, breaths, clicks, processing and natural speech. Confirm the review acknowledgement and save; restart and check the saved category/profile matches the device/rate.
- [ ] Record a normal prompt using Space. Test the optional 3/5-second countdown and Escape cancellation. Confirm capture starts after an explicitly requested delay, not at startup or by navigating. Check the level coach is readable, calm and useful.
- [ ] Play the take, correct the exact transcript and use Ctrl+Enter. Verify accepted counts, speech-time estimate, next prompt and owner override on a complete advisory-flagged take. Measurements do not establish pronunciation/accent/training quality.
- [ ] Leave a take with Review later / Alt+L; check it remains unaccepted and target progress does not increase. Find it with the library filter, reopen it and restart to verify transcript and resume position.
- [ ] Search the library, filter original/derived/accepted/retake/error states and use selected Play/Stop. Expand technical details and export CSV; check UUIDs/timestamps remain available without dominating the list.
- [ ] Designate an accepted original as personal reference, listen, make an intentional setup/gain change for a disposable take and inspect comparisons. Replace the reference and verify the first original remains unchanged.
- [ ] Preview suggested trim, adjust/reset bounds, listen for quiet consonants/breaths and save a separate derived WAV. Check its own status, parent relationship and original preservation.
- [ ] Check clipping with a disposable louder take, then restore gain. Unplug/disable the actual microphone during another disposable take; confirm failure feedback and preserved audio. Test forced-stop recovery only with disposable material.
- [ ] Confirm the complete private library, migration backups, spools, calibration data and derived audio remain ignored by Git. Back up the library together. Record combined visual, microphone and listening acceptance separately before authorising RS03.

All owner/hardware items remain unverified by automated tests. RS03 dataset engineering, fine-tuning, transcription, deployment and packaging are outside RS02A.
