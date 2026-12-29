"""Build the playable game folder game/ from the Steam install and the original mod/map archives.

Usage: python tools/build.py [--steam DIR] [--src DIR] [--out DIR]

  --steam  Steam's Warrior Kings Battles folder (read only; default D:\\SteamLibrary\\...)
  --src    folder with the extra material (default: "Warrior Kings Battles 2026" in the project)
  --out    output folder (default: game)

game/ gets: the official 1.23 exe with the Large Address Aware flag, Steam's English data.bcp, our
d3d8.dll (UUP + Revived, build it first with wrapper\\build_uup.bat), WKB Revived.exe (launcher\\build.bat), Maps\\ (map packs, always on),
Mods\\<name>\\ (one folder per mod), Revived\\<mod>_<lang>.bcp (our fixes and texts per mod and
language), Revived\\<mod>_generals.txt (generals the DLL unlocks) and WKBRevived.ini. Saved games and settings already in game/ are kept.
"""
import argparse
import hashlib
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import bcp  # noqa: E402
import gsfix  # noqa: E402
import lang  # noqa: E402
import voices  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SEVENZIP = Path(r"C:\Program Files\7-Zip\7z.exe")

EXE_123 = "54cc6bb07db5b40124221eb9f45c8675"       # Warrior_Kings_Battles_123.exe (build 152)
EXE_123_LAA = "a0e0506b"                            # prefix: the same with the LAA flag (Steam copy)
DATA_ENG = "6cb60769"                               # prefix: Steam English data.bcp

# Files copied from the Steam folder as they are.
STEAM_FILES = ["data.bcp", "Warrior Kings Battles FMV.wmv", "WKB Online Manual.pdf", "ReadMe.htm",
               "Black_Cactus.ico"]
MAPS = ["map pack/Add92MapPackV0.17.bcp", "map pack/MapPack.bcp", "map pack/Indonisgard(6).bcp"]
# Mod folder name (also the ini value Mod=) -> archives: a .bcp, or a .rar and the .bcp inside it.
MODS = {
    "WKB Plus": [("mod/plus/WKB_Plus_v9.5.rar", "WKB_Plus.bcp")],
    "WKB Plus Addon": [("mod/plus/WKB_Plus_Addon_Pack_v3.3.rar", "WKB_Plus_Addon_Pack.bcp")],
    "Grand Saljukis": [("mod/grand/GS_3.1.bcp", None)],
    "B-MOD": [("mod/2 boh/WarriorKingsBattles2.bcp", None)],
}
LANGS = ["en", "it"]
TM_IT = ROOT / "lang" / "it.tsv"
# Italian sources inside --src
ITA_RETAIL = "modding fatto da me/data italiano originale/data_ita_originale.bcp"
ITA_ARTHOS = "modding fatto da me/data italiano per wkb plus con addon da discord/WKB_Plus_Ita.bcp"
ITA_WIP = "modding fatto da me/BCP Packer/input/Languages/Language.txt"
WIP_DIR = "modding fatto da me/BCP Packer/input"
WK1_ITA = "warrior kings (il primo) traduzione ita/WKdata.bcp"
VOICE_CHOICES = ROOT / "lang" / "voices_it.tsv"
VOICES_TTS = ROOT / "voices_tts" / "it"     # synthetic lines picked by tools/tts_pick.py
# Legal screen shown at start: the Italian retail one, unless the mod brings its own picture (B-MOD).
DISCLAIMER = "Interface/FrontEnd/Disclaimer.tga"


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fail(msg):
    sys.exit(f"build: {msg}")


def copy(src, dst):
    if dst.exists() and dst.stat().st_size == src.stat().st_size and dst.stat().st_mtime >= src.stat().st_mtime:
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    print(f"  {dst.relative_to(ROOT) if dst.is_relative_to(ROOT) else dst}")
    shutil.copy2(src, dst)


def build_exe(src, out):
    exe = src / "necessari" / "Warrior_Kings_Battles_123.exe"
    if not exe.exists() or md5(exe) != EXE_123:
        fail(f"{exe} missing or not the official 1.23 exe")
    data = bytearray(exe.read_bytes())
    pe = int.from_bytes(data[0x3C:0x40], "little")
    data[pe + 0x16] |= 0x20  # IMAGE_FILE_LARGE_ADDRESS_AWARE
    if not hashlib.md5(data).hexdigest().startswith(EXE_123_LAA):
        fail("1.23 exe with LAA does not match the Steam copy")
    dst = out / "Warrior Kings - Battles.exe"
    if not dst.exists() or dst.read_bytes() != data:
        dst.write_bytes(data)
        print("  Warrior Kings - Battles.exe (1.23, large address aware)")


def mod_archives(src, tmp):
    """{mod name: [bcp paths]}, extracting rars into tmp."""
    out = {}
    for mod, items in MODS.items():
        paths = []
        for archive, inner in items:
            a = src / archive
            if not a.exists():
                fail(f"missing {a}")
            if inner is None:
                paths.append(a)
                continue
            d = Path(tmp) / mod
            subprocess.run([str(SEVENZIP), "e", "-y", f"-o{d}", str(a), inner, "-r"], check=True,
                           stdout=subprocess.DEVNULL)
            if not (d / inner).exists():
                fail(f"{inner} not found in {a}")
            paths.append(d / inner)
        out[mod] = paths
    return out


def game_set_files(archives, wanted):
    """Latest version of each wanted file across archives (newest FILETIME wins, like the game)."""
    best = {}
    for a in archives:
        for e in bcp.read_index(a):
            k = e.path.lower()
            if k in wanted and e.form != 2 and (k not in best or e.filetime >= best[k][1].filetime):
                best[k] = (a, e)
    return {e.path: bcp.read_file(a, e) for a, e in best.values()}


def italian_texts(src, data_bcp, mods):
    def lang_of(archives):
        return lang.parse(lang.decode(game_set_files(archives, {lang.LANGUAGE_FILE.lower()}).popitem()[1]))
    for f in (ITA_RETAIL, ITA_ARTHOS, ITA_WIP):
        if not (src / f).exists():
            fail(f"missing {src / f}")
    base_it = lang.parse(lang.decode(bcp.read_by_name(src / ITA_RETAIL, lang.LANGUAGE_FILE)))
    fan = [lang.parse(lang.decode((src / ITA_WIP).read_bytes())),
           lang.parse(lang.decode(bcp.read_by_name(src / ITA_ARTHOS, lang.LANGUAGE_FILE)))]
    plus_en = [lang_of([data_bcp] + mods[m]) for m in ("WKB Plus", "WKB Plus Addon")]
    return lang.Italian(lang_of([data_bcp]), base_it, fan, plus_en, lang.load_tm(TM_IT))


def build_revived(src, data_bcp, mods, out):
    """Revived\\<mod>_<lang>.bcp: game set fixes + language file for each mod and language."""
    italian = italian_texts(src, data_bcp, mods)
    disclaimer_it = bcp.read_by_name(src / ITA_RETAIL, DISCLAIMER) or fail(f"{DISCLAIMER} missing in {ITA_RETAIL}")
    wanted = {p.lower() for p in gsfix.FILES} | {lang.LANGUAGE_FILE.lower()}
    for mod, archives in [("Base", [])] + list(mods.items()):
        files = game_set_files([data_bcp] + archives, wanted)
        texts = {p: b.decode("latin-1") for p, b in files.items() if p.lower() != lang.LANGUAGE_FILE.lower()}
        fixed = gsfix.apply_all(texts)
        language = next(b for p, b in files.items() if p.lower() == lang.LANGUAGE_FILE.lower())
        for code in LANGS:
            pack = {p: t.encode("latin-1") for p, t in fixed.items()}
            pack[lang.LANGUAGE_FILE], untranslated = lang.build(language, code, mod, italian)
            if code == "it" and not any(e.path.lower() == DISCLAIMER.lower() for a in archives
                                        for e in bcp.read_index(a)):
                pack[DISCLAIMER] = disclaimer_it
            dst = out / "Revived" / f"{mod}_{code}.bcp"
            dst.parent.mkdir(parents=True, exist_ok=True)
            bcp.pack(pack, dst)
            note = f", {untranslated} texts still in English" if untranslated else ""
            print(f"  Revived/{dst.name}: {len(pack)} files{note}")
            if code == "it":
                todo = ROOT / "scratch" / f"it_todo_{mod}.tsv"
                miss = italian.missing(language, mod in lang.TRANSLATED_MODS)
                if miss:
                    todo.write_text("".join(f"{k}\t{v}\n" for k, v in miss.items()), encoding="utf-8")
                elif todo.exists():
                    todo.unlink()


def kingmaker_generals(archives):
    """Names of the Kingmaker generals a profile can unlock: the PLAYER blocks of the game set's .gsf files
    that inherit from "Kingmaker Player" and have a GENERAL_CATEGORY (the templates have none)."""
    best = {}
    for a in archives:
        for e in bcp.read_index(a):
            k = e.path.lower()
            if k.startswith("warrior kings game set/") and k.endswith(".gsf") and e.form != 2 \
                    and (k not in best or e.filetime >= best[k][1].filetime):
                best[k] = (a, e)
    names = set()
    for a, e in best.values():
        text = bcp.read_file(a, e).decode("latin-1")
        for m in re.finditer(r'^\s*PLAYER "([^"]+)"(.*?)(?=^\s*PLAYER "|\Z)', text, re.S | re.M):
            body = m.group(2)
            if re.search(r'^\s*INHERITS_FROM "Kingmaker Player"', body, re.M) and \
                    re.search(r"^\s*GENERAL_CATEGORY\s", body, re.M):
                names.add(m.group(1))
    return sorted(names)


def build_generals(data_bcp, mods, out):
    """Revived\\<mod>_generals.txt: every unlockable general; the DLL adds them to the player's Global.usr."""
    for mod, archives in [("Base", [])] + list(mods.items()):
        names = kingmaker_generals([data_bcp] + archives)
        if not names:
            fail(f"no Kingmaker generals found for {mod}")
        (out / "Revived" / f"{mod}_generals.txt").write_text("".join(n + "\n" for n in names), encoding="utf-8")
        print(f"  Revived/{mod}_generals.txt: {len(names)} generals")


def scripts_of(archives):
    """Game set scripts as the game sees them (newest FILETIME wins): {lower path: text}."""
    best = {}
    for a in archives:
        for e in bcp.read_index(a):
            k = e.path.lower()
            if k.startswith("warrior kings game set/") and k.endswith(".cpp") and e.form != 2 \
                    and (k not in best or e.filetime >= best[k][1].filetime):
                best[k] = (a, e)
    return {k: bcp.read_file(a, e).decode("latin-1") for k, (a, e) in best.items()}


def build_voices(src, data_bcp, mods, out):
    """Revived\\Voices_it.bcp and scratch\\voices_todo.tsv (speech slots still English, per mod)."""
    refs = {"Base": voices.sound_refs(scripts_of([data_bcp]).values())}
    mod_wavs = {"Base": set()}
    for m, archives in mods.items():
        refs[m] = voices.sound_refs(scripts_of([data_bcp] + archives).values())
        mod_wavs[m] = {e.path.lower() for a in archives for e in bcp.read_index(a) if e.path.lower().endswith(".wav")}
    speech = {f for r in refs.values() for f, tags in r.items() if any(voices.is_speech_tag(t) for t in tags)}
    v = voices.Voices(data_bcp, src / ITA_RETAIL, src / WK1_ITA, src / WIP_DIR, VOICE_CHOICES)
    v.build(speech)
    bcp.pack({k: b for k, b in v.files.items()}, out / "Revived" / "Voices_it.bcp")
    todo = {}
    for m in refs:
        for f, tags in v.english_slots(refs[m], mod_wavs[m]):
            todo.setdefault(f, [tags, []])[1].append(m)
    (ROOT / "scratch" / "voices_todo.tsv").write_text(
        "".join(f"{f}\t{','.join(t)}\t{','.join(ms)}\n" for f, (t, ms) in sorted(todo.items())), encoding="utf-8")
    from collections import Counter
    print(f"  Revived/Voices_it.bcp: {len(v.files)} files ({dict(Counter(o.split(':')[0] for o in v.origin.values()))}); "
          f"{len(todo)} speech-tagged slots keep the English file (scratch/voices_todo.tsv; NOTES: all non-verbal, "
          "invented language or covered by VoicesTTS_it)")
    build_voices_tts(out)


def build_voices_tts(out):
    """Revived\\VoicesTTS_it.bcp: the synthetic lines of lang/voices_tts_it.tsv and narration_it.tsv, packed after Voices_it.bcp so
    they win (newer time stamp, mounted later). Every listed line must have its wav in voices_tts/it."""
    import tts_it
    targets = [t for t, *_ in tts_it.lines() + tts_it.narration()]
    missing = [t for t in targets if not (VOICES_TTS / t).exists()]
    if missing:
        fail(f"{len(missing)} synthetic lines missing in {VOICES_TTS} (run tools/tts_it.py and tools/tts_pick.py), "
             f"e.g. {missing[0]}")
    bcp.pack({t: (VOICES_TTS / t).read_bytes() for t in targets}, out / "Revived" / "VoicesTTS_it.bcp")
    print(f"  Revived/VoicesTTS_it.bcp: {len(targets)} synthetic lines")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--steam", type=Path, default=Path(r"D:\SteamLibrary\steamapps\common\Warrior Kings Battles"))
    ap.add_argument("--src", type=Path, default=ROOT / "Warrior Kings Battles 2026")
    ap.add_argument("--out", type=Path, default=ROOT / "game")
    args = ap.parse_args()
    steam, src, out = args.steam, args.src, args.out
    out.mkdir(parents=True, exist_ok=True)

    print("game files")
    build_exe(src, out)
    for name in STEAM_FILES:
        if not (steam / name).exists():
            fail(f"missing {steam / name}")
        copy(steam / name, out / name)
    if not md5(out / "data.bcp").startswith(DATA_ENG):
        fail("data.bcp is not Steam's English data")
    dll = ROOT / "wrapper" / "out" / "d3d8.dll"
    if not dll.exists():
        fail("wrapper\\out\\d3d8.dll missing: run wrapper\\build_uup.bat")
    copy(dll, out / "d3d8.dll")
    copy(ROOT / "wrapper" / "LICENSE.txt", out / "Revived" / "UUP-LICENSE.txt")
    launcher = ROOT / "launcher" / "out" / "WKB Revived.exe"
    if not launcher.exists():
        fail("launcher\\out\\WKB Revived.exe missing: run launcher\\build.bat")
    copy(launcher, out / "WKB Revived.exe")
    ini = out / "WKBRevived.ini"
    if not ini.exists():
        shutil.copy2(ROOT / "wrapper" / "WKBRevived.ini", ini)

    print("map packs")
    for m in MAPS:
        copy(src / m, out / "Maps" / Path(m).name)

    print("mods")
    for d in (out / "Mods").glob("*"):                 # mods dropped or renamed since the last build
        if d.is_dir() and d.name not in MODS:
            print(f"  removing {d.relative_to(ROOT)}")
            shutil.rmtree(d)
    for f in (out / "Revived").glob("*_*.bcp"):
        if f.stem.rsplit("_", 1)[0] not in {"Base", "Voices", "VoicesTTS", *MODS}:
            print(f"  removing {f.relative_to(ROOT)}")
            f.unlink()
    with tempfile.TemporaryDirectory(dir=ROOT / "scratch") as tmp:
        mods = mod_archives(src, tmp)
        for mod, paths in mods.items():
            for p in paths:
                copy(p, out / "Mods" / mod / p.name)
        print("revived archives")
        game_mods = {m: [out / "Mods" / m / p.name for p in ps] for m, ps in mods.items()}
        build_revived(src, out / "data.bcp", game_mods, out)
        print("unlocked generals")
        build_generals(out / "data.bcp", game_mods, out)
        print("italian voices")
        build_voices(src, out / "data.bcp", game_mods, out)
    print(f"done: {out}")


if __name__ == "__main__":
    main()
