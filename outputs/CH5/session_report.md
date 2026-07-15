# REW Tuning Session

Generated: 2026-07-15T14:58:35
Measurement: CH5_RL_Woofer
Channel: CH5
Status: needs_eq
RMS error: 7.84 dB
Peak error: 13.97 dB

## Analysis Setup

- Smoothing: 1/6 octave
- Eq Min Hz: 100.0
- Eq Max Hz: 3000.0
- Target Level Db: 80.79
- Highpass Hz: 100.0
- Lowpass Hz: 3000.0
- Filter Type: Linkwitz-Riley
- Slope Db Oct: 24

## PEQ Filters

| # | Fc Hz | Q | Gain dB | Reason |
|---:|---:|---:|---:|---|
| 1 | 146.1 | 1.06 | -3.00 | Cut smoothed peak 14.0 dB above the channel target |
| 2 | 450.5 | 4.73 | -3.00 | Cut smoothed peak 5.1 dB above the channel target |
| 3 | 327.9 | 8.00 | -3.00 | Cut smoothed peak 3.9 dB above the channel target |

## Boost Candidates — Do Not Auto-Apply

| Fc Hz | Q | Gain dB | Required action |
|---:|---:|---:|---|
| 1071.5 | 1.44 | 3.00 | Test the dip with a temporary filter and remeasure; enable only if it responds. |
| 1605.5 | 2.79 | 3.00 | Test the dip with a temporary filter and remeasure; enable only if it responds. |

## Delay Settings

- No delay changes were generated for this single-measurement run.

## Warnings

- Broad boost candidates are excluded from DSP entry until you test them and mark boosts verified.

## AutoHotkey

Action file: `C:\Users\caval\OneDrive\Documentos\REW EQ TUNNING\outputs\CH5\ahk_actions.tsv`
