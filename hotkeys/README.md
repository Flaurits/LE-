# Hotkey-panel

Brug en gammel telefon eller tablet som knap-panel til en Windows-pc.
Programmet kører på pc'en, og telefonen åbner bare en side i browseren.

## Kom i gang

1. Installer Python 3.10 eller nyere på pc'en: `winget install Python.Python.3.13`
2. Dobbeltklik på `start.bat`. Spørger firewallen, så tillad kun **private netværk**.
3. Åbn adressen fra vinduet i telefonens browser (samme wifi), og skriv koden.

Lad vinduet være åbent, mens panelet bruges.

## Ret knapperne

Ret `knapper.json`, som bliver lavet første gang. Gem filen, og genindlæs siden
på telefonen. Hver knap har `tekst`, `ikon`, `farve` og præcis én handling:

| Handling | Eksempel |
|---|---|
| Tryk på taster | `"taster": "ctrl+shift+s"` |
| Åbn program, mappe eller side | `"åbn": "C:\\Spil\\spil.exe"` (dobbelt `\\`) |
| Skriv tekst | `"skriv": "Med venlig hilsen"` |
| Lås pc'en | `"system": "lås"` |
| Flere ting i træk | `"kæde": [{"åbn": "notepad.exe"}, {"vent": 1500}, {"skriv": "Hej"}]` |

Taster: `a`-`z`, `0`-`9`, `f1`-`f24`, `ctrl`, `shift`, `alt`, `altgr`, `win`, `enter`,
`esc`, `tab`, `mellemrum`, `backspace`, `delete`, `insert`, `home`, `end`, `pageup`,
`pagedown`, `op`, `ned`, `venstre`, `højre`, `printscreen`, `plus`, `minus`, `komma`,
`punktum`, `afspil`, `næste`, `forrige`, `stop`, `lydop`, `lydned`, `lydfra`.

`f13`-`f24` findes ikke på de fleste tastaturer og er derfor gode til genveje i
f.eks. OBS og Discord.

## Sikkerhed

- Telefonen sender kun et knapnummer. Handlingerne ligger på pc'en.
- Forbindelsen er ikke krypteret. Brug den kun på dit eget wifi, og åbn ikke porten i routeren.
- Skriv ikke adgangskoder i `knapper.json`.
- Slet `kode.txt`, og genstart, for at få en ny kode.

## Begrænsninger

Windows blokerer tastetryk til programmer, der kører som administrator, og nogle
spil med anti-snyd afviser dem.

## Test

`python server.py --test` viser handlingerne uden at udføre dem.
`python -m unittest` kører testene.
