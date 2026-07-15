# REW Tuning Session

Generated: 2026-07-15T14:58:35
Measurement: CH2_FR_Mid-Hi
Channel: CH2
Status: needs_eq
RMS error: 5.48 dB
Peak error: 11.27 dB

## Analysis Setup

- Smoothing: 1/6 octave
- Eq Min Hz: 500.0
- Eq Max Hz: 20000.0
- Target Level Db: 71.44
- Highpass Hz: 500.0
- Lowpass Hz: 0.0
- Filter Type: Linkwitz-Riley
- Slope Db Oct: 24

## PEQ Filters

| # | Fc Hz | Q | Gain dB | Reason |
|---:|---:|---:|---:|---|
| 1 | 578.0 | 1.48 | -3.00 | Cut smoothed peak 11.3 dB above the channel target |
| 2 | 15109.4 | 2.32 | -3.00 | Cut smoothed peak 10.2 dB above the channel target |
| 3 | 10084.3 | 4.01 | -3.00 | Cut smoothed peak 9.8 dB above the channel target |
| 4 | 4239.9 | 5.93 | -3.00 | Cut smoothed peak 7.9 dB above the channel target |
| 5 | 1374.6 | 8.00 | -3.00 | Cut smoothed peak 5.3 dB above the channel target |

## Boost Candidates — Do Not Auto-Apply

| Fc Hz | Q | Gain dB | Required action |
|---:|---:|---:|---|
| 2749.2 | 1.99 | 3.00 | Test the dip with a temporary filter and remeasure; enable only if it responds. |

## Delay Settings

- No delay changes were generated for this single-measurement run.

## Warnings

- Broad boost candidates are excluded from DSP entry until you test them and mark boosts verified.

## AutoHotkey

Action file: `C:\Users\caval\OneDrive\Documentos\REW EQ TUNNING\outputs\CH2\ahk_actions.tsv`
