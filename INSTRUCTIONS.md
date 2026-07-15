# REW + AutoHotkey Tuning Assistant Instructions

> The guided methodology workflow is documented in `TUNING_WALKTHROUGH.md`. Complete the wizard's Tuning setup (actual electrical DSP crossovers, measured acoustic target crossovers, REW-calculated target references, and smoothing) before using the analysis commands below. The electrical DSP passband is used automatically as the PEQ entry range.

This guide explains how to use the local REW + AutoHotkey car audio tuning assistant.

The tool works in three parts:

- REW captures and stores measurements.
- Python analyzes measurements and creates correction plans.
- AutoHotkey enters those corrections into the DSP UI.

By default, the tool is safe: it generates files and dry-runs actions unless you explicitly use `--execute`.

## 1. Open The Workspace

Open PowerShell in the project folder:

```powershell
cd "C:\Users\caval\OneDrive\Documentos\REW EQ TUNNING"
```

Check that the tool starts:

```powershell
python -m rew_tuner.cli --help
```

## 2. Start REW

Open Room EQ Wizard.

Enable the REW API server and confirm it is available at:

```text
http://127.0.0.1:4735
```

Run:

```powershell
python -m rew_tuner.cli doctor
```

If REW is reachable, the doctor command should report:

```text
REW API: available
```

If it says REW is not reachable, keep REW open and check that the API server is enabled.

## 3. Install Or Configure AutoHotkey

The DSP entry layer requires AutoHotkey v2.

If AutoHotkey is installed on PATH, no extra configuration is needed.

If it is not on PATH, edit:

```text
config\dsp_ui_profile.yaml
```

Set `autohotkey_exe` to the full path of your AutoHotkey v2 executable, for example:

```json
"autohotkey_exe": "C:\\Program Files\\AutoHotkey\\v2\\AutoHotkey64.exe"
```

## 4. Calibrate The DSP UI Coordinates

The default DSP coordinates are based on the screenshot provided, but you should recalibrate on the real DSP computer before executing changes.

Create the calibration label file:

```powershell
python -m rew_tuner.cli calibration-files
```

Run the calibration helper:

```powershell
AutoHotkey64.exe tools\calibrate_ui.ahk
```

For each label:

1. Move the mouse over the requested UI point.
2. Press `Ctrl+Alt+C`.
3. Continue until all points are recorded.
4. Press `Ctrl+Alt+Q` to exit.

The calibration output is written to:

```text
outputs\calibration_points.tsv
```

Copy those coordinates into:

```text
config\dsp_ui_profile.yaml
```

## 5. Measure A Channel In REW

Use USB mic sweeps.

For time and phase work, use acoustic timing reference or timing-reference sweep files.

Measure one channel at a time and name the REW measurement with the channel key.

Default channel map:

| Channel | Speaker |
|---|---|
| CH1 | FL Mid-Hi |
| CH2 | FR Mid-Hi |
| CH3 | FL MidBass |
| CH4 | FR MidBass |
| CH5 | RL Woofer |
| CH6 | RR Woofer |
| CH7 | R Sub |
| CH8 | L Sub |

Good measurement names:

```text
CH1_FL_Mid-Hi
CH2_FR_Mid-Hi
CH7_R_Sub
```

## 6. Analyze The Latest Measurement

After taking a measurement in REW, run:

```powershell
python -m rew_tuner.cli analyze --channel CH1
```

Replace `CH1` with the channel you measured.

Example:

```powershell
python -m rew_tuner.cli analyze --channel CH5
```

The tool writes:

```text
outputs\session_report.md
outputs\corrections.json
outputs\corrections.csv
outputs\ahk_actions.tsv
```

Review `outputs\session_report.md` first.

The v1 EQ logic is conservative:

- It prefers cuts over boosts.
- Boosts are disabled by default.
- Each correction pass is limited.
- You should remeasure after every pass.

## 7. Dry-Run DSP Entry

Before touching the DSP UI, run:

```powershell
python -m rew_tuner.cli apply
```

This creates or refreshes:

```text
outputs\ahk_actions.tsv
```

Open that file and confirm the actions look correct.

The action file should show steps like:

```text
FOCUS   Junsun
CLICK   ...
TYPE_ENTER   ...
```

## 8. Apply Corrections To The DSP UI

Only do this after:

- The DSP UI is open.
- The correct preset is loaded.
- The UI coordinates are calibrated.
- You reviewed the report and AHK action file.

Run:

```powershell
python -m rew_tuner.cli apply --execute
```

The AutoHotkey script will:

1. Focus the DSP window.
2. Select the target channel.
3. Click the first PEQ field.
4. Type Fc, Q, and Gain values.
5. Press `Enter` after each field.
6. Continue through the generated correction plan.

## 9. Remeasure And Repeat

After applying corrections:

1. Remeasure the same channel in REW.
2. Run `analyze` again.
3. Review the new report.
4. Apply again if needed.
5. Stop when the response is close enough or changes become too small to matter.

Typical loop:

```powershell
python -m rew_tuner.cli analyze --channel CH1
python -m rew_tuner.cli apply
python -m rew_tuner.cli apply --execute
```

Then remeasure in REW and repeat.

## 10. Delay Alignment

Delay alignment requires timed REW measurements.

Name each timed measurement with its channel key, such as:

```text
CH1_FL_Mid-Hi
CH2_FR_Mid-Hi
CH5_RL_Woofer
CH7_R_Sub
```

Then run:

```powershell
python -m rew_tuner.cli align-delays --channels CH1 CH2 CH3 CH4 CH5 CH6 CH7 CH8
```

Review:

```text
outputs\session_report.md
outputs\ahk_actions.tsv
```

Apply only after review:

```powershell
python -m rew_tuner.cli apply --execute
```

Remeasure after every delay pass.

## 11. Offline Test Without REW

You can test the tool without REW using the included sample response:

```powershell
python -m rew_tuner.cli analyze --channel CH1 --response-json samples/offline_response.json
python -m rew_tuner.cli apply
```

This verifies the analysis and AHK action generation path without touching the DSP UI.

## Safety Notes

- Start with a copied or disposable DSP preset.
- Do not test on your only good tune.
- Keep volume low during first passes.
- Review `outputs\session_report.md` before applying.
- Review `outputs\ahk_actions.tsv` before executing.
- Recalibrate coordinates if screen scaling, resolution, or DSP window position changes.
- Do not auto-apply polarity or crossover changes without reviewing the acoustic result.

## Important Files

| File | Purpose |
|---|---|
| `config\system.yaml` | Channel names, roles, pairs, and topology |
| `config\target_curve.txt` | House curve target |
| `config\limits.yaml` | Safety limits for EQ and delay |
| `config\dsp_ui_profile.yaml` | DSP UI coordinates and AutoHotkey settings |
| `outputs\session_report.md` | Human-readable tuning report |
| `outputs\corrections.json` | Machine-readable correction plan |
| `outputs\corrections.csv` | Spreadsheet-friendly correction plan |
| `outputs\ahk_actions.tsv` | AutoHotkey action plan |
| `tools\dsp_entry.ahk` | Executes DSP UI entry |
| `tools\calibrate_ui.ahk` | Helps calibrate screen coordinates |
