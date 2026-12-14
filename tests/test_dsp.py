import unittest,tempfile
from pathlib import Path
import numpy as np
from src.dsp import *
from src.audio import *

class DSPTests(unittest.TestCase):
    def test_all_keys_all_durations(self):
        for method in ('fft','goertzel'):
            for key in KEYS:
                for ms in (50,75,100):
                    with self.subTest(method=method,key=key,ms=ms):self.assertEqual(detect(tone(key,ms/1000),method).key,key)
    def test_goertzel_direct_dtft(self):
        x=tone('5');a,_=features(x,'goertzel');x=x-x.mean();w=np.hanning(len(x));z=np.exp(-2j*np.pi*np.outer(FREQ,np.arange(len(x)))/FS)@(x*w);np.testing.assert_allclose(a,2*abs(z)**2/(w.sum()**2*np.mean(x*x)),atol=1e-10)
    def test_invalid(self):
        n=np.arange(800);rng=np.random.default_rng(17)
        for method in ('fft','goertzel'):
            for x in [np.zeros(800),np.sin(2*np.pi*770*n/FS),rng.normal(0,.2,800),.4*(np.sin(2*np.pi*697*n/FS)+np.sin(2*np.pi*1633*n/FS))]:self.assertIsNone(detect(x,method).key)
    def test_sequence_repeated_keys(self):
        for method in ('fft','goertzel'):
            for ms in (50,75,100):
                key='112233**00##';x=sequence(key,ms/1000);self.assertEqual(decode(x,method)[0],key)
    def test_noise_power(self):
        x=np.tile(tone('1'),100);y=add_noise(x,5,np.random.default_rng(12));self.assertAlmostEqual(10*np.log10(np.mean(x*x)/np.mean((y-x)**2)),5,delta=.1)
    def test_wav_resampling(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'native.wav';save_wav(p,sequence('123#',fs=48000),48000);x,rate,clip=read_wav(p);self.assertEqual(rate,48000);self.assertEqual(clip,0);self.assertEqual(decode(x)[0],'123#')
    def test_alignment(self):
        self.assertEqual(alignment('123','1234'),(3,0,0,1));self.assertEqual(alignment('123','13'),(2,0,1,0));self.assertEqual(alignment('123','143'),(2,1,0,0))
    def test_snr_estimator(self):
        x=sequence('123',lead=1.);rng=np.random.default_rng(3);x=x+rng.normal(0,.04,len(x));_,e=decode(x);s=estimate_snr(x,e);self.assertAlmostEqual(s,20,delta=2)
if __name__=='__main__':unittest.main()
