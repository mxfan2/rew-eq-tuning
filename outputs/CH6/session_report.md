# REW Tuning Session

Generated: 2026-07-15T14:58:35
Measurement: CH6_RR_Woofer
Channel: CH6
Status: needs_eq
RMS error: 10.87 dB
Peak error: 19.91 dB

## Analysis Setup

- Smoothing: 1/6 octave
- Eq Min Hz: 100.0
- Eq Max Hz: 3000.0
- Target Level Db: 78.77
- Highpass Hz: 100.0
- Lowpass Hz: 3000.0
- Filter Type: Linkwitz-Riley
- Slope Db Oct: 24

## PEQ Filters

| # | Fc Hz | Q | Gain dB | Reason |
|---:|---:|---:|---:|---|
| 1 | 159.3 | 1.68 | -3.00 | Cut smoothed peak 19.9 dB above the channel target |
| 2 | 283.8 | 1.31 | -3.00 | Cut smoothed peak 6.8 dB above the channel target |
| 3 | 225.3 | 6.82 | -3.00 | Cut smoothed peak 5.6 dB above the channel target |

## Boost Candidates — Do Not Auto-Apply

| Fc Hz | Q | Gain dB | Required action |
|---:|---:|---:|---|
| 875.4 | 0.60 | 3.00 | Test the dip with a temporary filter and remeasure; enable only if it responds. |

## Delay Settings

- No delay changes were generated for this single-measurement run.

## Warnings

- Broad boost candidates are excluded from DSP entry until you test them and mark boosts verified.

## AutoHotkey

Action file: `C:\Users\caval\OneDrive\Documentos\REW EQ TUNNING\outputs\CH6\ahk_actions.tsv`
