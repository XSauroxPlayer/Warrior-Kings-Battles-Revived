# Warrior Kings: Battles Revived

[English](README.md)

[![Support me on Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/xsauroxplayer)

Una patch non ufficiale per **Warrior Kings: Battles** (Black Cactus, 2003) su Windows 10/11. Si applica alla
propria copia del gioco e offre:
- inglese o italiano con un clic;
- quattro mod note tra cui scegliere;
- mappe aggiuntive;
- la correzione di difetti storici.

![Schermaglia in italiano](docs/screenshot.png)

## Giocare

1. Serve una copia di Warrior Kings: Battles. La patch è provata con la versione Steam; la versione GOG non è ancora
   provata.
2. Scarica `Warrior-Kings-Battles-Revived.zip` dalla pagina [Releases](../../releases).
3. Fai una copia di sicurezza di `Warrior Kings - Battles.exe` nella cartella del gioco, poi estrai lo zip nella
   cartella del gioco sovrascrivendo i file.
4. Avvia **`WKB Revived.exe`**, scegli la lingua e il gioco (originale o una mod), poi Gioca.

![Launcher](docs/launcher.png)

Il gioco parte a 800x600: scegli la tua risoluzione in Opzioni (i menu delle mod sono pensati per schermi
larghi).

Steam avvia l'exe originale. Per giocare con la patch avvia `WKB Revived.exe`, oppure aggiungilo a Steam come gioco
non Steam.

## Cosa fa

- **Inglese o italiano.** L'edizione italiana è ricostruita sui dati inglesi. Quella venduta nei negozi aveva
  battute mancanti, testi rovinati e unità che parlavano francese. Qui tutti i testi sono in italiano, per il gioco
  base e per ogni mod. Le voci vengono da tre fonti:
  - l'edizione italiana ufficiale;
  - il primo Warrior Kings, come faceva già la traduzione italiana per alcune unità;
  - la sintesi vocale (vedi sotto).

  Nessuna unità resta muta o parla inglese.
- **Mod, una alla volta:** WKB Plus 9.5, WKB Plus Addon 3.3, Grand Saljukis 3.1, B-MOD. Ogni mod ha i suoi
  salvataggi e profili (`saved\<mod>`).
- **Tutti i generali sbloccati:** ogni generale del Kingmaker si può scegliere in schermaglia senza prima giocare la
  campagna, nel gioco base e in ogni mod (`UnlockGenerals=0` nell'ini lo disattiva).
- **Map pack sempre attivi:** Add92 MapPack 0.17, MapPack, Indonisgard.
- **Trabucco:** si può di nuovo smontare e spostare. Il gioco aveva già comandi e icone, ma non li offriva mai.
  - *Smonta trabucco* richiede 4 secondi, poi il trabucco si muove come un carro.
  - *Monta trabucco* lo rimette in posizione di tiro.

  Questa correzione cambia i dati del gioco, quindi in multigiocatore tutti devono avere la stessa versione.
- **Crash corretto:** il salvataggio del profilo andava in crash (violazione di accesso a 0x70109E) se il profilo
  elencava un generale che il gioco o la mod in uso non definisce.
- **Testi corretti:**
  - refusi inglesi: "Unimber Trebuchet", "Rocker Launcher", voci di costo attaccate;
  - errori italiani, per esempio il carro esplosivo che costava "legname" invece di oro.
- **Include la WK Universal Unofficial Patch 0.95 di AdrienTD**, che corregge:
  - teletrasporto delle unità, blocchi della musica, caselle verdi del terreno;
  - crash del testo in 4K, finestra che non risponde;
  - in più: tutte le risoluzioni dello schermo e le mappe multigiocatore personalizzate.
- **Niente registro di sistema:** le impostazioni stanno in `WKBRevived.ini` accanto al gioco.

### Voci sintetiche

Per 145 battute l'edizione italiana non ha una registrazione adatta: battute in francese, o affidate alla voce di
un'altra unità con un altro significato. Queste battute sono generate con
[Chatterbox Multilingual](https://github.com/resemble-ai/chatterbox) (MIT). Il programma riproduce la voce
dell'unità e le fa pronunciare una traduzione fedele. Allo stesso modo sono fatti i 23 briefing parlati della campagna
Kingmaker e tre battute dell'Arcidruido, mai esistiti in italiano: il narratore ha la voce di quello italiano del
primo Warrior Kings. Il risultato somiglia agli originali, ma non è identico.

Le voci sintetiche stanno in un archivio a parte, `Revived\VoicesTTS_it.bcp`. Se lo cancelli, quelle unità tornano
alle registrazioni vere prese da altre unità e i briefing all'inglese.

## Impostazioni

`WKBRevived.ini`, sezione `[Revived]` (il launcher scrive le prime due):

| Chiave | Significato |
|---|---|
| `Mod` | cartella della mod in `Mods\` (`WKB Plus`, `WKB Plus Addon`, `Grand Saljukis`, `B-MOD`); vuota = gioco originale |
| `Language` | `en` o `it` |
| `Log` | `1` = scrive `WKBRevived.log` (archivi montati, correzioni applicate) |
| `UnlockGenerals` | `1` = tutti i generali del Kingmaker sbloccati nel profilo (predefinito); `0` = solo quelli battuti nella campagna |
| `SoundLog` | `1` = registra ogni suono interrotto prima della fine (diagnosi delle voci troncate) |

La sezione `[UUP]` contiene le opzioni della patch di AdrienTD, con gli stessi nomi del suo `wkuup_settings.txt`.
Il gioco scrive le sue impostazioni (`[Game]`, `[Renderer]`, ...) nello stesso file.

## Problemi noti

- Due crash segnalati online non sono ancora corretti:
  - dopo il caricamento di alcuni salvataggi (`NEXT_UNIQUE_ID`);
  - dopo 1,5–2 ore di gioco.
- B-MOD è una mod multigiocatore.

## Compilare

Requisiti: Windows, Visual Studio 2022 (strumenti C++ x86), Python 3.12+, 7-Zip.

La compilazione legge il materiale originale, che non è in questo repository:
- l'installazione Steam e l'exe ufficiale 1.23;
- i dati italiani del gioco venduto nei negozi;
- i dati italiani del primo Warrior Kings;
- le mod e i map pack.

I percorsi sono all'inizio di `tools/build.py`.

```
build.bat --steam "D:\SteamLibrary\steamapps\common\Warrior Kings Battles" --src "<cartella del materiale>"
powershell -ExecutionPolicy Bypass -File tools\make_dist.ps1
```

`build.bat` compila tre cose: `wrapper\out\d3d8.dll` (UUP + `revived*.cpp`), il launcher e la cartella di gioco
`game\`. `make_dist.ps1` scrive `dist\Warrior-Kings-Battles-Revived.zip`.

Gli strumenti in `tools/`:
- `lang.py`: i testi italiani. Le fonti, in quest'ordine, sono `lang/it.tsv`, la traduzione ufficiale e le
  traduzioni amatoriali. Controlla anche i segnaposto printf.
- `voices.py`: costruisce `lang/voices_it.tsv`.
- `tts_it.py` e `tts_pick.py`: le battute sintetiche.
- `gsfix.py`: le correzioni ai dati di gioco.
- `bcp.py`: legge e scrive gli archivi BCP.

I dettagli sono in [NOTES.md](NOTES.md).

## Test

- `Log=1` scrive `WKBRevived.log`: ogni archivio deve risultare `ok`.
- `SoundLog=1` registra i suoni troncati.
- `scratch/test/run_game.py` (non incluso nel repository) ha guidato il gioco nei test descritti in NOTES.md, con
  clic programmati, screenshot e registrazione dell'audio.

## Crediti

- AdrienTD: WK Universal Unofficial Patch (MIT, sorgenti in `wrapper/`).
- S8n9: WKB Plus e il suo Addon.
- Bast: B-MOD.
- Gli autori di Grand Saljukis e dei map pack.
- Arthos: traduzione italiana di WKB Plus.
- Resemble AI: Chatterbox.

## Licenza

Il codice di questo repository è sotto licenza MIT ([LICENSE](LICENSE)). I sorgenti della UUP mantengono la loro
licenza MIT (`wrapper/LICENSE.txt`). Warrior Kings: Battles e i suoi dati appartengono ai rispettivi titolari dei
diritti. Le mod e i map pack appartengono ai loro autori.

## Supporto

Se ti piace questo progetto, puoi sostenermi su [Ko-fi](https://ko-fi.com/xsauroxplayer).
