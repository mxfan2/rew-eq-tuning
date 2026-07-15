# REW Tuning Session

Generated: 2026-07-15T14:58:35
Measurement: CH1_FL_Mid-Hi
Channel: CH1
Status: needs_eq
RMS error: 6.08 dB
Peak error: 12.87 dB

## Analysis Setup

- Smoothing: 1/6 octave
- Eq Min Hz: 500.0
- Eq Max Hz: 20000.0
- Target Level Db: 75.21
- Highpass Hz: 500.0
- Lowpass Hz: 0.0
- Filter Type: Linkwitz-Riley
- Slope Db Oct: 24

## PEQ Filters

| # | Fc Hz | Q | Gain dB | Reason |
|---:|---:|---:|---:|---|
| 1 | 500.2 | 2.19 | -3.00 | Cut smoothed peak 12.9 dB above the channel target |
| 2 | 19594.4 | 2.06 | -3.00 | Cut smoothed peak 11.0 dB above the channel target |
| 3 | 4364.2 | 3.89 | -3.00 | Cut smoothed peak 4.5 dB above the channel target |
| 4 | 891.3 | 8.00 | -2.54 | Cut smoothed peak 2.5 dB above the channel target |

## Boost Candidates — Do Not Auto-Apply

| Fc Hz | Q | Gain dB | Required action |
|---:|---:|---:|---|
| 2182.1 | 1.26 | 3.00 | Test the dip with a temporary filter and remeasure; enable only if it responds. |

## Delay Settings

- No delay changes were generated for this single-measurement run.

## Warnings

- Broad boost candidates are excluded from DSP entry until you test them and mark boosts verified.

## AutoHotkey

Action file: `C:\Users\caval\OneDrive\Documentos\REW EQ TUNNING\outputs\CH1\ahk_actions.tsv`
