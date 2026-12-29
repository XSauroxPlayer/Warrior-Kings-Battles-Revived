# Warrior Kings: Battles — notes

Goal: the Steam English build as the base, English/Italian selectable (Italian texts and voices rebuilt on the English
data), selectable mods, known bugs fixed. Not a classic port: the game runs on Windows 10/11 with the 1.23 exe.

## Sources in this folder (all checked 2026-12-15)

| Path | What it is |
|---|---|
| `D:\SteamLibrary\steamapps\common\Warrior Kings Battles` | Steam install (app 299070). Steam ships exe **1.1**; the user replaced it with 1.23 build 152 + LAA flag, added AdrienTD's UUP `d3d8.dll`, map packs and the Plus addon. Read only: the build copies from it. |
| `Warrior Kings - Battles.7z`, `Warrior Kings - Battles/` | Italian retail 2003: `data.bcp` (Italian, v1.1 data), `patch_1_1.bcp`, exe build 141 (not used: only its data is read). |
| `Warrior.Kings.Battles-GOG/`, `Warrior Kings Battles 2026/versione gog*` | Same GOG installer 2.0.0.3 (English). |
| `Warrior Kings Battles 2026/necessari/` | `Warrior_Kings_Battles_123.exe` (1.23 build 152, timestamp 0x3F5313B3, md5 54cc6bb0…), UUP `d3d8.dll`, LAA tool. |
| `…/modding fatto da me/data eng originale da steam/data.bcp` | Steam English data (md5 6cb60769…). |
| `…/modding fatto da me/data italiano originale/` | Italian retail data (md5 b93b6469…) + extract; "dal web con aggiunte" is the same file. |
| `…/modding fatto da me/data Traduzione ITALIANA dal web/data.bcp` | Misnamed: identical to the **first** Warrior Kings Italian `WKdata.bcp` (Games Translator, 2025). |
| `…/modding fatto da me/data italiano per wkb plus con addon da discord/WKB_Plus_Ita.bcp` | Arthos' Italian WKB Plus (Language "Updated 04.10.21"), old Plus version. |
| `…/modding fatto da me/BCP Packer/input/` | User's 2021 Italian patch WIP: Language (Arthos + 112 translated Saracen strings), Disclaimer, 1430 sounds: 920 Italian retail, 40 WK1 same name, 177 WK1 renamed, 278 English, 15 unknown. |
| `…/mod/` | WKB Plus 9.5 + Addon 3.3 (S8n9), Grand Saljukis 3.0/3.1, "Warrior Kings Battles 2" mod (800 MB). |
| `…/map pack/` | Add92 MapPack 0.17 (also overrides `Mechanics/Automated Decoration.cpp`, same as GS 3.1), MapPack, Indonisgard (BCP 0.06 format). |
| `downloads/patch_v1231s/` | S8n9's exe patch V1.23.1S (ModDB, 2026-10-24, md5 fc4a0dd7…): 1.23 exe + LAA + new sections `.wkbmaps/.wkbdata/.wkbcode/.wkbui/.wkbgsc`; 4 GB, unlocked fps, 4K/widescreen, Intel artifacts, crashes, music freeze. |
| `downloads/wkuup/` | AdrienTD UUP source (MIT), v0.95. `extra/readme.txt` lists every fix and `wkuup_settings.txt` option. |
| `downloads/wktools/` | AdrienTD's BCP/model tools (bcppack source). |

## BCP format ("PAK File 2.01")

`tools/bcp.py` (list/extract/pack). Header 0x30 bytes, then u32 table offset, u32 table size. Table: u32 count,
count × (start, end, size, checksum, form), then the tree: u32 nfiles, (u32 index, u64 FILETIME, u8 len, UTF-16 name),
u32 ndirs, (u8 len, name, subtree). Form 1 stored, 4 LZRW3, 2 empty. The checksum is ignored (bcppack writes 0).
Priority between data.bcp, extra `.bcp` files and UUP's `data\` folder: **the copy with the newest FILETIME wins**
(UUP readme; Steam thread 6222330214314129908). To verify in the exe.

## Italian audio

Unit scripts (`MAP_SOUND_TAG … "Folder\file.wav"`) reference 1189 sound files. 208 of them are missing in the Italian
retail data (the units were silent there, and gun/rocket effects were missing). Rule from the user: in Italian no
unit speaks English and none is silent. Order: Italian retail → WK1 Italian same name → user's WK1 renames →
another fitting Italian line; non-speech effects from English. Still English in the WIP: Arch Druid 30, Scout 17,
Celestial Pikeman 11, Priest 7, Priestess 1, Generic Voices 2 (WK1 has scout, priest, priestess, celestial pikeman;
no arch druid).

Speech recognition (faster-whisper large-v3, 2026-12-15) of every voice file showed that the Italian retail data
has about 75 lines in **French** (gunner, sapper, explosive cart, imperial elephant, vandavar) and that many WIP
fillers carry another meaning. `lang/voices_it.tsv` now maps each slot to an Italian recording of the same
meaning where one exists (WK1 has the exact sapper and gunner lines, heavy horseman 2 = B-MOD cavalier de guerre…).

Lines with no Italian recording of that meaning are **synthetic** (user's choice, 2026-12-15): Chatterbox
Multilingual (MIT) clones the unit's Italian voice (or the English one, for units never dubbed) and says a faithful
translation. `lang/voices_tts_it.tsv` lists the lines, `lang/tts_voices_it.tsv` the reference clips per voice.
`tools/tts_it.py` writes 4 takes per line, `tools/tts_pick.py` keeps the one speech recognition understands best
(or the take named in `lang/tts_picks_it.tsv`) in `voices_tts/it/`, and the build packs them into
`Revived/VoicesTTS_it.bcp`, mounted after `Voices_it.bcp`. Deleting that file brings back the borrowed lines.
The same archive holds the 23 campaign briefings (`Sounds/Narration`, never recorded in Italian) and 3 Arch Druid lines
of `lang/narration_it.tsv` (2026-12-29): made on the CPU sentence by sentence, cloned from 10 s of WK1's Italian
narrator ("Celestial Level 7 - Map Briefing"), checked with Whisper, set to the loudness of the English file.
The F5-TTS Italian finetune was tried first and had a foreign accent.

Environments, all under `scratch/` (nothing in the user profile): `source scratch/tts/env.sh` sets every cache
and temp folder; Chatterbox runs in `scratch/tts/venv_cb` (Python 3.14, torch 2.11 cu128: torch 2.6, which
chatterbox pins on older Pythons, has no RTX 50 kernels); faster-whisper in `scratch/venv` (needs the
`nvidia/*/bin` folders of that venv on PATH).

## S8n9 exe V1.23.1S vs 1.23 (`python tools/../scratch/exediff.py`)

Changes 196 bytes of `.text` in 51 places plus new sections. It contains a subset of UUP's fixes baked in at the
same addresses (data dir 0x750903, custom MP maps 0x6EE346, music 0x4423E6/0x442661/0x442876, ratio 0x843D2C,
version text 0x771EED) and its own hooks (text drawing 0x77C390.., 0x5BEC85, 0x5C58E8, 0x5E74E3, 0x603810…).
Not in it: UUP 0.95 green tiles (0x409C5F), unresponsive window (0x44248D/0x442878), 4K text crash (0x593EEC), unit
teleport fix (UUP swaps GetTickCount in the IAT at 0x838290). Running UUP on top would patch some points twice.

Its own code (decompiled in `scratch/s8n9_added.c`, section at 0xA32000+):
- custom MP map list hook (0x6EE32B) that skips `Interactive Tutorial.lvl` and other listed maps;
- `timeBeginPeriod(1)` via winmm before 0x624E60 (1 ms timer resolution);
- camera: pitch smoothing/clamp around 85° (1.4835 rad, step ±0.1) at 0x603817/0x604171, zoom jump limit 30;
- 0x5F6098: values under 4.6 forced to 0;
- 0x5E74E3 / 0x5BF031: two flags read from the global at 0x96C8A0 (+0xAC, +0x44);
- text rendering: glyph quads batched into 16 buffers (4 shadow offsets) instead of one draw per glyph — speed.
No sound changes. Data/maps sections (`.wkbmaps/.wkbdata/.wkbui/.wkbgsc`) still to check.

## Sound

Engine sound classes: Sound_Device, Sound_Buffer (Create2D/Create_3D), Sound_Map, Sound_Handle (0x4E1000–0x4F0000;
Ghidra missed many functions there). Options: PlaySounds, Play3DSound. All voice WAVs are PCM 16-bit mono 22/44 kHz in
all three sources. Italian retail lines are longer than English: median ×1.26, 86 of 392 over ×1.6 — if a new sound
of the same unit stops the previous one, Italian lines get cut far more often (hypothesis).
Sound_Buffer vtable 0x83BD50 (one DirectSound buffer each): +0x08 play (4E2050: GetStatus, Restore if lost, Play),
+0x0C stop if playing (4E20C0), +0x10 release (4E2100: Stop, rewind, Release), +0x14 mute, +0x18 volume, +0x1C done?
DSOUND imports: ordinal 1 DirectSoundCreate at IAT 0x838028, ordinal 2 DirectSoundEnumerateA at 0x838024.
Diagnostics: `[Revived] SoundLog=1` (wrapper/revived_sound.cpp) logs each buffer stopped/released/rewound while
still playing, with its position, length and the exe return addresses on the stack.

- Legal screen `Interface/FrontEnd/Disclaimer.tga`: the Italian archives carry the Italian retail one (Empire
  Interactive text), except B-MOD, whose own picture has no text (`build.py` DISCLAIMER). Seen in game 2026-12-15.

## Known issues (to fix or check)

- Voices cut off often (user) — no reports online; investigate the exe's sound channel code.
- Trebuchet cannot move once deployed (user). TESTED IN GAME 2026-12-15 (base game, test map): "Smonta trabucco"
  hides the command for 4 s, the trebuchet then offers move and "Monta trabucco", and drives across the city. Cause: data, not the exe. WK1 offered Move/Board Vessel/Run Away;
  Battles removed them (built in place by the Sapper) but left an unfinished limber feature: "Limber/Unlimber
  Trebuchet" commands, icons and strings exist, never offered; "Trebuchet Limbered" sits in `Supply Wagon.cpp` (so it
  would look and act like a supply wagon) and the tasks play "Close"/"Open" animations the model lacks. Plus 9.5,
  Addon and GS keep it fixed; B-MOD (WKB2) only switches the commands on. Fix (user chose limbering): `tools/gsfix.py`
  `fix_trebuchet_limber` — Limber on both "Trebuchet" and "Multiplayer Trebuchet" (400 HP, range 160), two limbered
  types using the trebuchet model and its Move animation, no firing reactions, Unlimber back to the original type,
  4 s uninterruptible timer instead of the missing animations. Applies to base, Plus, Addon, GS; skips B-MOD.
  Data change: every multiplayer player needs the same files.
- English strings typos `Unlimber_Trebuchet` "Unimber Trebuchet", `Unlimber_Launcher` "Unlimber Rocker Launcher":
  fixed by `tools/lang.py` in every Language.txt. Also fixed there: `\Gold`/`\Food` without `n` in the cost lines of
  Explosive Cart and Mounted Huntress (shown on one line); the official Italian says "Legname" for the cart's Gold
  cost and "%dn" for the huntress (corrected in `lang/it.tsv`, for both the broken and the fixed English text).
- Crash after loading saves (`NEXT_UNIQUE_ID` pointing at no object; Steam thread 2592234299556747882). Not
  reproduced 2026-12-15: skirmish saved (saved\Save_Games), loaded from the main menu (starts paused, P resumes),
  new peasants trained, selected and moved for 2 minutes without a crash.
- Profiles: unlocked levels and generals live in `saved\Users\Global.usr` (same name in every language); the
  per-player profile is named after `DEFAULT_PLAYER_PROFILE` ("Human Player" / "Giocatore umano"), so switching
  language only changes that profile's own preferences.
- All generals unlocked (2026-12-16, user's choice): the unlockable generals are the PLAYER blocks of the game set's
  .gsf files that inherit from "Kingmaker Player" and have a GENERAL_CATEGORY (base 77, Plus 77, Addon 80, GS 82,
  B-MOD 77; the 4 templates have none). `tools/build.py` writes them to `Revived\<mod>_generals.txt`; at start the
  DLL (`UnlockGenerals` in revived.cpp, ini `UnlockGenerals=1`) merges them into `<saved>\Users\Global.usr`
  (UTF-16, keeps the other sections, creates the file with a new Guid if missing). Tested 2026-12-16 with minimized
  starts: base 77 added, second start no change, GS new file 82, user's own file +25 with its 22 levels kept.
- Crash after 1.5–2 h of play (Steam thread 350541595114578455).
- Crash in `ExceptionReport.txt` of the Steam folder: access violation at 0x70109E. FIXED in the DLL
  (`revived.cpp` `loc_70109E_UnknownGeneral`). FUN_007001a0 writes the user profile; in its `Unlocked_Generals`
  loop it looks each general up by name (0x5774E0, `this` = map at 0x920748, returns 0 when the name is unknown)
  and reads byte +0x78 of the result unchecked. A profile listing a general the mounted game set does not define
  (e.g. made with a mod) crashes on save. The patch (11 bytes at 0x70109E, original bytes checked) skips such names
  like the generals whose +0x78 flag is set, and logs it once.
- Settings in `HKLM\Software\Black Cactus\Warrior Kings Battles` (registry): moved to WKBRevived.ini by the DLL.
- Archive mounting (fixed 2026-12-15, first in-game test): the game's mount function 0x750660 resolves names
  against the game folder like the `*.bcp` it finds there; absolute paths all failed (`mount ...: FAILED` in the
  log, game ran in plain English). The DLL now passes `Maps\X`, `Mods\<Mod>\X`, `Revived\X`.
- Already fixed by UUP 0.95: unit teleport, music freezes, green terrain tiles, 4K text crash, unresponsive window,
  widescreen list, data directory and multi-BCP. Fixed by S8n9 exe: 4 GB, unlocked fps, 4K, Intel artifacts.
  Compatibility UUP + S8n9 exe not yet tested.
- Data bugs fixed by WKB Plus 9.5 (see its txt): only when Plus is enabled.
