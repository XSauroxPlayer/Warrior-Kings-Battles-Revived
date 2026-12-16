"""Game set fixes applied as text edits to the .cpp scripts, for the base game and for mods.

Each fix takes {path: text} (paths as stored in the BCP, e.g. "Warrior Kings Game Set/Characters/...")
and returns the changed files. A fix raises FixError when the text it expects is not there.

Usage: python tools/gsfix.py <data.bcp> [<mod.bcp> ...] <out_dir>
       writes the fixed files of the last BCP that has them (mods override the base) to out_dir.
"""
import re
import sys
from pathlib import Path

GS = "Warrior Kings Game Set/"
TREB = GS + "Characters/Trebuchet/Trebuchet Unit.cpp"
WAGON = GS + "Characters/Supply Wagon/Supply Wagon.cpp"
FILES = [TREB, WAGON]   # every file a fix may read or change


class FixError(Exception):
    pass


def block(text, kind, name):
    """Return (start, end) of the top-level `kind "name"` ... `END_kind` block."""
    m = re.search(rf'(?m)^[ \t]*{kind} "{re.escape(name)}"[^\n]*\n', text)
    if not m:
        raise FixError(f'{kind} "{name}" not found')
    e = re.compile(rf"(?m)^[ \t]*END_{kind}\b[^\n]*\n?").search(text, m.end())
    if not e:
        raise FixError(f'END_{kind} of "{name}" not found')
    return m.start(), e.end()


def drop_lines(text, patterns):
    out = [l for l in text.split("\n") if not any(re.match(rf"\s*{p}\s*$", l) for p in patterns)]
    return "\n".join(out)


# --- Trebuchet: limber / unlimber -----------------------------------------------------------------
# Battles builds the trebuchet in place and it can never move again, although it keeps its wheels,
# move animation and movement band. Black Cactus left a half-done "Limber Trebuchet" (commands,
# icons, strings, a "Trebuchet Limbered" that looks like a supply wagon) never offered to the
# player. We finish it: limbering turns the trebuchet into a mobile, non-firing version with the
# same model; unlimbering turns it back into the type it came from.

PAIRS = [("Trebuchet", "Trebuchet Limbered"), ("Multiplayer Trebuchet", "Multiplayer Trebuchet Limbered")]
PACK_TIME = 4  # seconds, like the rocket launcher's 5 s close animation

FIRING = [
    r'OFFERS_COMMAND "Capture"', r'OFFERS_COMMAND "Hold Fire"', r'OFFERS_COMMAND "Fire at Will"',
    r'OFFERS_COMMAND "Fire Trebuchet[^"]*"', r'OFFERS_COMMAND "Limber[^"]*"', r'OFFERS_COMMAND "Unlimber[^"]*"',
    r'DEFAULT_ATTACK_COMMAND "[^"]*"',
    r'INTRINSIC_REACTION "Siege Weapon : Make Decision On Newly Sighted Enemy"',
    r'INTRINSIC_REACTION "Trebuchet Respond to Attack Event"',
    r'INTRINSIC_REACTION "Attack most appropriate Victim for Trebuchet"',
    r'INTRINSIC_REACTION "Idle for Trebuchet"',
]
MOBILE = ["Move", "Halt", "Guard", "Run Away", "Board Vessel"]


def cmd_name(verb, deployed):
    return f"{verb} {deployed}"  # "Limber Trebuchet", "Unlimber Multiplayer Trebuchet", ...


def pack_section():
    out = ['\n// Limber / unlimber (Revived fix) ---------------------------------------------\n',
           'DECLARE_ITEM "Trebuchet Packing"\n',
           '\tEQUATION "Trebuchet Not Packing"\n\t\tENODE IS_ZERO\n\t\t\tENODE ITEM_VALUE "Trebuchet Packing" FINDER_SELF\n\tEND_EQUATION\n']
    for deployed, limbered in PAIRS:
        for verb, icon, hint, target in (("Limber", "limber", "Limber_Trebuchet", limbered),
                                         ("Unlimber", "unlimber", "Unlimber_Trebuchet", deployed)):
            name = cmd_name(verb, deployed)
            out.append(f'''
\tCOMMAND "{name}"
\t\tBUTTON_ENABLED\t\t"interface\\icons\\sic_{icon}.tga"
\t\tBUTTON_DEPRESSED\t"interface\\icons\\sic_{icon}_d.tga"
\t\tBUTTON_HIGHLIGHTED\t"interface\\icons\\sic_{icon}_high.tga"
\t\tICON_CONDITION "Trebuchet Not Packing"
\t\tHINT {hint}
\t\tUSE_ORDER "{name}"
\tEND_COMMAND

\t\tORDER "{name}"
\t\t\tPRE_CONDITION "Trebuchet Not Packing"
\t\t\tCLASS_TYPE OBJECT_REFERENCE
\t\t\tUSE_TASK "{name}"
\t\t\tTERMINATION_SEQUENCE
\t\t\t\tACTION SET_ITEM "Trebuchet Packing" FINDER_SELF CONSTANT 0
\t\t\tEND_TERMINATION_SEQUENCE
\t\t\tCANCELLATION_SEQUENCE
\t\t\t\tACTION SET_ITEM "Trebuchet Packing" FINDER_SELF CONSTANT 0
\t\t\tEND_CANCELLATION_SEQUENCE
\t\tEND_ORDER

\t\t\tTASK "{name}"
\t\t\t\tCLASS_TYPE OBJECT_REFERENCE
\t\t\t\tTASK_TARGET FINDER_SELF
\t\t\t\tPLAY_ANIMATION TAG "Idle"
\t\t\t\tSTART_SEQUENCE
\t\t\t\t\tACTION SET_ITEM "Trebuchet Packing" FINDER_SELF CONSTANT 1
\t\t\t\tEND_START_SEQUENCE
\t\t\t\tTRIGGER UNINTERRUPTIBLE_TIMER CONSTANT {PACK_TIME}
\t\t\t\t\tACTION SET_ITEM "Trebuchet Packing" FINDER_SELF CONSTANT 0
\t\t\t\t\tACTION CONVERT_TO CHARACTER "{target}" FINDER_SELF
\t\t\t\t\tACTION TERMINATE_THIS_TASK
\t\t\t\tEND_TRIGGER
\t\t\tEND_TASK
''')
    return "".join(out)


def limbered_block(deployed_text, deployed, limbered):
    t = deployed_text.replace(f'CHARACTER "{deployed}"', f'CHARACTER "{limbered}"', 1)
    t = drop_lines(t, FIRING + [rf'OFFERS_COMMAND "{c}"' for c in MOBILE])
    offers = "".join(f'\t\tOFFERS_COMMAND "{c}"\n' for c in MOBILE + [cmd_name("Unlimber", deployed)])
    if 'USE_PASSABILITY_FIELDS "Land Unit"' not in t:
        offers += '\t\tUSE_PASSABILITY_FIELDS "Land Unit"\n'
    i = t.rindex("END_CHARACTER")
    i = t.rindex("\n", 0, i) + 1
    return t[:i] + offers + t[i:]


def fix_trebuchet_limber(files):
    if TREB not in files or WAGON not in files:
        raise FixError("trebuchet or supply wagon script missing")
    treb, wagon = files[TREB], files[WAGON]
    if "Trebuchet Packing" in treb:
        return {}
    if re.search(r'OFFERS_COMMAND "Limber Trebuchet"', treb):
        return {}  # the mod already does its own limbering (e.g. Warrior Kings Battles 2)
    # 1. drop the unfinished Black Cactus version
    s, e = block(wagon, "CHARACTER", "Trebuchet Limbered")
    wagon = wagon[:s] + wagon[e:]
    m = re.search(r'(?ms)^[ \t]*COMMAND "Limber Trebuchet".*?^[ \t]*END_TASK[^\n]*\n.*?^[ \t]*COMMAND "Unlimber Trebuchet".*?^[ \t]*END_TASK[^\n]*\n', treb)
    if not m:
        raise FixError("old limber section not found")
    treb = treb[:m.start()] + treb[m.end():]
    # 2. deployed versions offer Limber; add the limbered versions after each
    for deployed, limbered in PAIRS:
        s, e = block(treb, "CHARACTER", deployed)
        body = treb[s:e]
        new = re.sub(r'(?m)^([ \t]*)(DEFAULT_ATTACK_COMMAND )',
                     lambda m: f'{m[1]}OFFERS_COMMAND "{cmd_name("Limber", deployed)}"\n{m[1]}{m[2]}', body, count=1)
        if new == body:
            raise FixError(f'DEFAULT_ATTACK_COMMAND not found in "{deployed}"')
        treb = treb[:s] + new + "\n" + limbered_block(body, deployed, limbered) + treb[e:]
    treb += pack_section()
    return {TREB: treb, WAGON: wagon}


FIXES = [fix_trebuchet_limber]


def apply_all(files):
    """Run every fix. Paths are matched without case and returned as spelled in FILES."""
    canon = {f.lower(): f for f in FILES}
    files = {canon.get(p.lower(), p): t for p, t in files.items()}
    changed = {}
    for fix in FIXES:
        out = fix({**files, **changed})
        changed.update(out)
    return changed


def main():
    sys.path.insert(0, str(Path(__file__).parent))
    import bcp
    *bcps, out_dir = sys.argv[1:]
    wanted = {f.lower() for f in FILES}
    files = {}
    for p in bcps:  # later archives override earlier ones
        for e in bcp.read_index(p):
            if e.path.lower() in wanted and e.form != 2:
                files[e.path] = bcp.read_file(p, e).decode("latin-1")
    for path, text in apply_all(files).items():
        dst = Path(out_dir) / path
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(text.encode("latin-1"))
        print("fixed", path)


if __name__ == "__main__":
    main()
