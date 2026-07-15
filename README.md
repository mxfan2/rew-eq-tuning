# REW + AutoHotkey Car Audio Tuning Assistant

This is a v1 guided tuner for Room EQ Wizard (REW) plus a simple DSP UI that accepts field entry and advances with `Enter`.

The app is intentionally conservative:

- REW sweep capture is manual unless you later add REW Pro or GUI automation.
- Python reads REW measurement data and creates correction plans.
- AutoHotkey v2 applies those correction plans to the DSP UI.
- Dry-run is the default for DSP entry.

## Quick Start

```powershell
python -m rew_tuner.cli init
python -m rew_tuner.cli doctor
python -m rew_tuner.cli wizard
```

The wizard now requires a methodology setup before analysis. Enter the actual electrical DSP crossovers, the measured acoustic target crossovers, and smoothing for every active channel, then click **Calculate REW references**. The DSP crossover passband becomes the PEQ entry range; the acoustic target crossovers shape the individual target and REW reference calculation. From analysis onward, choose **Selected channel** or **All channels** and switch channels without losing state. Wizard artifacts are stored in per-channel output folders and a combined session report is available. Later stages separately gate PEQ remeasurement, level matching, summing/polarity, impulse/phase alignment, post-alignment verification, and final listening/preset save. `analyze` is intentionally blocked until setup is saved. Follow `TUNING_WALKTHROUGH.md`; the wizard keeps a live completion checklist at the bottom. Documentation coverage and the exact remaining transcript list are tracked in `DOCUMENTATION_REVIEW.md`.

If REW is running with its API enabled, list loaded measurements:

```powershell
python -m rew_tuner.cli scan
```

Analyze the latest REW measurement for channel `CH1`:

```powershell
python -m rew_tuner.cli analyze --channel CH1
```

Create delay corrections from timed REW measurements whose names include channel keys like `CH1`, `CH2`, etc.:

```powershell
python -m rew_tuner.cli align-delays --channels CH1 CH2 CH3 CH4 CH5 CH6 CH7 CH8
```

Offline smoke test without REW:

```powershell
python -m rew_tuner.cli analyze --channel CH1 --response-json samples/offline_response.json
```

This writes:

- `outputs/corrections.json`
- `outputs/corrections.csv`
- `outputs/values.txt` (Frequency, Q, Gain; one value per row)
- `outputs/session_report.md`
- `outputs/ahk_actions.tsv`

Generate AHK actions again without executing:

```powershell
python -m rew_tuner.cli apply
```

Execute against the DSP UI:

```powershell
python -m rew_tuner.cli apply --execute
```

`--execute` requires AutoHotkey v2. If it is not on PATH, set `autohotkey_exe` in `config/dsp_ui_profile.yaml`.

## DSP UI Calibration

The shipped coordinates are based on the screenshot you provided at `2048x1152`. Recalibrate on the actual DSP PC before executing.

```powershell
python -m rew_tuner.cli calibration-files
```

Then run:

```powershell
AutoHotkey64.exe tools/calibrate_ui.ahk
```

For each label, hover the mouse over the matching UI point and press `Ctrl+Alt+C`. Press `Ctrl+Alt+Q` to exit. The output is written to:

```text
outputs/calibration_points.tsv
```

Copy those points into `config/dsp_ui_profile.yaml`.

## Recommended Measurement Loop

1. Open REW and enable the API server on `127.0.0.1:4735`.
2. Use USB mic sweeps with acoustic timing reference or a timing-reference sweep file for phase/time work.
3. Measure one channel in REW and name it with the channel key, for example `CH1_FL_Tweeter`.
4. Run `python -m rew_tuner.cli analyze --channel CH1`.
5. Review `outputs/session_report.md` and `outputs/ahk_actions.tsv`.
6. Run `python -m rew_tuner.cli apply --execute` when ready.
7. Re-measure and repeat until the report status is `pass` or the remaining errors need manual/listening decisions.

## Current v1 Limits

- PEQ uses per-channel acoustic crossover-shaped targets and fractional-octave smoothing. Broad boosts remain excluded until their exact center frequencies are verified by a temporary filter and remeasurement.
- Delay alignment uses REW measurement summary delay values and applies capped per-pass delay changes; remeasure after each pass.
- Polarity/phase inversion is reported as a manual decision area for v1; do not auto-flip polarity without reviewing phase and summed response.
- The DSP UI layer is coordinate-based. If window scaling or layout changes, recalibrate before executing.
- The app does not yet control REW’s measurement dialog; it reads loaded REW measurements through the API.
