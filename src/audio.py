"""WAV I/O, resampling, continuous decoding, and microphone acquisition."""
from dataclasses import dataclass
from math import gcd
from pathlib import Path
import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly
from .dsp import FS, detect, EPS

@dataclass
class Event:
    key: str
    start: float
    end: float


def decode(x, method='fft', fs=FS, frame_ms=40, hop_ms=10):
    """Two matching frames confirm a key; two misses release it.
    Repeated identical keys need a gap; use >= 100 ms in the experiment.
    Times approximate detected frame support, not physical tone boundaries.
    """
    n, h = round(fs*frame_ms/1000), round(fs*hop_ms/1000)
    events = []
    candidate = active = None
    count = misses = 0
    start = end = 0
    for i in range(0, max(0,len(x)-n+1), h):
        k = detect(x[i:i+n], method, fs).key
        if k == active and active is not None:
            misses = 0; end = i+n; candidate = None; count = 0
            continue
        if active is not None:
            misses += 1
            if misses >= 2:
                events.append(Event(active,start/fs,end/fs)); active = None; misses = 0
        if k is None:
            candidate = None; count = 0; continue
        if k == candidate:
            count += 1
        else:
            candidate = k; count = 1
        if count >= 2 and active is None:
            active = k; start = max(0,i-h); end = i+n; candidate = None; count = 0
    if active is not None:
        events.append(Event(active,start/fs,end/fs))
    return ''.join(e.key for e in events), events


def read_wav(path):
    rate, x = wavfile.read(path)
    if x.dtype.kind == 'u':
        half = (np.iinfo(x.dtype).max+1)/2
        x = (x.astype(float)-half)/half
    elif x.dtype.kind == 'i':
        x = x.astype(float)/(-np.iinfo(x.dtype).min)
    else:
        x = x.astype(float)
    clipping = float(np.mean(np.abs(x)>=.999))
    if x.ndim == 2:
        x = x.mean(axis=1)
    if rate != FS:
        g = gcd(rate,FS); x = resample_poly(x,FS//g,rate//g)
    return x, rate, clipping


def save_wav(path, x, fs=FS):
    Path(path).parent.mkdir(parents=True,exist_ok=True)
    wavfile.write(path,fs,np.asarray(x,dtype=np.float32))


def record(seconds, device=None):
    import sounddevice as sd
    # Use the device's native rate and retain that raw recording.
    rate = int(sd.query_devices(device,'input')['default_samplerate'])
    x = sd.rec(round(seconds*rate),samplerate=rate,channels=1,dtype='float32',device=device)
    sd.wait()
    return x[:,0], rate


def estimate_snr(x, events, quiet_seconds=.8, fs=FS):
    """Power from initial quiet interval and central halves of detected tones.
    Conditional on detections; not independent ground-truth SNR.
    """
    quiet = x[:round(quiet_seconds*fs)]
    if len(quiet)<16 or not events:
        return None
    noise = np.mean((quiet-quiet.mean())**2)
    parts = []
    for e in events:
        if e.start < quiet_seconds:
            continue
        a,b = int((.75*e.start+.25*e.end)*fs), int((.25*e.start+.75*e.end)*fs)
        y = x[a:b]
        if len(y)>0: parts.append(np.mean((y-y.mean())**2))
    if not parts or noise<=EPS or np.mean(parts)<=noise:
        return None
    return float(10*np.log10((np.mean(parts)-noise)/noise))


def alignment(reference, predicted):
    """Levenshtein alignment: return matches, substitutions, deletions, insertions."""
    m,n=len(reference),len(predicted)
    d=np.zeros((m+1,n+1),dtype=int); d[:,0]=range(m+1); d[0,:]=range(n+1)
    for i in range(1,m+1):
        for j in range(1,n+1):
            d[i,j]=min(d[i-1,j]+1,d[i,j-1]+1,d[i-1,j-1]+(reference[i-1]!=predicted[j-1]))
    i,j=m,n; matches=sub=delete=insert=0
    while i or j:
        if i and j and d[i,j]==d[i-1,j-1]+(reference[i-1]!=predicted[j-1]):
            if reference[i-1]==predicted[j-1]: matches+=1
            else: sub+=1
            i-=1;j-=1
        elif i and d[i,j]==d[i-1,j]+1: delete+=1;i-=1
        else: insert+=1;j-=1
    return matches,sub,delete,insert
