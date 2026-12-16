"""Chooses one take per synthetic line (tools/tts_it.py) with faster-whisper large-v3. Score of a take: how close
the transcript is to the Italian text (main term), how sure the model is that the language is Italian (a proxy
for accent), how confident the transcript is, and a penalty when the speaking rate is implausible (rushed,
dragged or with long pauses). Ties: the lowest seed. Copies it to voices_tts/it/<archive path> and
writes scratch/tts/picks.tsv (target, take, score, what was heard). A line listed in lang/tts_picks_it.tsv
(target <TAB> take number) uses that take instead: for choices made by ear.

Needs faster-whisper (the speech-recognition environment, see NOTES.md).
"""
import difflib
import math
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import tts_it   # noqa: E402

OUT = ROOT / "voices_tts" / "it"
MANUAL = ROOT / "lang" / "tts_picks_it.tsv"


def words(s):
    s = unicodedata.normalize("NFKD", s.lower()).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z ]", " ", s).split()


def main():
    import soundfile as sf
    from scipy.signal import resample_poly
    from faster_whisper import WhisperModel
    model = WhisperModel("large-v3", device="cuda", compute_type="float16")
    manual = {tts_it.SOUNDS + t: int(n) for t, n in tts_it.table(MANUAL, 2)} if MANUAL.exists() else {}
    rows, weak = [], 0
    for target, voice, text, _ in tts_it.lines():
        takes = sorted((tts_it.TAKES / voice).glob(f"{Path(target).stem}_*.wav"),
                       key=lambda p: int(p.stem.rsplit("_", 1)[1]))
        if not takes:
            print("no takes:", target)
            continue
        scored = []
        for p in takes:
            a, sr = sf.read(p, dtype="float32", always_2d=True)
            a = resample_poly(a.mean(axis=1), 16000, sr).astype("float32")
            seg, _ = model.transcribe(a, language="it", beam_size=5, word_timestamps=True)
            seg = list(seg)
            ws = [w for s in seg for w in (s.words or [])]
            span = (ws[0].start, ws[-1].end) if ws else None
            heard = "".join(s.text for s in seg).strip()
            match = difflib.SequenceMatcher(None, words(text), words(heard)).ratio()
            _, info = model.transcribe(a, beam_size=1, without_timestamps=True)
            p_it = dict(info.all_language_probs or []).get("it", 0.0)
            conf = math.exp(sum(s.avg_logprob for s in seg) / len(seg)) if seg else 0.0
            rate = len("".join(words(text))) / max(0.1, len(a) / 16000)      # letters per second
            slow = max(0.0, 5.0 - rate) / 5.0 + max(0.0, rate - 18.0) / 18.0
            score = match + 0.3 * p_it + 0.1 * conf - 0.3 * slow
            scored.append((score, p, f"{heard} [testo {match:.2f}, it {p_it:.2f}, chiaro {conf:.2f}, {rate:.0f} l/s]", match, span))
        best = max(scored, key=lambda x: x[0])          # max keeps the first (lowest seed) on ties
        if target in manual:
            best = next(x for x in scored if x[1].stem.endswith(f"_{manual[target]}"))
        dst = OUT / target
        dst.parent.mkdir(parents=True, exist_ok=True)
        a, sr = sf.read(best[1], dtype="int16")
        if best[4]:     # Chatterbox sometimes babbles after short lines: cut after the last word heard
            start = max(0, int((best[4][0] - 0.1) * sr))
            end = min(len(a), int((best[4][1] + 0.3) * sr))
            a = a[start:end] if end - start > 0.25 * sr else a
        sf.write(dst, a, sr, subtype="PCM_16")
        weak += best[3] < 0.8
        rows.append("\t".join([target[len(tts_it.SOUNDS):], best[1].name, f"{best[0]:.2f}", best[2]]
                              + [f"{s:.2f}|{h}" for s, _, h, _, _ in scored]))
    (ROOT / "scratch" / "tts" / "picks.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    print(f"{len(rows)} lines in {OUT.relative_to(ROOT)}; {weak} with a weak transcript (scratch/tts/picks.tsv)")


if __name__ == "__main__":
    main()
