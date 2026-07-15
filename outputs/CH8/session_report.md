# REW Tuning Session

Generated: 2026-07-15T14:58:35
Measurement: CH8_Sub
Channel: CH8
Status: needs_eq
RMS error: 6.36 dB
Peak error: 12.73 dB

## Analysis Setup

- Smoothing: 1/6 octave
- Eq Min Hz: 20.0
- Eq Max Hz: 100.0
- Target Level Db: 93.03
- Highpass Hz: 20.0
- Lowpass Hz: 100.0
- Filter Type: Linkwitz-Riley
- Slope Db Oct: 24

## PEQ Filters

| # | Fc Hz | Q | Gain dB | Reason |
|---:|---:|---:|---:|---|
| 1 | 63.9 | 2.46 | -3.00 | Cut smoothed peak 10.8 dB above the channel target |
| 2 | 36.9 | 3.78 | -3.00 | Cut smoothed peak 9.1 dB above the channel target |

## Boost Candidates — Do Not Auto-Apply

| Fc Hz | Q | Gain dB | Required action |
|---:|---:|---:|---|
| 20.7 | 2.07 | 3.00 | Test the dip with a temporary filter and remeasure; enable only if it responds. |

## Delay Settings

- No delay changes were generated for this single-measurement run.

## Warnings

- Broad boost candidates are excluded from DSP entry until you test them and mark boosts verified.

## AutoHotkey

Action file: `C:\Users\caval\OneDrive\Documentos\REW EQ TUNNING\outputs\CH8\ahk_actions.tsv`
