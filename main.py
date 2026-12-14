"""Command-line entry point: simulation, guided collection, decoding and demo."""
import argparse, csv, datetime, time
from pathlib import Path
import numpy as np
from src.dsp import KEYS, FS, sequence, add_noise, add_sequence_noise
from src.audio import record, save_wav, read_wav, decode
ROOT=Path(__file__).resolve().parent
RAW=ROOT/'data/raw'
MANIFEST=RAW/'manifest.csv'
FIELDS=['file','condition','expected','quiet_seconds','distance_cm','device','notes']
CONDITIONS={'quiet_near':20,'quiet_far':100,'noisy_far':100}


def append_record(path, row):
    exists=path.exists()
    with path.open('a',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=FIELDS)
        if not exists: w.writeheader()
        w.writerow(row)


def collect(repeats=5, seconds=15, device=None):
    rng=np.random.default_rng(721)
    RAW.mkdir(parents=True,exist_ok=True)
    print('Use a phone keypad app that plays actual DTMF (not click sounds).')
    print('Keep the first second silent, then press each listed key for ~100-200 ms, with ~200 ms gaps.')
    print('Recordings are saved at the microphone native sample rate. Keep ambient noise during the silence.')
    phone=input('Phone/app name: ').strip() or 'not specified'
    for cond, distance in CONDITIONS.items():
        print(f'\nCondition {cond}: phone {distance} cm from microphone.')
        print('Use background noise (e.g. fan) only for noisy_far; do not change gain within a take.')
        notes=input('Describe actual room/noise/distance, or type skip: ').strip()
        if notes.lower()=='skip': continue
        for r in range(repeats):
            expected=''.join(rng.permutation(list(KEYS)))
            while True:
                print(f'\nTake {r+1}/{repeats}: {" ".join(expected)}')
                input('Press Enter to start. Wait one second before the first tone. ')
                print('RECORDING NOW',flush=True)
                x,rate=record(seconds,device)
                print('Finished. Peak level:',round(float(np.max(np.abs(x))),3))
                stamp=datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f')
                name=f'{cond}_{r+1}_{stamp}.wav'; save_wav(RAW/name,x,rate)
                check,_,_=read_wav(RAW/name)
                print('FFT decoded (diagnostic only):',decode(check)[0] or '(none)')
                answer=input('Did you actually press the listed sequence correctly? [y/r retry/q quit]: ').strip().lower()
                if answer=='q': print('Unlabelled raw take retained.'); return
                if answer=='y':
                    append_record(MANIFEST,dict(file=name,condition=cond,expected=expected,quiet_seconds=.8,distance_cm=distance,device=phone,notes=notes)); break
                print('Unlabelled raw take retained; retrying.')
    print('Done. Run python generate_all_figures.py to analyze the dataset.')


def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='cmd',required=True)
    s=sub.add_parser('simulate'); s.add_argument('keys',nargs='?',default='52839017'); s.add_argument('--snr',type=float,default=10); s.add_argument('--method',choices=['fft','goertzel'],default='fft'); s.add_argument('--output',default='data/synthetic_demo.wav')
    d=sub.add_parser('decode'); d.add_argument('file'); d.add_argument('--method',choices=['fft','goertzel'],default='fft')
    r=sub.add_parser('record'); r.add_argument('--seconds',type=float,default=12); r.add_argument('--output',default='data/live_demo.wav'); r.add_argument('--device',type=int); r.add_argument('--method',choices=['fft','goertzel'],default='fft')
    c=sub.add_parser('collect'); c.add_argument('--repeats',type=int,default=5); c.add_argument('--seconds',type=float,default=15); c.add_argument('--device',type=int)
    sub.add_parser('devices'); sub.add_parser('figures'); sub.add_parser('gui')
    a=p.parse_args()
    if a.cmd=='collect': collect(a.repeats,a.seconds,a.device); return
    if a.cmd=='devices':
        import sounddevice as sd
        print(sd.query_devices()); return
    if a.cmd=='figures':
        from generate_all_figures import main as run
        run(); return
    if a.cmd=='gui':
        from app import main as run
        run(); return
    if a.cmd=='simulate':
        if not a.keys or any(k not in KEYS for k in a.keys): p.error('Use only 0-9, * and #.')
        x=add_sequence_noise(sequence(a.keys),a.snr,np.random.default_rng(42)); save_wav(a.output,x); print('Expected:',a.keys)
    elif a.cmd=='record':
        input('Press Enter to start recording.'); print('Recording...',flush=True)
        raw,rate=record(a.seconds,a.device); save_wav(a.output,raw,rate); x,_,_=read_wav(a.output)
    else: x,_,_=read_wav(a.file)
    result,events=decode(x,a.method)
    for e in events: print(f'{e.start:6.3f}–{e.end:6.3f}s   {e.key}')
    print('Decoded:',result or '(none)')

if __name__=='__main__': main()
