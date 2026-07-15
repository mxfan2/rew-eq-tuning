# REW Tuning Session

Generated: 2026-07-15T14:58:35
Measurement: CH3_FL_MidBass
Channel: CH3
Status: needs_eq
RMS error: 5.05 dB
Peak error: 15.11 dB

## Analysis Setup

- Smoothing: 1/6 octave
- Eq Min Hz: 100.0
- Eq Max Hz: 20000.0
- Target Level Db: 89.25
- Highpass Hz: 100.0
- Lowpass Hz: 0.0
- Filter Type: Linkwitz-Riley
- Slope Db Oct: 24

## PEQ Filters

| # | Fc Hz | Q | Gain dB | Reason |
|---:|---:|---:|---:|---|
| 1 | 347.4 | 2.34 | -3.00 | Cut smoothed peak 15.1 dB above the channel target |
| 2 | 4411.7 | 2.87 | -3.00 | Cut smoothed peak 9.9 dB above the channel target |
| 3 | 1274.3 | 4.59 | -3.00 | Cut smoothed peak 6.2 dB above the channel target |
| 4 | 5721.2 | 8.00 | -3.00 | Cut smoothed peak 4.6 dB above the channel target |
| 5 | 463.7 | 8.00 | -3.00 | Cut smoothed peak 3.8 dB above the channel target |
| 6 | 3119.5 | 8.00 | -3.00 | Cut smoothed peak 3.2 dB above the channel target |
| 7 | 1652.5 | 8.00 | -3.00 | Cut smoothed peak 3.2 dB above the channel target |
| 8 | 6803.7 | 8.00 | -2.26 | Cut smoothed peak 2.3 dB above the channel target |
| 9 | 584.3 | 8.00 | -2.24 | Cut smoothed peak 2.2 dB above the channel target |

## Boost Candidates — Do Not Auto-Apply

| Fc Hz | Q | Gain dB | Required action |
|---:|---:|---:|---|
| 875.4 | 3.18 | 3.00 | Test the dip with a temporary filter and remeasure; enable only if it responds. |
| 173.7 | 1.60 | 3.00 | Test the dip with a temporary filter and remeasure; enable only if it responds. |

## Delay Settings

- No delay changes were generated for this single-measurement run.

## Warnings

- Broad boost candidates are excluded from DSP entry until you test them and mark boosts verified.

## AutoHotkey

Action file: `C:\Users\caval\OneDrive\Documentos\REW EQ TUNNING\outputs\CH3\ahk_actions.tsv`
