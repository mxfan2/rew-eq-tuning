# Documentation Review and Wizard Traceability

Review date: 2026-07-15

The three supplied playlist inventories contain 63 videos. The supplied archives currently provide 48 usable transcripts. Those 48 transcripts have been reviewed and their shared workflow has been incorporated into the wizard and `TUNING_WALKTHROUGH.md`.

## Coverage

### Tuning sessions — 19 of 21 transcripts reviewed

Playlist: <https://www.youtube.com/playlist?list=PLMmt_xXn7tZG9DxmuEwPWo-OiHhn1x7Z5>

Reviewed:

- Tuning my car, parts 1–7
- Tuning a 5 way system, parts 1–9
- Tune for EMMA competition, parts 1, 3, and 5

Still needed because the supplied files are empty:

- Tune for EMMA competition part 2
- Tune for EMMA competition part 4

### REW tutorials — 23 of 27 transcripts reviewed

Playlist: <https://www.youtube.com/playlist?list=PLw5Tw4c-YYvOApw06RuOKZMM4SezWC9Tz>

Reviewed:

- Step by Step Guide
- Quick Tour
- USB or Analogue Mic
- Moving Mic steps 1, 2, 3 part 1, and 3 part 2
- Analogue Mic Sweeps steps 1, 2, 3 part 1, and 3 part 2
- USB Mic Sweeps steps 1, 2, 3 part 1, and 3 part 2
- Which do I do first: Time Alignment or EQ?
- How to EQ Speakers in REW, parts 1 and 2
- Tape Measure time alignment
- Moving Mic time alignment, parts 1 and 2
- Impulse and Phase time alignment, parts 1 and 2

Still needed:

- Get Started with REW for Car Audio Tuning — Episode 1
- House Curves in REW
- How to EQ Speakers in REW — Part 3
- What's New in REW 5.40

### Back to Basics — 6 of 15 transcripts reviewed

Playlist: <https://www.youtube.com/playlist?list=PLMmt_xXn7tZFAfu7h7N5xo3gWaKEZmvtq>

Reviewed:

- Level matching
- House curves and targets
- How to read RTA graphs
- How to measure impulse response
- Crossovers and time alignment with D4S EZY DSP
- Rear fill

Still needed:

- Factory 2 way system vs custom 3 way
- Moving Microphone Method
- Tuning with D4S EZY DSP — EQ by ear
- How to get bass on the dash
- Center is not there
- How to set gains
- Speaker aiming
- Tuning by ear vs using an RTA
- Front subwoofer

## Methodology Findings Implemented

| Documentation finding | Wizard implementation |
|---|---|
| Protect drivers and measure the noise floor before tuning | Measurement setup now calls for safe routing, protective filters, and an approximately 25–30 dB measurement margin over noise without clipping. |
| Moving-mic magnitude measurements and timed sweeps serve different purposes | The walkthrough separates averaged RTA/PEQ work from fixed-position impulse, phase, polarity, and delay work. |
| Choose crossovers from raw measured response | Channel measurement instructions now require safe raw measurements, rough crossover selection, and crossover-on remeasurement. |
| Electrical and acoustic crossover frequencies can differ | Setup now has separate DSP HPF/LPF and Target HPF/LPF fields. PEQ range follows the DSP passband; REW reference calculation and target shaping use the acoustic target fields. |
| Use an overall house curve plus individual driver targets | Per-channel target shaping combines the overall curve, acoustic target crossovers, and REW-calculated target level. |
| REW can calculate the target level from the response | The wizard invokes REW's Calculate target level command per channel and retains a deliberate adjustment field. |
| Work from the weaker/capable response and preserve output | Level matching has its own selected/all stage and walkthrough checks for the weakest capable band and DSP headroom. |
| Do not automatically boost cancellations | Narrow/unresponsive dips remain excluded. Broad candidates require a temporary boost and real remeasurement before approval. |
| Remeasure after every filter/gain/crossover change | PEQ verification is a gated wizard stage; the walkthrough repeats the requirement for target, crossover, gain, and alignment changes. |
| Check left/right pairs and adjacent crossover pairs separately | Summing and polarity now have a dedicated selected/all stage. |
| EQ changes phase; do EQ before final alignment | Impulse/phase alignment occurs after PEQ, followed by a post-alignment system verification stage. Meaningful final EQ sends the user back through summing/alignment. |
| Use tape distance as a sanity baseline, impulse for arrival, and phase/summation at crossovers | The alignment stage and walkthrough explicitly separate these jobs and restrict optimization to the drivers' overlap region. |
| Graphs require final listening validation | The final stage checks center image, bass localization, preference adjustments, and saving a new preset. |

## Remaining Review Boundary

The 15 titles listed as still needed have not been represented as fully reviewed. Their playlist titles were inventoried, but title-only inference was not used as a substitute for captions. When those transcripts are supplied, this file should be updated to 63 of 63 and the wizard should be checked for any additional findings.
