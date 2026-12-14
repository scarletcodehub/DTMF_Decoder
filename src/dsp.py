"""Signal synthesis and shared FFT/Goertzel decision logic (8 kHz)."""
from dataclasses import dataclass
from functools import lru_cache
import numpy as np
from scipy.signal import lfilter

FS = 8000
LOW = np.array([697, 770, 852, 941])
HIGH = np.array([1209, 1336, 1477, 1633])
FREQ = np.r_[LOW, HIGH]
GRID = ('123A', '456B', '789C', '*0#D')
KEYS = '123456789*0#'
PAIRS = {key: (int(LOW[i]), int(HIGH[j])) for i, row in enumerate(GRID)
         for j, key in enumerate(row) if key in KEYS}
EPS = 1e-15

@dataclass(frozen=True)
class Thresholds:
    rms: float = .004
    fraction: float = .075
    dominance_db: float = 6.
    twist_db: float = 8.

DEFAULT = Thresholds()

@dataclass
class Detection:
    key: str | None
    low: int
    high: int
    fractions: np.ndarray
    rms: float
    dominance: tuple[float, float]
    twist: float
    reason: str


def tone(key, duration=.1, fs=FS, amplitude=.4, phases=(0., 0.)):
    """Amplitude is per sinusoid; default sum is bounded by 0.8 full scale."""
    f1, f2 = PAIRS[key]
    t = np.arange(round(duration * fs)) / fs
    return amplitude * (np.sin(2*np.pi*f1*t+phases[0]) + np.sin(2*np.pi*f2*t+phases[1]))


def sequence(keys, duration=.1, gap=.15, fs=FS, lead=.3):
    silence = np.zeros(round(gap*fs))
    return np.concatenate([np.zeros(round(lead*fs))] +
                          [part for k in keys for part in (tone(k, duration, fs), silence)])


def add_noise(x, snr_db, rng):
    """Independent Gaussian samples; target SNR is in expectation."""
    power = np.mean(np.asarray(x)**2)
    return x + rng.normal(0, np.sqrt(power / 10**(snr_db/10)), len(x))


def add_sequence_noise(x, snr_db, rng):
    """Set noise power relative to active tone samples (not inter-tone silence)."""
    active = np.asarray(x)[np.asarray(x) != 0]
    power = np.mean(active**2) if len(active) else 0.
    return x + rng.normal(0, np.sqrt(power/10**(snr_db/10)), len(x))


@lru_cache(maxsize=64)
def analysis_setup(n, fs):
    w = np.hanning(n)
    # Zero padding samples the DTFT more densely, not improved physical resolution.
    nfft = 1 << int(np.ceil(np.log2(4*n)))
    bins = FREQ*nfft/fs
    return w, nfft, bins, 2*np.cos(2*np.pi*FREQ/fs)


def spectrum(x, fs=FS, window=True):
    x = np.asarray(x, dtype=float)
    w, nfft, _, _ = analysis_setup(len(x), fs)
    if not window:
        w = np.ones(len(x))
    z = np.fft.rfft((x-x.mean())*w, nfft)
    return np.fft.rfftfreq(nfft, 1/fs), 2*np.abs(z)/w.sum()


def features(x, method='fft', fs=FS):
    x = np.asarray(x, dtype=float)
    if len(x) < 16 or not np.all(np.isfinite(x)):
        return np.zeros(8), 0.
    x = x-x.mean()
    p = np.mean(x*x)
    w, nfft, bins, coeff = analysis_setup(len(x), fs)
    xw = x*w
    if method == 'fft':
        # Linear interpolation of power at the eight nominal frequencies.
        z = np.abs(np.fft.rfft(xw, nfft))**2
        e = np.interp(bins, np.arange(len(z)), z)
    elif method == 'goertzel':
        # lfilter implements s[n]=xw[n]+c*s[n-1]-s[n-2] in compiled code.
        e = []
        for c in coeff:
            s = lfilter([1.], [1., -c, 1.], xw)
            e.append(max(0., s[-1]**2+s[-2]**2-c*s[-1]*s[-2]))
        e = np.array(e)
    else:
        raise ValueError('method must be fft or goertzel')
    return 2*e/(w.sum()**2*max(p, EPS)), float(np.sqrt(p))


def decide(f, rms, limits=DEFAULT):
    i, j = int(np.argmax(f[:4])), int(np.argmax(f[4:]))
    a, b = f[i], f[j+4]
    d1 = 10*np.log10((a+EPS)/(np.sort(f[:4])[-2]+EPS))
    d2 = 10*np.log10((b+EPS)/(np.sort(f[4:])[-2]+EPS))
    twist = 10*np.log10((a+EPS)/(b+EPS))
    key = GRID[i][j]
    reason = ('silence' if rms < limits.rms else 'weak component' if min(a,b)<limits.fraction
              else 'ambiguous group' if min(d1,d2)<limits.dominance_db
              else 'unbalanced tones' if abs(twist)>limits.twist_db
              else 'unsupported A-D key' if key not in KEYS else 'accepted')
    return Detection(key if reason=='accepted' else None, int(LOW[i]), int(HIGH[j]),
                     f, rms, (float(d1),float(d2)), float(twist), reason)


def detect(x, method='fft', fs=FS, limits=DEFAULT):
    return decide(*features(x, method, fs), limits)
