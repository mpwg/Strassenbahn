# SPDX-License-Identifier: AGPL-3.0-or-later
# /// script
# requires-python = ">=3.13"
# dependencies = ["numpy==2.5.5", "onnxruntime==1.32.0", "scipy==1.18.1"]
# ///
"""Erzeugt die Mono-PCM-Dateien für den Bim-Mixer. Aufruf siehe assets/ton/README.md."""

import argparse
import json
import subprocess
from pathlib import Path

import numpy as np
import onnxruntime as ort
from scipy import signal

HZ = 24_000
OUT = Path(__file__).resolve().parents[1] / "assets" / "ton"

# Lautschrift mit Haupt- und Nebenakzenten. Namen unabhängig von einem Wörterbuch
# betonen und den Bindestrich im Doppelnamen als kurze Wortgrenze behandeln.
NEXT = "n ˈɛ ç s t ə <sp> ʃ t a ts i ˈoː n , "
STOPS = [
    "ˈoː p ə ɾ , k ˈɑː ɾ l s p l ˌa ts",                      # Oper, Karlsplatz
    "b ˈʊ ɾ k ɾ ˌɪ ŋ",                                     # Burgring
    "p a ɾ l a m ˈɛ n t , f ˈɔ l k s t eː ˌɑː t ɐ",        # Parlament, Volkstheater
    "ɾ ˈɑː t h aʊ s p l ˌa ts , b ˈʊ ɾ k t eː ˌɑː t ɐ",   # Rathausplatz, Burgtheater
    "ʃ ˈɔ t ə n t ˌoː ɐ",                                  # Schottentor
    "b ˈœ ɾ s ə",                                           # Börse
    "ʃ ˈɔ t ə n ɾ ˌɪ ŋ",                                   # Schottenring
    "s ˈa l ts t oː ɐ b ɾ ˌy k ə",                          # Salztorbrücke
    "ʃ v ˈeː d ə n p l ˌa ts",                             # Schwedenplatz
    "j ˈuː l i ʊ s <sp> ɾ ˈɑː p <sp> p l ˌa ts",            # Julius-Raab-Platz
]


def write(name, samples):
    if not np.all(np.isfinite(samples)) or np.max(np.abs(samples)) > 1:
        raise ValueError(f"Übersteuerung in {name}")
    (OUT / f"{name}.pcm").write_bytes(np.rint(samples * 32767).astype("<i2").tobytes())
    print(f"{name:16s} {len(samples) / HZ:5.2f} s, {20 * np.log10(rms(samples)):5.1f} dBFS RMS")


def rms(samples):
    return np.sqrt(np.mean(samples**2))


def band(samples, low, high):
    sos = signal.butter(2, [low, high], btype="bandpass", fs=HZ, output="sos")
    return signal.sosfilt(sos, samples)


class Voices:
    def __init__(self, source):
        ort.set_seed(42)
        options = ort.SessionOptions()
        options.intra_op_num_threads = 3
        model = source / "apptor-tiny-tts-at.onnx"
        self.symbols = json.loads(model.with_suffix(".json").read_text())["symbols"]
        self.tts = ort.InferenceSession(str(model), options, providers=["CPUExecutionProvider"])
        self.vocos = ort.InferenceSession(
            str(source / "apptor-vocos-de.int8.onnx"), options, providers=["CPUExecutionProvider"]
        )
        # Vocos erwartet die Analyse- und Synthesematrizen einer reellen 1024-Punkt-STFT.
        basis = np.fft.rfft(np.eye(1024)).T * signal.windows.hann(1024, sym=False)
        synthesis = basis.copy() / 512
        synthesis[[0, -1]] /= 2
        self.kernels = {
            "a_real": basis.real[:, None, :].astype(np.float32),
            "a_imag": basis.imag[:, None, :].astype(np.float32),
            "synth": np.vstack((synthesis.real, synthesis.imag))[:, None, :].astype(np.float32),
        }

    def speak(self, ipa, voice=0, speed=0.93, accent=1.0, pitch=0.0):
        phones = f"<bos> {ipa} . <eos>".split()
        tokens = [self.symbols.index(p.lstrip("ˈˌ")) for p in phones]
        stress = [{"ˈ": 1, "ˌ": 2}.get(p[0], 0) for p in phones]
        args = {
            "tokens": np.array([tokens], np.int64),
            "stress": np.array([stress], np.int64),
            "voice": np.array([voice], np.int64),
            "speed": np.array([speed], np.float32),
            "pitch_shift": np.array([pitch], np.float32),
            "pitch_range": np.array([1.0], np.float32),
            "accent": np.array([accent], np.float32),
        }
        raw, = self.tts.run(["audio"], args)
        clean = self.vocos.run(None, {"audio": raw, **self.kernels})[0][0][:raw.shape[1]]
        # Leise Atmung am Ende kürzen, Zischlaute bewahren.
        active = np.flatnonzero(np.abs(clean) > 0.008 * np.abs(clean).max())
        trimmed = clean[max(0, active[0] - 720):active[-1] + 1680].copy()
        trimmed[:240] *= np.linspace(0, 1, 240)
        trimmed[-720:] *= np.linspace(1, 0, 720)
        return trimmed / rms(trimmed)


def announcements(speaker):
    # Kurzer eigener Hinweisakkord. Die Sprache beginnt im Ausklang.
    t = np.arange(round(0.73 * HZ)) / HZ
    chime = sum(level * np.sin(2 * np.pi * freq * t) for freq, level in
                [(392, 0.22), (494, 0.15), (784, 0.041), (1477, 0.028)])
    chime *= (1 - np.exp(-t / 0.007)) * np.exp(-t / 0.24) * np.clip((t[-1] - t) * 8, 0, 1)
    for i, stop in enumerate(STOPS):
        # Kräftige Mitten und kurze frühe Reflexionen des Lautsprechers im Wagen.
        speech = speaker.speak(stop, speed=0.90) if i == 0 else speaker.speak(NEXT + stop)
        speech = band(speech, 135, 8700)
        speech = np.tanh(0.33 * speech / rms(speech))
        result = np.zeros(len(speech) + 1200)
        for offset, level in [(0, 1.0), (315, 0.12), (560, -0.07), (924, 0.06)]:
            result[offset:offset + len(speech)] += level * speech
        result *= min(0.23 / rms(result), 0.94 / np.abs(result).max())
        result = np.pad(result, (round(0.55 * HZ), 0))
        result[:len(t)] += chime
        if i == 0:
            # Erst entriegeln die Türen, dann folgt der Name der Startstation.
            result = np.pad(result, (round(0.45 * HZ), 0))
        write(f"{i:02}", result)


def blend(first, second):
    """Überblendet die beiden Ausschnitte mit annähernd konstanter Leistung."""
    phase = np.linspace(0, np.pi / 2, len(first))
    return first * np.cos(phase) + second * np.sin(phase)


def loop(samples, duration):
    n = round(duration * HZ)
    return np.concatenate([blend(samples[-n:], samples[:n]), samples[n:-n]])


def normalize(samples):
    return np.tanh(0.20 * samples / rms(samples))


def passengers(speaker):
    # Verschiedene Tonlagen und Gesprächspausen im Fahrgastraum. Für das
    # Stimmengewirr werden keine Privatgespräche aus Aufnahmen übernommen.
    phrases = [
        "j ɑː , d a s <sp> p ˈa s t",
        "v iː <sp> ʃ p ˈɛː t <sp> ɪ s t s",
        "h ˈɛ ɾ l ɪ ç",
        "m ˈɔ ɾ ɡ ə n <sp> n ɑː x m ɪ t ɑː k",
        "ɡ ə n ˈaʊ , d a n <sp> d ˈɔ ɾ t",
        "a x <sp> s ˈoː",
        "z ˈɛ ɐ <sp> ɡ uː t",
        "d ˈa ŋ k ə <sp> d iː ɐ",
        "n ˈaɪ n , n ɔ x <sp> n ɪ ç t",
    ]
    rng = np.random.default_rng(42)
    voices = np.zeros(26 * HZ)
    for words in phrases:
        for sex in [0, 1]:
            phrase = speaker.speak(words, sex, speed=rng.uniform(1, 1.18), pitch=rng.uniform(-1.5, 1.5))
            for _ in range(6):
                start = rng.integers(len(voices) - len(phrase))
                voices[start:start + len(phrase)] += phrase * rng.uniform(0.12, 0.6)
    reflection = rng.normal(size=round(0.43 * HZ))
    reflection *= np.exp(-np.arange(len(reflection)) / (0.067 * HZ))
    voices += signal.fftconvolve(voices, reflection * 0.06)[:len(voices)]
    write("fahrgaeste", normalize(loop(band(voices, 165, 1650), 2)))


def recording(file, length):
    pcm = subprocess.check_output([
        "ffmpeg", "-v", "error", "-i", str(file), "-t", str(length),
        "-f", "s16le", "-ac", "1", "-ar", str(HZ), "pipe:1",
    ])
    samples = np.frombuffer(pcm, "<i2").astype(float) / 32768
    if len(samples) < HZ * length:
        raise ValueError(f"{file} ist zu kurz")
    return samples


def clip(samples, start, end, low, high, attack=0.01, release=0.08):
    result = band(samples[round(start * HZ):round(end * HZ)], low, high)
    a, r = round(HZ * attack), round(HZ * release)
    result[:a] *= np.linspace(0, 1, a)
    result[-r:] *= np.linspace(1, 0, r)
    return result


def field_recordings(source):
    city = recording(source / "stadt.mp3", 78)
    write("stadt", normalize(loop(band(city[34 * HZ:], 56, 7250), 4)))
    tram = recording(source / "bim.mp3", 189)
    write("lueftung", normalize(loop(band(tram[66 * HZ:70 * HZ], 46, 5000), 0.53)))
    rail = normalize(band(tram[24 * HZ:30 * HZ], 40, 4400))
    fast = normalize(band(tram[round(182.4 * HZ):188 * HZ], 40, 4400))
    n = round(0.85 * HZ)
    both = np.concatenate([rail[:-n], blend(rail[-n:], fast[:n]), fast[n:]])
    write("rollen", loop(both, 0.9))
    write("kurve", normalize(loop(band(tram[round(121.65 * HZ):126 * HZ], 1250, 6400), 0.48)))
    write("weiche", normalize(clip(tram, 113.94, 114.31, 83, 5700, 0.008, 0.21)))
    write("auf", normalize(clip(tram, 62.575, 63.53, 65, 7000)))
    close = normalize(clip(tram, 92.74, 93.75, 120, 7200, 0.14))
    # Kurze Warnimpulse knapp vor dem Geräusch der einrastenden Tür.
    t = np.arange(round(0.127 * HZ)) / HZ
    beep = 0.20 * np.sin(2 * np.pi * 918 * t) * signal.windows.tukey(len(t), 0.20)
    for offset in [0, round(0.248 * HZ)]:
        close[offset:offset + len(beep)] += beep
    write("zu", close)


def bell():
    # Anschlagwerk und leicht gegeneinander verstimmte Schwingungsmoden
    # einer Metallglocke mit kürzerer Abklingzeit in den höheren Registern.
    t = np.arange(round(1.15 * HZ)) / HZ
    modes = [
        (587, 0.44, 0.20), (594, 0.19, 0.27),
        (1056, 0.83, 0.21), (1067, 0.38, 0.23),
        (1711, 0.69, 0.20), (2429, 0.58, 0.16),
        (3217, 0.50, 0.16), (4290, 0.31, 0.07), (5945, 0.13, 0.05),
    ]
    metal = sum(amp * np.sin(2 * np.pi * freq * t) * np.exp(-t / decay)
                for freq, amp, decay in modes)
    hammer = band(np.random.default_rng(9).normal(size=len(t)), 150, 6100)
    metal += (1.1 * hammer + np.sin(2 * np.pi * 205 * t)) * np.exp(-t / 0.009)
    metal *= (1 - np.exp(-t / 0.001)) * np.clip((t[-1] - t) * 8, 0, 1)
    write("glocke", metal / np.max(np.abs(metal)) * 0.97)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True, parents=True)
    speaker = Voices(args.source)
    announcements(speaker)
    passengers(speaker)
    field_recordings(args.source)
    bell()
