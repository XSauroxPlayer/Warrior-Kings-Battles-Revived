"""Languages/Language.txt: parse, change values in place, build the file for a mod and a language.

Format: Latin-1, CRLF, lines `KEY<tabs>"value"`, comments `//`. Values use \\n for new lines.
"""
import re

LANGUAGE_FILE = "Languages/Language.txt"
SPEC = re.compile(r"%[-+ #0]*\d*(?:\.\d+)?[a-zA-Z]")
NUM = re.compile(r"(?<!%)\b\d+(?:\.\d+)?")
PAIR = re.compile(r'(?P<key>[^\s"]+)(?P<sep>\s*)"(?P<value>[^"]*)"')

# English typos in the original texts (key: (wrong, right)); applied only when the value still matches.
EN_FIXES = {
    "Unlimber_Trebuchet": ("Unimber Trebuchet", "Unlimber Trebuchet"),
    "Unlimber_Launcher": ("Unlimber Rocker Launcher", "Unlimber Rocket Launcher"),
    # "\\Gold", "\\Food": missing n, the game showed "Food - 0Gold - 0" on one line.
    "Explosive_Cart": (r"Explosive Cart\nFood - %d\Gold - %d\nFood Consumption - %d\nSend to your enemy, and then "
                       r"detonate it.  Ha, ha!", r"Explosive Cart\nFood - %d\nGold - %d\nFood Consumption - %d\nSend to "
                       r"your enemy, and then detonate it.  Ha, ha!"),
    "Spawning_Explosive_Cart_would_put_Food_Production_into_the_Red": (
        r"Explosive Cart\nFood - %d\Gold - %d\nFood Consumption - %d\nSpawning Explosive Cart would put Food Production "
        r"into the Red", r"Explosive Cart\nFood - %d\nGold - %d\nFood Consumption - %d\nSpawning Explosive Cart would put "
        r"Food Production into the Red"),
    "Spawning_Pagan_Bowoman_would_put_Food_Production_into_the_Red": (
        r"Mounted Huntress\nFood - %d\nMaterials - %d\Food Consumption - %d\nSpawning Mounted Huntress would put Food "
        r"Production into the Red", r"Mounted Huntress\nFood - %d\nMaterials - %d\nFood Consumption - %d\nSpawning "
        r"Mounted Huntress would put Food Production into the Red"),
}


def decode(data):
    return data.decode("latin-1")


def encode(text):
    return text.encode("latin-1")


def _pairs(line):
    """KEY "value" pairs of one line. The game reads the file as a stream of key/value pairs, so a
    line with a missing closing quote holds two entries (the official Italian file has a few)."""
    if line.lstrip().startswith("//"):
        return []
    return list(PAIR.finditer(line))


def parse(text):
    """{key: value} in file order (later duplicates win, as the game reads top to bottom)."""
    out = {}
    for line in text.splitlines():
        for m in _pairs(line):
            out[m["key"]] = m["value"]
    return out


def set_values(text, values, header="// Added by WKB Revived"):
    """Replace the values of existing keys in place, every occurrence (some mods define a key twice);
    append missing keys at the end. A line that held two entries is split in two."""
    found = set()
    lines = text.split("\r\n")
    for i, line in enumerate(lines):
        pairs = _pairs(line)
        if not any(m["key"] in values for m in pairs):
            continue
        found.update(m["key"] for m in pairs)
        parts = [f'{m["key"]}{m["sep"]}"{values.get(m["key"], m["value"])}"' for m in pairs]
        lines[i] = "\r\n".join(parts)
    left = {k: v for k, v in values.items() if k not in found}
    if left:
        while lines and lines[-1] == "":
            lines.pop()
        lines += ["", header] + [f'{k}\t\t\t\t"{v}"' for k, v in left.items()] + [""]
    return "\r\n".join(lines)


# Keys whose text a translated mod (B-MOD, French) only re-translated: story, diplomacy, biographies, tutorials,
# menus. The official Italian of the same key is reused for them when the numbers match. Unit, building and
# research texts are not here: mods change their costs, requirements and abilities.
NARRATIVE = re.compile(r"^(Diplomatic_|AI_BIOG_|Company_Description|Company_Unit|TUTORIAL_|TE_|TC_|FRONT_END_|"
                       r"KINGMAKER_|MAIN_MENU|MULTIPLAYER_|SINGLE_PLAYER|IN_GAME|RETAIL_MENU|ADVANCED_GRAPHICS|"
                       r"CONFIGURE_|LOADING_|(TWO|THREE|FOUR|FIVE|SIX|SEVEN|EIGHT)_PLAYERS|Province_|"
                       r"BUILDING_PLACEMENT_|FRENCH_CREDITS|Campaign_|Military_|Provincial_|DIALOG_|"
                       r"[A-Z]+_(MISSION_BRIEF|VICTORY|DEFEAT|DIPLOMATIC_OFFER))")
DIGITS = re.compile(r"\d+")


def loose(s):
    """Text without spacing, case and non-ASCII letters, to spot texts a mod only re-saved."""
    return re.sub(r"[^0-9a-z%]", "", s.lower())


def load_tm(path):
    """Translation memory: tab-separated `english<TAB>italian` lines, # comments. Text as in Language.txt
    (\\n escapes kept). Returns {english: italian}."""
    tm = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line and not line.startswith("#") and "\t" in line:
                en, it = line.split("\t", 1)
                tm[en] = it
    return tm


class Italian:
    """Italian values for any mod's Language.txt.

    Order: official Italian translation when the mod kept the base English text; the fan translations
    (user's WIP, Arthos' WKB Plus ITA) when the text is WKB Plus/Addon's and the numbers match; the
    translation memory (lang/it.tsv); else the English text stays and is reported.
    """

    def __init__(self, base_en, base_it, fan, plus_en, tm):
        self.base_en, self.base_it, self.fan, self.plus_en, self.tm = base_en, base_it, fan, plus_en, tm

    def value(self, key, en, narrative=False):
        """Italian for `en`, or None. narrative: reuse the official Italian of NARRATIVE keys (see there). A translation must keep the English printf specifiers in order:
        the game fills them with numbers and names, a mismatch shows garbage or can crash."""
        if not en.strip() or en == key:
            return en
        spec = SPEC.findall(en)
        ok = lambda v: v is not None and SPEC.findall(v) == spec
        if en in self.tm and ok(self.tm[en]):
            return self.tm[en]
        base = self.base_en.get(key)
        if base is not None and (base == en or loose(base) == loose(en)) and ok(self.base_it.get(key)):
            return self.base_it[key]   # loose: some mods lost accented letters or changed spacing
        official = self.base_it.get(key)
        if narrative and official is not None and NARRATIVE.match(key):
            # Biographies: numbers are often words in one language; the exe passes the base English arguments.
            bio = key.startswith("AI_BIOG_")
            digits = lambda s: sorted(DIGITS.findall(SPEC.sub("", s)))
            if (ok(official) or bio and SPEC.findall(official) == SPEC.findall(base or "")) \
                    and (bio or digits(official) == digits(en)):
                return official
        nums = NUM.findall(en)
        if any(p.get(key) == en for p in self.plus_en):
            for src in self.fan:
                v = src.get(key)
                if v and v != en and ok(v) and NUM.findall(v) == nums:
                    return v
        return None

    def missing(self, mod_text, narrative=False):
        return {k: v for k, v in parse(decode(mod_text)).items() if self.value(k, v, narrative) is None}

    def build(self, mod_text, narrative=False):
        cur = parse(decode(mod_text))
        out = {}
        for k, en in cur.items():
            v = self.value(k, en, narrative)
            if v is not None and v != en:
                out[k] = v
        return encode(set_values(decode(mod_text), out)), len(self.missing(mod_text, narrative))


# Mods whose texts are a translation (B-MOD is French with some English): see NARRATIVE.
TRANSLATED_MODS = {"B-MOD"}


def build(data, code, mod, italian=None):
    """Language file for `mod` ("Base" or a Mods\\ folder name) in language `code` from the mod's file.
    Returns (bytes, number of untranslated texts)."""
    text = decode(data)
    if code == "en":
        cur = parse(text)
        fixes = {k: right for k, (wrong, right) in EN_FIXES.items() if cur.get(k) == wrong}
        return encode(set_values(text, fixes)), 0
    if code == "it":
        return italian.build(data, mod in TRANSLATED_MODS)
    raise NotImplementedError(f"language {code}")
