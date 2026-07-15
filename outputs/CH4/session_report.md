# REW Tuning Session

Generated: 2026-07-15T14:58:35
Measurement: CH4_FR_MidBass
Channel: CH4
Status: needs_eq
RMS error: 5.93 dB
Peak error: 15.62 dB

## Analysis Setup

- Smoothing: 1/6 octave
- Eq Min Hz: 100.0
- Eq Max Hz: 20000.0
- Target Level Db: 87.52
- Highpass Hz: 100.0
- Lowpass Hz: 0.0
- Filter Type: Linkwitz-Riley
- Slope Db Oct: 24

## PEQ Filters

| # | Fc Hz | Q | Gain dB | Reason |
|---:|---:|---:|---:|---|
| 1 | 1389.6 | 1.26 | -3.00 | Cut smoothed peak 13.8 dB above the channel target |
| 2 | 5097.0 | 1.12 | -3.00 | Cut smoothed peak 11.9 dB above the channel target |
| 3 | 3119.5 | 5.60 | -3.00 | Cut smoothed peak 7.6 dB above the channel target |
| 4 | 173.7 | 3.76 | -3.00 | Cut smoothed peak 4.1 dB above the channel target |
| 5 | 2548.5 | 8.00 | -2.33 | Cut smoothed peak 2.3 dB above the channel target |

## Boost Candidates — Do Not Auto-Apply

| Fc Hz | Q | Gain dB | Required action |
|---:|---:|---:|---|
| 212.6 | 1.39 | 3.00 | Test the dip with a temporary filter and remeasure; enable only if it responds. |
| 505.7 | 2.32 | 3.00 | Test the dip with a temporary filter and remeasure; enable only if it responds. |

## Delay Settings

- No delay changes were generated for this single-measurement run.

## Warnings

- Broad boost candidates are excluded from DSP entry until you test them and mark boosts verified.

## AutoHotkey

Action file: `C:\Users\caval\OneDrive\Documentos\REW EQ TUNNING\outputs\CH4\ahk_actions.tsv`
