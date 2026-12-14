"""Tkinter teaching GUI: interactive isolated-key and sequence decoding."""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from src.dsp import FS, KEYS, FREQ, PAIRS, tone, sequence, add_noise, add_sequence_noise, spectrum, detect
from src.audio import decode, read_wav, record, save_wav
ROOT=Path(__file__).resolve().parent

class App:
    def __init__(self, root):
        self.root=root; root.title('DTMF Lab | FFT & Goertzel'); root.geometry('1100x740'); root.minsize(900,600)
        self.rng=np.random.default_rng(42); self.pool=ThreadPoolExecutor(1); self.x=None
        self.method=tk.StringVar(value='fft'); self.snr=tk.DoubleVar(value=10); self.ms=tk.IntVar(value=100); self.keys=tk.StringVar(value='52839017'); self.status=tk.StringVar(value='Select a key to inspect its spectrum.'); self.details=tk.StringVar(value='')
        self.seconds=tk.IntVar(value=10)
        top=ttk.Frame(root,padding=(15,12)); top.pack(fill='x'); ttk.Label(top,text='DTMF SIGNAL LAB',font=('Segoe UI',19,'bold')).pack(anchor='w'); ttk.Label(top,text='8 kHz  |  Dual-tone synthesis  |  Noise and detection  |  Real microphone decoding').pack(anchor='w')
        body=ttk.Frame(root,padding=(15,0,15,12)); body.pack(fill='both',expand=True); controls=ttk.Frame(body,padding=(0,0,14,0)); controls.pack(side='left',fill='y'); plots=ttk.Frame(body);plots.pack(side='right',fill='both',expand=True)
        ttk.Label(controls,text='1  Choose a key',font=('Segoe UI',12,'bold')).pack(anchor='w'); grid=ttk.Frame(controls);grid.pack(pady=6,fill='x')
        for i,k in enumerate(KEYS): ttk.Button(grid,text=k,width=6,command=lambda k=k:self.single(k)).grid(row=i//3,column=i%3,padx=2,pady=2,sticky='ew')
        ttk.Label(controls,text='2  Detector settings',font=('Segoe UI',12,'bold')).pack(anchor='w',pady=(12,3)); ttk.Combobox(controls,textvariable=self.method,values=['fft','goertzel'],state='readonly',width=20).pack(fill='x')
        ttk.Label(controls,text='SNR (dB):').pack(anchor='w',pady=(6,0)); tk.Scale(controls,variable=self.snr,from_=-5,to=30,orient='horizontal',resolution=1,length=220,highlightthickness=0).pack(fill='x')
        ttk.Label(controls,text='Tone duration (ms):').pack(anchor='w'); ttk.Combobox(controls,textvariable=self.ms,values=[50,75,100],state='readonly').pack(fill='x')
        ttk.Label(controls,text='3  Sequence or real data',font=('Segoe UI',12,'bold')).pack(anchor='w',pady=(12,3)); ttk.Entry(controls,textvariable=self.keys).pack(fill='x'); ttk.Button(controls,text='Simulate & decode sequence',command=self.simulate).pack(fill='x',pady=3); ttk.Button(controls,text='Play last signal',command=self.play).pack(fill='x',pady=3); ttk.Button(controls,text='Open WAV & decode',command=self.open).pack(fill='x',pady=3)
        row=ttk.Frame(controls);row.pack(fill='x',pady=3); ttk.Label(row,text='Record (s)').pack(side='left');ttk.Spinbox(row,from_=3,to=60,textvariable=self.seconds,width=5).pack(side='right')
        self.recbutton=ttk.Button(controls,text='Record microphone & decode',command=self.capture); self.recbutton.pack(fill='x',pady=3); ttk.Button(controls,text='Show Monte Carlo results',command=self.performance).pack(fill='x',pady=3)
        ttk.Label(plots,textvariable=self.status,wraplength=750,font=('Segoe UI',13,'bold')).pack(anchor='w'); ttk.Label(plots,textvariable=self.details,wraplength=750).pack(anchor='w',pady=5)
        self.fig=Figure(figsize=(7,5),dpi=100,layout='constrained'); self.ax1=self.fig.add_subplot(211); self.ax2=self.fig.add_subplot(212);self.canvas=FigureCanvasTkAgg(self.fig,master=plots);self.canvas.get_tk_widget().pack(fill='both',expand=True)
        self.single('5');root.protocol('WM_DELETE_WINDOW',self.close)
    def close(self):
        self.pool.shutdown(wait=False,cancel_futures=True);self.root.destroy()
    def single(self,k):
        self.x=add_noise(tone(k,self.ms.get()/1000),self.snr.get(),self.rng); d=detect(self.x,self.method.get()); self.status.set(f'Expected: {k}   |   Detected: {d.key or "REJECTED"}');self.details.set(f'Nominal: {PAIRS[k]} Hz | Selected: {d.low}, {d.high} Hz | Group dominance: {d.dominance[0]:.1f}, {d.dominance[1]:.1f} dB | Twist: {d.twist:.1f} dB | {d.reason}')
        self.draw(self.x,self.x,[])
    def draw(self,x,segment,events):
        self.ax1.clear();self.ax2.clear();self.ax1.plot(np.arange(len(x))/FS,x,linewidth=.7);self.ax1.set(xlabel='Time (s)',ylabel='Amplitude (FS)',title='Received waveform')
        for e in events: self.ax1.axvspan(e.start,e.end,alpha=.13);self.ax1.text((e.start+e.end)/2,.93,e.key,transform=self.ax1.get_xaxis_transform(),ha='center')
        if len(segment)>=16:
            f,a=spectrum(segment);self.ax2.plot(f,a);self.ax2.set(xlim=(550,1750),xlabel='Frequency (Hz)',ylabel='Amplitude (FS)',title='Hann-windowed FFT spectrum (display for either detector)')
            for hz in FREQ:self.ax2.axvline(hz,linestyle=':',alpha=.35)
        for ax in (self.ax1,self.ax2):ax.grid(alpha=.2)
        self.canvas.draw_idle()
    def decoded(self,x,label,expected=None):
        self.x=x; result,events=decode(x,self.method.get()); self.status.set(f'{label}: {result or "no keys detected"}');self.details.set((f'Expected: {expected} | ' if expected else '')+f'{self.method.get().upper()} | {len(events)} events | spectrum of first detected event')
        segment=x[int(events[0].start*FS):int(events[0].end*FS)] if events else x[:800];self.draw(x,segment,events)
    def simulate(self):
        keys=self.keys.get().strip()
        if not keys or any(k not in KEYS for k in keys):messagebox.showerror('Invalid sequence','Use only 0-9, * and #.');return
        x=add_sequence_noise(sequence(keys,self.ms.get()/1000),self.snr.get(),self.rng);self.decoded(x,'Decoded sequence',keys)
    def open(self):
        path=filedialog.askopenfilename(filetypes=[('WAV audio','*.wav')]);
        if path:
            try:self.decoded(read_wav(path)[0],Path(path).name)
            except Exception as e:messagebox.showerror('WAV error',str(e))
    def play(self):
        if self.x is None:return
        try:
            import sounddevice as sd
            sd.play(.8*self.x/max(1,np.max(np.abs(self.x))),FS)
        except Exception as e:messagebox.showerror('Audio unavailable',str(e))
    def capture(self):
        try:seconds=int(self.seconds.get());assert 3<=seconds<=60
        except Exception:messagebox.showerror('Duration','Choose 3 to 60 seconds.');return
        self.recbutton.config(state='disabled');self.status.set(f'Recording for {seconds} seconds — press phone keys now.');self.details.set('Leave gaps between tones.');future=self.pool.submit(record,seconds)
        def poll():
            if not future.done():self.root.after(100,poll);return
            self.recbutton.config(state='normal')
            try:
                x,rate=future.result();path=ROOT/'data/live_demo.wav';save_wav(path,x,rate);self.decoded(read_wav(path)[0],'Microphone decoded')
            except Exception as e:self.status.set('Microphone error');messagebox.showerror('Recording error',str(e))
        self.root.after(100,poll)
    def performance(self):
        import csv
        path=ROOT/'data/results/snr.csv'
        if not path.exists():messagebox.showinfo('Results','Run python generate_all_figures.py first.');return
        with path.open() as f: rows=list(csv.DictReader(f))
        self.status.set('Monte Carlo simulation: 600 trials per SNR');self.details.set('Measured isolated-tone accuracy, 100 ms, Gaussian white noise.');self.ax1.clear();self.ax2.clear()
        for m in ('fft','goertzel'):
            r=[a for a in rows if a['method']==m];self.ax1.plot([float(a['snr_db']) for a in r],[float(a['accuracy_pct']) for a in r],marker='o',label=m.upper());self.ax2.plot([float(a['snr_db']) for a in r],[int(a['rejected']) for a in r],marker='s',label=m.upper())
        self.ax1.set(xlabel='SNR (dB)',ylabel='Correct (%)',ylim=(0,103));self.ax2.set(xlabel='SNR (dB)',ylabel='Rejected trials');
        for ax in (self.ax1,self.ax2):ax.legend();ax.grid(alpha=.2)
        self.canvas.draw_idle()

def main():
    root=tk.Tk();App(root);root.mainloop()

if __name__=='__main__':main()
