"""Synthetic Italian voice lines (Chatterbox Multilingual) for speech slots with no Italian recording of the same
meaning: lang/voices_tts_it.tsv (lines) and lang/tts_voices_it.tsv (reference clips per voice).

Needs the Chatterbox environment (see NOTES.md); run it after tools/build.py, which provides game/data.bcp and the
mod archives the reference clips come from. Writes every take to scratch/tts/takes/<voice>/, and the reference of
each voice to scratch/tts/takes/_ref/. tools/tts_pick.py then chooses the takes that go into voices_tts/it/.

    python tools/tts_it.py [--takes 4] [--first 1] [--force] [--only <voice or target substring>...]

Exit code 3: a take failed and was marked (<take>.failed); run again to go on with the rest.
"""
import argparse
import glob
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import bcp      # noqa: E402
import build    # noqa: E402
import voices   # noqa: E402

SOUNDS = "warrior kings game set/sounds/"
LINES = ROOT / "lang" / "voices_tts_it.tsv"
NARRATION = ROOT / "lang" / "narration_it.tsv"
VOICES = ROOT / "lang" / "tts_voices_it.tsv"
TAKES = ROOT / "scratch" / "tts" / "takes"
SR_OUT = 22050          # like the game's own files: mono, 16-bit


def table(path, cols):
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            rows.append((line.split("\t") + [""] * cols)[:cols])
    return rows


def lines():
    return [(SOUNDS + t, v, text, orig) for t, v, text, orig in table(LINES, 4)]


def narration():
    """Campaign briefings and Arch Druid lines never recorded in Italian: [(path, text)]."""
    return [(SOUNDS + t, text) for t, text in table(NARRATION, 2)]


def voice_refs():
    return {v: [s.strip() for s in specs.split(",")] for v, specs in table(VOICES, 2)}


class Sources:
    """Reads kind:path clips: ita / wk1 / wip as voices.Voices, eng from data.bcp or a mod archive."""
    def __init__(self, game=ROOT / "game", src=ROOT / "Warrior Kings Battles 2026"):
        self.v = voices.Voices(game / "data.bcp", src / build.ITA_RETAIL, src / build.WK1_ITA, src / build.WIP_DIR,
                               build.VOICE_CHOICES)
        self.mod = {}
        for a in sorted(glob.glob(str(game / "Mods" / "*" / "*.bcp"))):
            for e in bcp.read_index(Path(a)):
                self.mod.setdefault(e.path.lower(), (Path(a), e))

    def read(self, spec):
        kind, path = spec.split(":", 1)
        key = (SOUNDS + path).lower()
        if kind != "eng":
            return self.v._source(f"{kind}:{SOUNDS}{path}")
        if key in self.v.eng.wavs:
            return self.v.eng.read(key)
        a, e = self.mod[key]
        return bcp.read_file(a, e)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--takes", type=int, default=4, help="takes per line")
    ap.add_argument("--first", type=int, default=1, help="first seed (more takes for a line: --first 5 --only ...)")
    ap.add_argument("--force", action="store_true", help="redo takes that exist")
    ap.add_argument("--only", nargs="*", default=[])
    args = ap.parse_args()

    import io
    import numpy as np
    import soundfile as sf
    import torch
    from scipy.signal import resample_poly
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS

    todo = [x for x in lines() if not args.only or any(o in x[0] or o == x[1] for o in args.only)]
    refs, src = voice_refs(), Sources()
    model = ChatterboxMultilingualTTS.from_pretrained(device="cuda")
    sr = model.sr
    (TAKES / "_ref").mkdir(parents=True, exist_ok=True)

    def mono(data):
        a, r = sf.read(io.BytesIO(data), dtype="float32", always_2d=True)
        a = a.mean(axis=1)
        return resample_poly(a, sr, r).astype("float32") if r != sr else a

    ref_files, ref_rms = {}, {}
    for voice in sorted({v for _, v, _, _ in todo}):
        gap = np.zeros(int(0.15 * sr), "float32")
        clips = [mono(src.read(s)) for s in refs[voice]]
        ref = np.concatenate([x for c in clips for x in (c, gap)])[: int(10 * sr)]
        ref_files[voice] = TAKES / "_ref" / f"{voice}.wav"
        sf.write(ref_files[voice], ref, sr)
        ref_rms[voice] = float(np.mean([np.sqrt(np.mean(c[np.abs(c) > 0.02] ** 2)) for c in clips]))

    for target, voice, text, _ in todo:
        out = TAKES / voice
        out.mkdir(parents=True, exist_ok=True)
        model.prepare_conditionals(str(ref_files[voice]), exaggeration=0.6)
        for seed in range(args.first, args.first + args.takes):
            dst = out / f"{Path(target).stem}_{seed}.wav"
            failed = dst.with_suffix(".failed")
            if (dst.exists() or failed.exists()) and not args.force:    # resume an interrupted run
                continue
            torch.manual_seed(seed)
            try:
                wav = model.generate(text, language_id="it", exaggeration=0.6, cfg_weight=0.5)
            except Exception as e:  # now and then a take fails (alignment check, empty output); a CUDA error
                failed.write_text(repr(e), encoding="utf-8")    # leaves the device unusable: skip the take,
                print(f"  {target[len(SOUNDS):]} take {seed} failed: {type(e).__name__}", flush=True)
                sys.exit(3)                                     # exit 3 = run again to go on
            a = wav.squeeze(0).cpu().numpy().astype("float32")
            loud = np.nonzero(np.abs(a) > 0.02 * np.abs(a).max())[0]       # trim silence, keep 40 ms margins
            if len(loud):
                a = a[max(0, loud[0] - int(0.04 * sr)): loud[-1] + int(0.04 * sr)]
            voiced = a[np.abs(a) > 0.02]
            a = a * (ref_rms[voice] / max(1e-6, float(np.sqrt(np.mean(voiced ** 2)))))   # loudness of the voice
            a = a * min(1.0, 0.95 / max(1e-6, float(np.abs(a).max())))     # lower the peaks, never clip
            sf.write(dst, resample_poly(a, SR_OUT, sr).astype("float32"),
                     SR_OUT, subtype="PCM_16")
        print(f"{target[len(SOUNDS):]}: {args.takes} takes", flush=True)


if __name__ == "__main__":
    main()
