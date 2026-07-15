# REW + DSP C III Complete Tuning Walkthrough

This is the manual companion to the wizard. It consolidates the supplied tuning-session, REW tutorial, and Back to Basics captions. Keep a copy of the original DSP preset and keep playback conservative until every driver has a protective crossover.

## 1. Safety, Hardware, and Baseline

1. Save the current DSP tune under a backup name.
2. Turn amplifier gains down. Disconnect or mute an uncontrolled source while setting initial routing and protective crossovers.
3. Connect and calibrate the microphone. An XLR measurement microphone requires its audio interface and 48 V phantom power; never feed a phantom-powered microphone input from a line output.
4. Use the same source path, volume, sample rate, microphone calibration, and microphone orientation for measurements that will be compared.
5. Measure the parked-car noise floor before playing a test signal. Aim for useful measurement content about 25–30 dB above the noise floor without clipping REW, the interface, DSP, amplifiers, or drivers.

## 2. Choose the Measurement Method

- Moving microphone/RTA with uncorrelated pink noise is useful for an averaged magnitude response and PEQ work. It does not preserve a single arrival-time reference.
- Single-position sweeps with an analogue loopback preserve impulse and phase information.
- A USB microphone can also capture timed sweeps when REW's acoustic timing reference is routed consistently through the fixed reference tweeter.
- Use correlated pink noise when measuring the combined response of two speakers for the summation method.
- Use a repeatable, stationary microphone position for polarity, impulse, phase, and delay comparisons.

Do not compare the timing of a moving-microphone measurement with a fixed-position sweep.

## 3. Raw Driver Measurements and Crossover Design

1. Measure one output at a time. Include `CH1`–`CH8` in every REW name.
2. Capture a safe raw response with EQ, channel delay, and previous tuning disabled. Keep a protective HPF on a tweeter or any driver that cannot safely receive the full test range.
3. Correct any measurement-level offsets before comparing drivers measured at different sweep levels.
4. Choose crossover regions from the usable overlap of the actual raw responses. Do not choose a crossover only because a nominal driver specification or desired number says it should work.
5. Enter rough electrical crossovers in the DSP and remeasure every driver.
6. Inspect the measured acoustic roll-off through the crossover region. The electrical DSP frequency and the resulting acoustic crossover frequently differ.
7. Adjust the electrical filter type, slope, or frequency until the driver follows a safe, usable acoustic target. Preserve headroom and output; do not force a driver far outside its natural range.

In **Tuning setup**:

- **DSP HPF/LPF** are the actual electrical settings. The wizard also uses this passband as the PEQ entry range, as requested.
- **Target HPF/LPF** are the acoustic crossover goals visible in the measurement. They may be different from the DSP values.
- `0` means that side is deliberately bypassed.

## 4. House Curve, Individual Targets, and REW Level Reference

1. Choose the desired complete-system house curve.
2. Generate an individual acoustic target for every driver from the house curve and that driver's target HPF/LPF. A generic flat REW target is not sufficient for a driver on a rising bass house curve.
3. Choose the target level from what the weaker/capable response can achieve. Lower a target rather than demanding excessive boost or losing large amounts of usable output.
4. In the wizard, click **Calculate REW references**. It loads `config/target_curve.txt`, applies the row's acoustic target crossovers, and asks REW to calculate the target level from the matching response.
5. Review **REW reference dB**. Leave **Adjustment dB** at `0` unless a deliberate relative level change is required.
6. The fallback system target is used only when a channel has no saved REW reference.

## 5. PEQ Pass

1. At wizard step 8, choose **Selected channel** or **All channels**, then analyze. Each channel keeps its own files under `outputs/CH1` through `outputs/CH8`.
2. At step 9, open an individual report or generate `outputs/all_channels_session_report.md`.
3. Work at about 1/6-octave smoothing for PEQ. Higher smoothing can hide narrow problems; extremely high resolution can waste filters on inaudible ripples.
4. Prefer broad corrections. Cut peaks conservatively. Do not spend filters making a crossover tail visually perfect far below useful output.
5. Do not boost a narrow null or known cancellation.
6. For every reported broad boost candidate, apply a modest temporary filter and remeasure:
   - Keep it only if the measured response changes by a similar amount and shape.
   - If it barely responds, remove it and do not mark it verified.
   - Enter only the verified center frequency under **Verified boost Fc** and analyze again.
7. At step 10, use **Enter selected values into DSP** or **Enter all channel values into DSP**. Each `values.txt` repeats exactly:

   ```text
   Frequency
   Q
   Gain
   ```

8. Remeasure immediately after every PEQ pass. Keep the previous measurements until the full EQ pass is proven so mistakes can be traced.

## 6. Level Matching

1. Match left and right individual drivers to their individual targets before judging the full system.
2. Use heavy smoothing only to compare broad level. Remove it again for response and crossover checks.
3. Use the weakest capable driver or band as the reference and reduce stronger channels to it.
4. If total output is insufficient, safely raise the weakest band using amplifier gain or channel gain, verify DSP headroom/no clipping, and repeat the match.
5. Remember that two equal coherent drivers can add up to about 6 dB. A single subwoofer target and the summed left/right front target are not automatically the same reference.

## 7. Summing and Polarity

1. Measure every left/right pair, every adjacent crossover pair, the sub/main transition, and finally the complete system.
2. Look for useful summation through each driver's passband and especially the crossover region. The theoretical maximum is about +6 dB; real high-frequency and spatially averaged results can be lower.
3. A deep loss when two otherwise acceptable measurements are combined indicates polarity, timing, or phase trouble—not a reason for PEQ boost.
4. Resolve polarity before fine delay alignment. Confirm the choice against both the pair summation and the adjacent crossover; flipping an arbitrary side can fix one pair while breaking the next.
5. Identify position-dependent reflections/nulls by changing the microphone or relevant surface slightly. Do not EQ a notch that moves or does not respond.

## 8. Impulse and Phase Time Alignment

1. Start with tape-measure distances even when using impulse/phase. They provide a sanity check for impossible delay results.
2. Keep final PEQ and crossovers enabled—EQ changes phase. Do EQ first, alignment second.
3. Use the farthest driver as the time reference. Add delay only to a closer driver; added delay moves its impulse to the right/later.
4. Align left/right pairs first, then adjacent bands, then subwoofer-to-main transitions.
5. High-frequency drivers usually have a clear impulse onset. At low frequencies, judge phase and predicted/remeasured summation through the actual crossover region more heavily than the impulse peak.
6. Do not chase a perfect full-band phase trace. Optimize the frequency range in which the two drivers overlap.
7. Use an all-pass filter only when reviewed delay and polarity choices cannot correct a genuine crossover-phase mismatch. Remeasure after it; a prettier phase trace that worsens magnitude summation is not an improvement.
8. Enter reviewed delay/polarity changes and remeasure every affected pair.

## 9. Post-Alignment Verification and Iteration

1. Remeasure the complete system and compare it with the overall house curve.
2. Recheck center image and left-center/center/right-center positions using appropriate test tracks.
3. Alignment can create or remove peaks. Use only broad, gentle final corrections.
4. Any meaningful final PEQ, shelf, crossover, polarity, or level change requires another summing and phase check because filters change phase.
5. Stop iterating on narrow, position-sensitive deviations that are not audible or responsive.

## 10. Final Listening and Preset

1. Listen from the normal seating position using familiar tracks at safe and normal levels.
2. Compare plausible timing presets for image stability and bass localization; a graph alone may not reveal bass that audibly comes from the rear.
3. Make small tonal or channel-level adjustments only after the measured foundation is correct.
4. Save the finished tune under a new preset name and keep the original backup.

## Optional Rear Fill

If CH5/CH6 are intended as rear fill rather than part of the front bass system, treat them separately: EQ them smoothly, normally band-limit them above the midbass region, delay them roughly 10–12 ms as a starting point, and raise their level only until they are barely perceptible. Rear fill must add space without pulling the front stage backward.

## Completion Checklist

- [ ] Original DSP preset backed up
- [ ] Source routing and amplifier gains made safe
- [ ] Microphone/interface calibrated and clipping checked
- [ ] Noise floor captured and measurement SNR verified
- [ ] Measurement method selected for magnitude and timing work
- [ ] Safe raw response captured for every active driver
- [ ] Electrical DSP crossovers chosen from usable raw responses
- [ ] Every driver remeasured with crossovers active
- [ ] Acoustic target HPF/LPF confirmed separately from DSP settings
- [ ] REW target references calculated and reviewed
- [ ] All active channels analyzed (selected or all scope)
- [ ] Individual or all-channel reports reviewed
- [ ] Fc/Q/Gain files reviewed in Frequency, Q, Gain row order
- [ ] Broad boost candidates physically tested or left disabled
- [ ] Every applied PEQ pass remeasured
- [ ] Left/right levels matched to individual targets
- [ ] Weakest capable band and DSP headroom checked
- [ ] Left/right pair summation checked
- [ ] Every adjacent crossover and sub/main transition checked
- [ ] Polarity resolved before fine delay alignment
- [ ] Tape-measure delay baseline recorded
- [ ] Final impulse/phase alignment completed with PEQ enabled
- [ ] Affected pairs and complete system remeasured after alignment
- [ ] Summing/alignment repeated after any meaningful final EQ change
- [ ] Complete response checked against the house curve
- [ ] Center image and bass localization checked by ear
- [ ] Finished DSP preset saved under a new name
