# Live demonstration — 10 minutes + 5 minutes of questions

Use VS Code and the actual smartphone/microphone. Keep the raw WAV and results accessible. Practice before the supervisor demo.

| Time | Demonstration |
|---|---|
| 0–1 min | Problem, DTMF keypad frequency table, two-sinusoid model |
| 1–3 min | GUI: press 5, show 770 and 1336 Hz; show waveform, change duration and SNR |
| 3–4 min | FFT and Hann, Goertzel recurrence; switch detector |
| 4–5 min | Decode a sequence including repeated digits, e.g. `11223300` |
| 5–6 min | Show actual Monte Carlo plot and explain correct, rejected, wrong and inserted events |
| 6–8 min | Microphone recording: use phone DTMF app; decode a number not disclosed to the program beforehand |
| 8–9 min | Show actual three-condition results and explain deviations from AWGN simulation |
| 9–10 min | Show timing, operation counts, limitations and conclusion |

## Questions everyone should be able to answer

- Why 8 kHz? Nyquist requires more than twice the highest reference frequency, 1633 Hz; 8 kHz meets that and is the handout requirement.
- Why 100 ms? 800 samples, 10 Hz nominal resolution; adjacent low-group frequencies are at least 73 Hz apart. The receiver uses 40 ms frames for sequence tracking.
- Does zero padding improve physical resolution? No; it makes the FFT frequency grid denser but cannot create more information.
- Why Hann? Reduces spectral leakage; the tradeoff is a broader main lobe.
- Why use two groups? Valid DTMF contains one low and one high tone, not any two largest spectral bins.
- Why use thresholds? Silence, noise, single tones and ambiguous frequency combinations must not be accepted automatically.
- What is SNR? 10 log10(signal power / noise power); AWGN variance is signal power divided by 10^(SNR/10).
- Why test 600 trials? 50 per key, eight SNR points; avoids conclusions from just one noise realization.
- Why did Goertzel run slower in the initial Python benchmark? Eight compiled filter calls and shared processing overhead versus optimized NumPy FFT. Complexity/operation counts and measured runtime are distinct.
- Why use Goertzel? It directly evaluates the eight frequencies; streaming state can be small on embedded systems, though our SciPy implementation stores filter arrays.
- How do repeated keys work? Two matching frames confirm, two misses release. A gap allows a repeated identical key to become a new event.
- Why is match rate not enough? Insertions can increase errors even with high correct-match rate. At −5 dB the sequence test inserted 36 events; the insertion-aware error rate was ~15.4%.
- Why can real accuracy differ? Nonwhite noise, gain, reverberation, clipping, response imbalance, variable tone durations and approximate SNR estimation. Point to actual data, not hypothetical numbers.
- How was real SNR estimated? Initial quiet power and central detected event power; subtract quiet power from tone-plus-noise power and take the logarithmic ratio. It is conditional and approximate.
