# Warrior Kings: Battles Revived

[Italiano](README.it.md)

[![Support me on Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/xsauroxplayer)

An unofficial patch for **Warrior Kings: Battles** (Black Cactus, 2003) on Windows 10/11. It is applied to your own
copy of the game: English or Italian at a click, four well-known mods to choose from, extra maps, and fixes for
long-standing bugs.

![Skirmish in Italian](docs/screenshot.png)

## Play

1. You need your own copy of Warrior Kings: Battles. Tested with the Steam version; GOG is not tested yet.
2. Download `Warrior-Kings-Battles-Revived.zip` from the [Releases](../../releases) page.
3. Back up `Warrior Kings - Battles.exe` in the game folder, then extract the zip into the game folder and let it
   overwrite the files.
4. Start **`WKB Revived.exe`**, choose the language and the game (original or a mod), then Play.

![Launcher](docs/launcher.png)

The game starts at 800x600: pick your resolution in Options (the mod menus are made for wide screens).

Steam starts the original exe: to play with the patch, start `WKB Revived.exe` (or add it to Steam as a
non-Steam game).

## What it does

- **English or Italian.** The Italian edition is rebuilt on the English data. The Italian retail release has
  missing lines, broken texts and units speaking French. Here every text is in Italian, for the base game and for
  every mod. The voices come from the official Italian edition, from the first Warrior Kings (as the Italian
  translation already did for some units) or are synthetic (see below). No unit stays silent or speaks English.
- **Mods, one at a time:** WKB Plus 9.5, WKB Plus Addon 3.3, Grand Saljukis 3.1, B-MOD. Each mod keeps its own saves
  and profiles (`saved\<mod>`).
- **All generals unlocked:** every Kingmaker general can be picked in skirmish without playing the campaign first,
  in the base game and in every mod (`UnlockGenerals=0` in the ini turns it off).
- **Map packs always on:** Add92 MapPack 0.17, MapPack, Indonisgard.
- **Trebuchet:** it can be limbered and moved again. The game had the commands and the icons but never offered
  them. *Limber* takes 4 seconds, then the trebuchet moves like a wagon. *Unlimber* sets it up to fire again. This
  changes the game data, so every player of a multiplayer game needs the same version.
- **Crash fixed:** saving the profile crashed (access violation at 0x70109E) when it listed a general the current
  game or mod does not define.
- **Text fixes:** English typos ("Unimber Trebuchet", "Rocker Launcher", cost lines run together) and Italian
  mistakes (the explosive cart cost in "wood" instead of gold, and others).
- **Includes AdrienTD's WK Universal Unofficial Patch 0.95:** unit teleport, music freezes, green terrain tiles,
  4K text crash, unresponsive window, all screen resolutions, custom multiplayer maps.
- **No registry:** the settings live in `WKBRevived.ini` next to the game.

### Synthetic voices

The Italian edition has no recording for 145 lines: lines that were in French, or that used another unit's
voice with a different meaning. These lines were generated with
[Chatterbox Multilingual](https://github.com/resemble-ai/chatterbox) (MIT), which reproduces the unit's own
voice speaking a faithful Italian translation. The 23 spoken briefings of the Kingmaker campaign and three Arch Druid lines,
which no Italian edition ever had, were made the same way: the narrator has the voice of the first Warrior Kings'
Italian narrator. They sound close to the originals but not identical. They are kept
apart, in `Revived\VoicesTTS_it.bcp`. Delete that file and those units go back to real recordings borrowed from
other units, and the briefings to English.

## Settings

`WKBRevived.ini`, section `[Revived]` (the launcher writes the first two):

| Key | Meaning |
|---|---|
| `Mod` | mod folder under `Mods\` (`WKB Plus`, `WKB Plus Addon`, `Grand Saljukis`, `B-MOD`); empty = original game |
| `Language` | `en` or `it` |
| `Log` | `1` = write `WKBRevived.log` (archives mounted, fixes applied) |
| `UnlockGenerals` | `1` = every Kingmaker general unlocked in the profile (default); `0` = only the ones beaten in the campaign |
| `SoundLog` | `1` = log every sound stopped before its end (diagnostics for cut-off voices) |

Section `[UUP]` holds the options of AdrienTD's patch, with the same names as its `wkuup_settings.txt`. The game
writes its own settings (`[Game]`, `[Renderer]`, ...) to the same file.

## Known issues

- A crash after loading some saves (`NEXT_UNIQUE_ID`) and a crash after 1.5–2 hours of play are reported online
  and not fixed yet.
- B-MOD is a multiplayer mod.

## Building

Requirements: Windows, Visual Studio 2022 (C++ x86 tools), Python 3.12+, 7-Zip.

The build reads the original material, which is not in this repository: the Steam install, the official 1.23 exe,
the Italian retail data, the first Warrior Kings' Italian data, the mods and the map packs (the paths are at the top
of `tools/build.py`).

```
build.bat --steam "D:\SteamLibrary\steamapps\common\Warrior Kings Battles" --src "<folder with the material>"
powershell -ExecutionPolicy Bypass -File tools\make_dist.ps1
```

`build.bat` builds `wrapper\out\d3d8.dll` (UUP + `revived*.cpp`), the launcher and the game folder `game\`.
`make_dist.ps1` writes `dist\Warrior-Kings-Battles-Revived.zip`.

- `tools/lang.py`: the Italian texts. Sources, in order: `lang/it.tsv`, the official translation, the fan
  translations. The printf placeholders are checked.
- `tools/voices.py`: builds `lang/voices_it.tsv`.
- `tools/tts_it.py` and `tools/tts_pick.py`: the synthetic lines.
- `tools/gsfix.py`: the game-data fixes.
- `tools/bcp.py`: reads and writes the BCP archives.

The details are in [NOTES.md](NOTES.md).

## Testing

- `Log=1` writes `WKBRevived.log`: every archive should say `ok`.
- `SoundLog=1` logs cut-off sounds.
- `scratch/test/run_game.py` (not in the repository) drove the game with scripted clicks, screenshots and audio
  recording for the tests described in NOTES.md.

## Credits

- AdrienTD: WK Universal Unofficial Patch (MIT, sources in `wrapper/`).
- S8n9: WKB Plus and its Addon.
- Bast: B-MOD.
- The authors of Grand Saljukis and of the map packs.
- Arthos: Italian translation of WKB Plus.
- Resemble AI: Chatterbox.

## License

The code in this repository is under the MIT license ([LICENSE](LICENSE)). The UUP sources keep their own MIT
license (`wrapper/LICENSE.txt`). Warrior Kings: Battles and its data belong to their rights holders. The mods and
map packs belong to their authors.

## Support

If you like this project, you can support me on [Ko-fi](https://ko-fi.com/xsauroxplayer).
