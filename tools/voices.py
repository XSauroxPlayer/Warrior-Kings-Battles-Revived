"""Italian voices: Revived\\Voices_it.bcp and the list of voice slots still in English.

Rule (user, 2026-12-15): in Italian no unit may speak English and none may stay silent.

Sources, first match wins for each sound file the game uses:
  1. the official Italian data (data_ita_originale.bcp): every .wav that differs from the English one;
  2. the user's work in progress (BCP Packer\\input\\...\\Sounds), when the file is Italian (official
     Italian, Warrior Kings 1 Italian, or not found in the English data);
  3. Warrior Kings 1 Italian (WKdata.bcp), same file name, when it differs from the English file;
  4. lang/voices_it.tsv: our choices for the remaining slots (`target<TAB>source`, source = a path in one
     of the archives above, prefixed ita:, wk1: or wip:).
Slots used by a speech event (Selected, Issue..., On_Idle, Death of speaking units...) that are still
English after this are reported.
"""
import hashlib
import re
from pathlib import Path

import bcp

SND = "warrior kings game set/sounds/"
SPEECH_TAGS = {"selected", "on_idle", "affirm special", "awaken me", "attack notification", "cheering"}


def is_speech_tag(tag):
    t = tag.lower()
    return t in SPEECH_TAGS or t.startswith("issue")


def _md5(b):
    return hashlib.md5(b).hexdigest()


class Archive:
    """Lower-case path -> entry for .wav files of one BCP."""

    def __init__(self, path):
        self.path = Path(path)
        self.wavs = {e.path.lower(): e for e in bcp.read_index(path) if e.path.lower().endswith(".wav")}
        self._hash = {}

    def read(self, key):
        return bcp.read_file(self.path, self.wavs[key])

    def md5(self, key):
        if key not in self._hash:
            self._hash[key] = _md5(self.read(key))
        return self._hash[key]


def sound_refs(script_texts):
    """{sound path (lower, archive form): set of tags} from game set scripts."""
    refs = {}
    rx = re.compile(r'\w*SOUND\w*\s+"([^"]+)"[^"\n]*"([^"]+\.wav)"', re.I)
    for text in script_texts:
        for m in rx.finditer(text):
            f = m.group(2).replace("\\", "/").lower()
            if not f.startswith("warrior kings game set/"):
                f = SND + f
            refs.setdefault(f, set()).add(m.group(1))
    return refs


class Voices:
    def __init__(self, eng, ita, wk1, wip_dir, choices_tsv):
        self.eng, self.ita, self.wk1 = Archive(eng), Archive(ita), Archive(wk1)
        self.wip = {}
        root = Path(wip_dir)
        for p in (root / "Warrior Kings Game Set" / "Sounds").rglob("*.wav"):
            self.wip[p.relative_to(root).as_posix().lower()] = p
        self.choices = {}
        if Path(choices_tsv).exists():
            for line in Path(choices_tsv).read_text(encoding="utf-8").splitlines():
                if line and not line.startswith("#"):
                    target, source = line.split("\t")[:2]
                    self.choices[target.lower()] = source
        self.files = {}     # archive path -> bytes (Italian)
        self.origin = {}    # archive path -> where it came from
        self._eng_md5 = None

    def _english_hashes(self):
        if self._eng_md5 is None:
            self._eng_md5 = {self.eng.md5(k) for k in self.eng.wavs}
        return self._eng_md5

    def _source(self, spec):
        kind, path = spec.split(":", 1)
        key = path.lower()
        if kind == "ita":
            return self.ita.read(key)
        if kind == "wk1":
            return self.wk1.read(key)
        if kind == "wip":
            return self.wip[key].read_bytes()
        raise ValueError(spec)

    def build(self, speech):
        """speech: lower paths used by a speech event in the base game or any mod."""
        eng = self.eng
        for k in self.ita.wavs:                                         # 1
            if k in eng.wavs and self.ita.md5(k) != eng.md5(k):
                self.files[k], self.origin[k] = self.ita.read(k), "ita"
        english = self._english_hashes()
        for k, p in self.wip.items():                                   # 2
            if k in self.files:
                continue
            b = p.read_bytes()
            if _md5(b) not in english:
                self.files[k], self.origin[k] = b, "wip"
        for k in self.wk1.wavs:                                         # 3 (voices only: WK1 effects differ too)
            if k in speech and k not in self.files and self.wk1.md5(k) not in english:
                self.files[k], self.origin[k] = self.wk1.read(k), "wk1"
        for target, spec in self.choices.items():                       # 4
            self.files[target], self.origin[target] = self._source(spec), "choice:" + spec

    def english_slots(self, refs, mod_wavs=()):
        """Speech slots of `refs` still English (or missing) after build(). mod_wavs: lower paths the
        mod's own archives provide (their voices are English unless we replace them)."""
        out = []
        for f, tags in sorted(refs.items()):
            if not any(is_speech_tag(t) for t in tags) or f in self.files:
                continue
            if f in self.eng.wavs or f in mod_wavs:
                out.append((f, sorted(tags)))
        return out
