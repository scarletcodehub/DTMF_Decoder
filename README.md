# DTMF Decoder — Topic 7

An 8 kHz DSP and communications mini-project for fourth-year Computer Systems Engineering. The repository contains a tested simulation, FFT and Goertzel detectors, an interactive desktop simulator, WAV and microphone sequence decoding, guided real-data collection, reproducible figures and a six-page LaTeX report.

**Status:** Simulation and software tests have been executed. Real recordings, the measured-versus-simulated discussion, the actual weekly contribution logs and the live demonstration still need your team. There is no fabricated acoustic data. `data/synthetic_demo.wav` is explicitly simulated.

## 1. Open and run in VS Code (Windows)

1. Extract the entire ZIP into one folder. Open **File → Open Folder** in VS Code and select `DTMF_Decoder`, not just `app.py`.
2. Install Python 3.10–3.13 (the official Windows installer includes Tk by default). Enable the Python and Python Debugger extensions in VS Code. Open Terminal → New Terminal.
3. Run the following in PowerShell. Activation is not required, avoiding PowerShell execution-policy issues.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

If `py` is not found, replace the first command with `python -m venv .venv`. Alternatively, double-click `setup_windows.bat` once and `run_gui.bat` thereafter. In VS Code choose the `.venv\Scripts\python.exe` interpreter via **Python: Select Interpreter**. Press F5 with `DTMF simulator (GUI)` selected to launch the app. On macOS/Linux use `python3 -m venv .venv`, `.venv/bin/python -m pip install -r requirements.txt`, and `.venv/bin/python app.py`; some Linux systems require the OS packages `python3-tk` and PortAudio.

### What the GUI demonstrates

- Click any of the twelve keypad buttons to generate an isolated tone and display the waveform, FFT spectrum, expected/detected key, reference frequencies, group dominance and twist.
- Change SNR from −5 to 30 dB, change duration (50, 75, 100 ms), and click a key again. Switch FFT/Goertzel to compare their classifications. The spectral plot is always an FFT visualization, even when Goertzel is selected for detection.
- Enter a sequence such as `52839017` or `112233**00##`, click **Simulate & decode sequence** and inspect the highlighted events. Each analysis uses 40 ms windows and a 10 ms hop.
- **Play last signal** plays a level-limited version through speakers. Playback requires sounddevice and a usable audio output.
- **Open WAV & decode** accepts PCM/float WAV (including stereo and native sample rates such as 44.1 or 48 kHz).
- **Record microphone & decode** records a finite buffer, then decodes it. It is a live demonstration of audio acquisition, not a streaming detector. Recording requires a usable microphone and Windows microphone privacy permission. Use a phone producing actual DTMF audio.
- **Show Monte Carlo results** reads the actual precomputed simulation results. It does not pretend to rerun trials in the GUI; use the figure-generation command below to rerun them.

## 2. Command-line options

Use the virtual environment Python (or `python` after selecting/activating the environment).

```powershell
.\.venv\Scripts\python.exe main.py simulate "52839017" --snr 10
.\.venv\Scripts\python.exe main.py simulate "112233**00##" --snr 10 --method goertzel
.\.venv\Scripts\python.exe main.py decode data/synthetic_demo.wav
.\.venv\Scripts\python.exe main.py devices
.\.venv\Scripts\python.exe main.py record --seconds 12 --output data/live_demo.wav
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe generate_all_figures.py
```

If the wrong microphone is selected, use `main.py devices`, then add `--device INDEX` to the `record` or `collect` command. If Windows blocks access, allow desktop apps to access the microphone in Windows Privacy & security settings. Sounddevice is imported lazily, so pure simulation does not need audio hardware.

## 3. Mandatory real experiment — your only required acquisition task

Use a smartphone app that emits **actual DTMF audio**. Do not place a phone call. Make sure its sound is audible; keypad click effects are not sufficient. The GUI can play a synthetic DTMF tone for comparison, but the required dataset should use a physical phone or phone app and microphone.

Start the guided collector:

```powershell
.\.venv\Scripts\python.exe main.py collect
```

It asks for the phone/app and guides you through 3 conditions:

| Condition | Phone–microphone distance | Background | Takes | Keys |
| --- | ---: | --- | ---: | ---: |
| quiet_near | 20 cm | quiet | 5 | 60 |
| quiet_far | 100 cm | quiet | 5 | 60 |
| noisy_far | 100 cm | fan or other ambient noise | 5 | 60 |

For each take, the program displays a shuffled sequence of all 12 keys. Press Enter to start the recording, **leave the first second without keypad tones** (ambient noise should continue), then press the displayed keys in order. Hold tones for roughly 100–200 ms if the app permits, with about 200 ms of silence between keys. The default take is 15 seconds. If the phone uses fixed duration, record its actual behavior in the notes. Keep the volume/gain fixed throughout a take; avoid clipping. When finished, confirm whether you actually pressed the correct sequence; do not retry simply because the detector made a mistake. Failed acquisition attempts are retained as unlabelled raw WAV files, not scored. A labelled take is recorded in `data/raw/manifest.csv`. The dataset should ultimately have 15 labelled files / 180 intended keys.

If you need a longer recording window or a quick practice take, `main.py collect --seconds 25 --repeats 1` is supported. For the final dataset use five takes per condition; don't count practice recordings unless the protocol was followed. You may type `skip` to omit a condition when resuming collection. The manifest is appended to, so review it to avoid unintended extra labelled takes. Never delete or edit a raw recording to improve a score.

If recording separately, put WAV files in `data/raw/`, and create `manifest.csv` with these fields (one row per recording):

```csv
file,condition,expected,quiet_seconds,distance_cm,device,notes
```

Use ground truth from your actual keypad presses, include a leading quiet interval, and keep the original audio. For M4A recordings convert a copy to WAV and retain the original separately. The analysis reads only labelled WAV entries. After collection, zip `data/raw/` and send that ZIP to whoever is completing the report; no need to upload 180 separate files. You can also regenerate locally:

```powershell
.\.venv\Scripts\python.exe generate_all_figures.py
```

This creates real per-take results, condition summaries, real waveform/spectrum, and the real/simulation comparison when the manifest is present. It estimates SNR from the quiet interval and detected events, reports clipping, matches, substitutions, deletions, insertions, and compares real matches with the continuous AWGN baseline. Missing or out-of-range SNR comparisons are left blank. Inspect errors and actual conditions before submitting the report. An optional talk-off study uses speech-only `.wav` files in `data/speech/` and reports false detections per minute; no DTMF may be played during these recordings.

## 4. Reproduce the results and LaTeX report

The one-script reproduction command is `python generate_all_figures.py`. It creates all report figures and `report/results.tex` (deterministic simulations; machine-dependent timing). It also writes raw CSV result tables. The simulation has 600 trials at each SNR for both methods, balanced over all 12 keys, with identical input frames. An independent threshold study, continuous sequence baseline (240 intended keys per SNR), duration sweep, and cost benchmark are included.

The six-page report is `report/report.pdf`. Edit `report/report.tex` to enter team names, real experiment details, and specific discussion of measured results. For local compilation install a LaTeX distribution such as MiKTeX/TeX Live, or use Overleaf. Keep the relative directory structure: `report/report.tex`, `report/results.tex`, and `figures/`. In VS Code use LaTeX Workshop or run:

```powershell
cd report
pdflatex -interaction=nonstopmode -halt-on-error report.tex
pdflatex -interaction=nonstopmode -halt-on-error report.tex
cd ..
```

To use Overleaf, upload the entire project or a ZIP containing `report/` and `figures/` and set `report/report.tex` as the main document. If the compiler runs at the project root instead of the report directory, use a copy with `\graphicspath{{figures/}}`, `\input{report/results.tex}` and change `../figures/` in the two `\IfFileExists` checks to `figures/`. The local command above is the verified compilation path.

### Initial measured simulation results

| SNR | Isolated FFT | Isolated Goertzel |
| ---: | ---: | ---: |
| -5 dB | 95.0% (570/600) | 95.0% (570/600) |
| 0–30 dB (every tested point) | 100% | 100% |

Continuous sequence decoding matched 239/240 intended keys at −5 dB but inserted 36 additional events for each method. At 0 dB and higher, 240/240 matched and no extra events were detected. Do not confuse match rate with insertion-free sequence correctness. See the CSVs. A clean/nominal result is not a claim of telephone-standard compliance.

## 5. Repository map

```text
app.py                    Interactive Tkinter/Matplotlib GUI
main.py                   CLI: simulation, recording, collection, decoding
src/dsp.py                 Generator, AWGN, FFT, Goertzel, thresholds
src/audio.py               WAV I/O, resampling, event decoder, SNR, alignment
generate_all_figures.py    All report figures, tables, benchmarks and experiments
tests/test_dsp.py          Unit tests
figures/                   Generated simulation plots; real plots after acquisition
data/raw/                  Original microphone data + manifest (not supplied yet)
data/results/              Actual simulation CSVs and real-data CSV headers
report/                    LaTeX source, generated results.tex and compiled PDF
logs/                      Four blank weekly logs, to be filled truthfully
DEMO.md                    10-minute demonstration and oral-defense preparation
.vscode/                   Run/debug and test configuration
```

## 6. Git, team log, demo and submission

The project is prepared for Git. If `.git` was not preserved by extraction, run `git init`, `git add .`, and `git commit -m "DTMF project"` from the project folder after configuring your Git identity. Create a private repository in your own Git hosting account if required and push it there; no remote has been created for you. Complete the four weekly logs with actual student contributions, supervisor checkpoint and problems. Do not treat template tasks as completed work. Follow `DEMO.md` for the 10-minute presentation and 5-minute questions. Every student must understand a component they did not implement.

Before submission: collect actual data, regenerate figures, update the report discussion/team names, complete the logs, run tests, verify the PDF is 4–6 pages, and rehearse on the actual microphone. The included simulator and report are not substitutes for these physical steps.
