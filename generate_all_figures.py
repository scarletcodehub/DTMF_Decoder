"""Reproduce every report plot and table. Run from any directory."""
import csv, time, json
from collections import defaultdict
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from src.dsp import *
from src.audio import decode, read_wav, estimate_snr, alignment
ROOT=Path(__file__).resolve().parent
FIG=ROOT/'figures'; RES=ROOT/'data/results'; RAW=ROOT/'data/raw'; REPORT=ROOT/'report'
METHODS=('fft','goertzel')
SNRS=np.arange(-5,31,5); TRIALS=600


def save(name):
    plt.savefig(FIG/(name+'.png'),dpi=165,bbox_inches='tight'); plt.close()


def table(name, rows):
    with (RES/(name+'.csv')).open('w',newline='',encoding='utf-8') as f:
        w=csv.writer(f); w.writerows(rows)


def trial(rng, key, db, duration=.1):
    return add_noise(tone(key,duration,phases=rng.uniform(0,2*np.pi,2)),db,rng)


def main():
    for p in (FIG,RES,REPORT): p.mkdir(parents=True,exist_ok=True)
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'axes.grid':True,'grid.alpha':.2})
    # W1: waveform, windowing and all 12 spectra.
    x=tone('5'); t=np.arange(len(x))/FS
    fig,ax=plt.subplots(1,2,figsize=(8.5,2.4)); ax[0].plot(t[:160]*1000,x[:160]); ax[0].set(xlabel='Time (ms)',ylabel='Amplitude (FS)',title='Key 5: waveform')
    for w,label in [(False,'Rectangular'),(True,'Hann')]:
        f,a=spectrum(x,window=w); ax[1].plot(f,20*np.log10(np.maximum(a,1e-6)),label=label)
    ax[1].set(xlim=(500,1700),ylim=(-75,0),xlabel='Frequency (Hz)',ylabel='Amplitude (dB FS)',title='Window comparison');ax[1].legend(fontsize=8);fig.tight_layout();save('wave_window')
    fig,axs=plt.subplots(3,4,figsize=(9,5.1),sharex=True,sharey=True)
    for k,ax in zip(KEYS,axs.flat):
        f,a=spectrum(tone(k)); ax.plot(f,a); ax.set(xlim=(550,1700),ylim=(0,.47),title=f'{k}: {PAIRS[k][0]}, {PAIRS[k][1]} Hz');ax.tick_params(labelsize=8)
    fig.supxlabel('Frequency (Hz)');fig.supylabel('Amplitude (FS)');fig.tight_layout();save('spectra_12')
    # Separate development set: threshold selection under weak tones and invalid inputs.
    rng=np.random.default_rng(111); dev=[]
    for i in range(360):
        k=KEYS[i%12]; x=trial(rng,k,[-5,0,5][(i//12)%3]); dev.append((k,*features(x)))
    for i in range(360):
        n=np.arange(800); x=rng.normal(0,.2,800) if i%3==0 else .4*np.sin(2*np.pi*rng.choice(FREQ)*n/FS)+rng.normal(0,.04,800) if i%3==1 else np.zeros(800)
        dev.append((None,*features(x)))
    cal=[]
    for frac in [.05,.075,.10,.15]:
        for dom in [3.,6.,9.]:
            lim=Thresholds(fraction=frac,dominance_db=dom)
            correct=sum(decide(f,r,lim).key==k for k,f,r in dev[:360]); false=sum(decide(f,r,lim).key is not None for k,f,r in dev[360:])
            cal.append([frac,dom,correct/3.6,false/3.6])
    table('threshold_calibration',[['fraction','dominance_db','valid_accuracy_pct','invalid_false_accept_pct']]+cal)
    # Independent test seed; exactly 50 repetitions per key at each SNR.
    rng=np.random.default_rng(2026); rates={m:[] for m in METHODS}; rows=[]
    for db in SNRS:
        counts={m:[0,0,0] for m in METHODS}
        for k in KEYS:
            for _ in range(TRIALS//12):
                y=trial(rng,k,db)
                for m in METHODS:
                    out=detect(y,m).key; counts[m][0 if out==k else 1 if out is None else 2]+=1
        for m in METHODS:
            c,r,w=counts[m]; rates[m].append(100*c/TRIALS); rows.append([db,m,c,r,w,TRIALS,100*c/TRIALS])
    table('snr',[['snr_db','method','correct','rejected','wrong','trials','accuracy_pct']]+rows)
    plt.figure(figsize=(6,2.65))
    for m in METHODS: plt.plot(SNRS,rates[m],marker='o',label=m.upper())
    plt.xlabel('SNR (dB)');plt.ylabel('Correct detection (%)');plt.ylim(0,103);plt.xticks(SNRS);plt.legend();save('snr')
    # Sequence baseline: same segmentation as the real test, 20 permutations per point.
    seq_rates={m:[] for m in METHODS}; seq_rows=[]; rng=np.random.default_rng(2027)
    for db in SNRS:
        count={m:0 for m in METHODS}; ins={m:0 for m in METHODS}
        for _ in range(20):
            keys=''.join(rng.permutation(list(KEYS)))
            y=add_sequence_noise(sequence(keys,lead=1.),db,rng)
            for m in METHODS:
                matches,_,_,insertions=alignment(keys,decode(y,m)[0]); count[m]+=matches; ins[m]+=insertions
        for m in METHODS:
            seq_rates[m].append(100*count[m]/240); seq_rows.append([db,m,count[m],ins[m],240,100*count[m]/240])
    table('sequence_snr',[['snr_db','method','matches','insertions','expected_count','accuracy_pct']]+seq_rows)
    plt.figure(figsize=(6,2.65))
    for m in METHODS: plt.plot(SNRS,seq_rates[m],marker='o',label=m.upper())
    plt.xlabel('Active-tone SNR (dB)');plt.ylabel('Aligned matches (%)');plt.ylim(0,103);plt.xticks(SNRS);plt.legend();save('sequence_snr')
    # Minimum duration extension, fixed -5 and 10 dB, isolated tones.
    rng=np.random.default_rng(616); durations=[10,20,30,40,50,75,100]; duration_rows=[]
    plt.figure(figsize=(6,2.65))
    for db in [-5,10]:
        for m in METHODS:
            vals=[]
            # Same random realization per algorithm for each SNR.
            local=np.random.default_rng(616+db)
            for ms in durations:
                count=sum(detect(trial(local,k,db,ms/1000),m).key==k for k in KEYS for _ in range(25))
                vals.append(count/3); duration_rows.append([ms,db,m,count,300,count/3])
            plt.plot(durations,vals,marker='o',label=f'{m.upper()}, {db} dB')
    plt.xlabel('Tone duration (ms)');plt.ylabel('Correct detection (%)');plt.ylim(0,103);plt.legend(fontsize=8);save('duration')
    table('duration',[['ms','snr_db','method','correct','trials','accuracy_pct']]+duration_rows)
    # Warmed end-to-end single-frame timing, same frames, median over 7 batches.
    rng=np.random.default_rng(8); frames=[trial(rng,KEYS[i%12],10) for i in range(120)]
    timings={}
    for m in METHODS:
        for x in frames: detect(x,m)
        elapsed=[]
        for _ in range(7):
            t=time.perf_counter_ns()
            for x in frames: detect(x,m)
            elapsed.append((time.perf_counter_ns()-t)/len(frames)/1000)
        timings[m]=float(np.median(elapsed))
    table('benchmark',[['method','median_us_per_frame']]+[[m,timings[m]] for m in METHODS])
    # Real recordings only; no synthetic substitute. Manifest holds ground truth.
    real=[]; summary=[]; groups=defaultdict(list); manifest=RAW/'manifest.csv'; first=None
    if manifest.exists():
        with manifest.open(newline='',encoding='utf-8') as f:
            for row in csv.DictReader(f):
                path=RAW/row['file']; x,rate,clip=read_wav(path)
                for m in METHODS:
                    result,events=decode(x,m); match,sub,dele,ins=alignment(row['expected'],result)
                    snr=estimate_snr(x,events,float(row['quiet_seconds']))
                    entry=[row['file'],row['condition'],m,row['expected'],result,match,sub,dele,ins,len(row['expected']),snr,100*clip,rate]
                    real.append(entry); groups[(row['condition'],m)].append(entry)
                    if first is None and events: first=(x,events[0])
    table('real_trials',[['file','condition','method','expected','decoded','matches','substitutions','deletions','insertions','expected_count','snr_db','clipping_pct','native_fs']]+real)
    for (cond,m),entries in sorted(groups.items()):
        total=sum(e[9] for e in entries); matches=sum(e[5] for e in entries); estimates=[e[10] for e in entries if e[10] is not None]
        s=float(np.mean(estimates)) if estimates else None
        sim=float(np.interp(s,SNRS,seq_rates[m])) if s is not None and -5<=s<=30 else None
        summary.append([cond,m,total,100*matches/total,sum(e[8] for e in entries),s,sim,100*matches/total-sim if sim is not None else None])
    table('real_summary',[['condition','method','expected_count','accuracy_pct','insertions','mean_snr_db','simulated_accuracy_pct','real_minus_sim_pp']]+summary)
    if first:
        x,e=first; a,b=int(e.start*FS),int(e.end*FS); y=x[a:b]
        fig,ax=plt.subplots(1,2,figsize=(8,2.35)); ax[0].plot(np.arange(len(y))/FS*1000,y);ax[0].set(xlabel='Time (ms)',ylabel='Amplitude (FS)',title=f'Recorded event {e.key}')
        f,z=spectrum(y);ax[1].plot(f,z);ax[1].set(xlim=(500,1800),xlabel='Frequency (Hz)',ylabel='Amplitude (FS)',title='Measured spectrum');fig.tight_layout();save('real_wave')
    if summary:
        ff=[r for r in summary if r[1]=='fft']; pos=np.arange(len(ff));plt.figure(figsize=(6,2.5));plt.bar(pos-.18,[r[3] for r in ff],.36,label='Real');plt.bar(pos+.18,[r[6] if r[6] is not None else np.nan for r in ff],.36,label='Simulation at estimated SNR');plt.xticks(pos,[r[0].replace('_',' ') for r in ff],rotation=12);plt.ylabel('Correct (%)');plt.ylim(0,110);plt.legend(fontsize=8);save('real_comparison')
    else:
        for name in ['real_wave','real_comparison']:
            (FIG/(name+'.png')).unlink(missing_ok=True)
    # Optional speech study: speech recordings must be real, not synthetic noise.
    speech=[]
    for path in sorted((ROOT/'data/speech').glob('*.wav')):
        x,_,_=read_wav(path)
        for m in METHODS:
            _,events=decode(x,m); mins=len(x)/FS/60
            speech.append([path.name,m,mins,len(events),len(events)/mins if mins else 0])
    table('talk_off',[['file','method','minutes','false_events','false_events_per_minute']]+speech)
    # LaTeX tables/macros derived from exactly these computed values.
    def fmt(v): return '--' if v is None else f'{v:.1f}'
    def esc(s): return s.replace('_',r'\_')
    with (REPORT/'results.tex').open('w',encoding='utf-8') as out:
        for m in METHODS:
            name='FFT' if m=='fft' else 'Goertzel'; out.write('\\newcommand{\\'+name+'Time}{'+f'{timings[m]:.1f}'+'}\n')
        out.write('\\newcommand{\\CalibrationAccuracy}{'+f'{next(r[2] for r in cal if r[0]==.075 and r[1]==6):.1f}'+'}\n')
        out.write('\\newcommand{\\CalibrationFalse}{'+f'{next(r[3] for r in cal if r[0]==.075 and r[1]==6):.1f}'+'}\n')
        out.write('\\newcommand{\\SNRRows}{\n')
        for i,db in enumerate(SNRS): out.write(f'{db} & {rates["fft"][i]:.1f} & {rates["goertzel"][i]:.1f} '+r'\\'+'\n')
        out.write('}\n\\newcommand{\\SequenceRows}{\n')
        for i,db in enumerate(SNRS): out.write(f'{db} & {seq_rates["fft"][i]:.1f} & {seq_rates["goertzel"][i]:.1f} '+r'\\'+'\n')
        out.write('}\n\\newcommand{\\CombinedRows}{\n')
        for i,db in enumerate(SNRS): out.write(f'{db} & {rates["fft"][i]:.1f} & {rates["goertzel"][i]:.1f} & {db} & {seq_rates["fft"][i]:.1f} & {seq_rates["goertzel"][i]:.1f} '+r'\\'+'\n')
        out.write('}\n\\newcommand{\\RealRows}{\n')
        if not summary: out.write(r'\multicolumn{7}{c}{Pending acquisition: no real recordings supplied.}\\'+'\n')
        else:
            for cond,m,n,acc,ins,s,sim,gap in summary: out.write(f'{esc(cond)} & {m} & {n} & {fmt(s)} & {fmt(acc)} & {fmt(sim)} & {fmt(gap)} '+r'\\'+'\n')
        out.write('}\n')
        out.write('\\newcommand{\\RealStatus}{'+('Real data processed; inspect the CSV for per-take errors and clipping.' if summary else 'No microphone data have been supplied; experimental results and live validation remain pending.')+'}\n')
    print('SNR accuracy:',rates);print('Sequence accuracy:',seq_rates);print('Median microseconds per frame:',timings);print('Real labelled takes:',len(real)//2)

if __name__=='__main__': main()
