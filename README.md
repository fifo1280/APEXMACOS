# APEX – simulace palubního počítače DPMLJ (reálná data) + informační panel v prohlížeči

Desktopová aplikace (Python + pygame) simuluje palubní počítač **APEX** (podle vašich fotografií) a pohání ho
**reálnými daty z GTFS** (Dopravní podnik měst Liberce a Jablonce nad Nisou, feed `20261030-0636`, platný 1. 11. – 12. 12. 2026).
Přes **localhost** se k ní připojí **HTML panel linky 17** (vzhled převzatý z vaší prezentace), který si sám doplňuje
názvy zastávek, časy, pásma a **skutečný aktuální čas**. Hlášení se přehrávají z vašich mp3.

## Spuštění
Potřebujete Python 3.9+ (Windows / Linux / macOS).

```
pip install -r requirements.txt
python app.py
```
nebo `run.bat` (Windows) / `./run.sh`. Otevře se okno APEXu a v prohlížeči panel na `http://127.0.0.1:8017/`
(port se při obsazení sám posune; adresa je vždy vidět ve spodní části okna a ve výpisu).

Volby: `--service 034 --typ 3` (rovnou zadá službu) · `--time 16:55` (začít v jiný čas) · `--warp 10` (zrychlit čas, pro zkoušení) ·
`--gtfs cesta/gtfs.zip` (jiný GTFS; nejnovější `*.zip` ve složce `data/` se použije automaticky) ·
`--no-sound` (hlášení přehraje panel v prohlížeči) · `--no-browser` · `--port 8017`.

## Co zadat do APEXu (krok za krokem)
Okno ukazuje **jen displej APEXu** (bez rámu a lišt). Ovládání: myš (klik na displej) a klávesnice – číslice, **Enter**, **Backspace**, šipky, **Esc**.
Klávesy simulace: **F1** nápověda (přehled kláves) · **F2** výběr panelů v prohlížeči · **F3** nastavení simulace (čas, automatické přihlášení, ev. číslo) · **F4** hledání spojů (tlačítko synchronizuje čas s APEXem) · **F5** přehled služeb (PDF) · **F6** kódy služebních textů (PDF) · **F7** správa řidičů · **F8** zastávky na znamení · **F9** QR kódy pro ovládání z telefonu/tabletu · **F10** ladění · **F11** celá obrazovka. Na Macu ⌘ + I/P/T/S/D/X/A/Z/R/B/F.

1. Na hlavní obrazovce stiskněte **Menu** (nebo Enter) → **Služba/Typ JŘ**.
2. Zadejte **Službu** (3 číslice, např. `034`), šipkou ↓ / klikem přejděte na **Typ JŘ** a zadejte `1`, `2` nebo `3`:
   `1` = pracovní den, `2` = sobota, `3` = neděle/svátek. Potvrďte **Ent**.
3. APEX načte skutečné spoje služby z GTFS pro nejbližší den daného typu (dnes = typ 3, neděle), umístí vozidlo podle jízdního řádu
   a ukáže **cílovou zastávku, příští zastávku, odjezd, službu/linku (např. `034/17`), odchylku** a **ev. číslo vozu**.
4. Které služby existují, uvidíte v **prehled_sluzeb.pdf** (v balíčku; **F7** ho znovu vytvoří a otevře) – přehledně podle typu JŘ a linky, včetně odjezdů spojů.

**Linka 17 (příklady):** typ 1 → služby `063`, `064` · typ 2 → `035` · typ 3 → `034`.
Číslování služeb: **001–099 tramvaje** (linky 2, 3, 5, 11 a výlukové X2/X3), **101–699 městské autobusy** (podle linky a času odjezdu), **801+ zvláštní linky** (500, 600, poptávková doprava). Přesná čísla závisí na typu JŘ a dni – viz přehled služeb (F7).

> **Poctivá poznámka ke službám:** GTFS neobsahuje oběhy vozidel (`block_id` je prázdné), proto jsou **čísla služeb odvozená**:
> návazné spoje stejné linky (konec spoje = začátek dalšího, přestávka do 90 min; autobusy mohou na téže zastávce střídat nejvýš dvě linky, do 30 min) se spojí do jedné služby (nejvýš 14 h) a očíslují podle druhu vozidla (viz výše)
> podle linky a času. Spoje, názvy zastávek, časy, pásma i směry jsou **reálné z GTFS**; skutečná čísla služeb DPMLJ se mohou lišit.

### Hlavní obrazovka a režimy
- **Automaticky** (výchozí; ▲ červená): vozidlo jede podle jízdního řádu a reálných hodin. Po příjezdu na zastávku se displej **sám přepne
  na další zastávku** a stejně tak panel. Tlačítko **Vyhlaš** přehraje hlášení aktuální zastávky a **10 s po dohrání** automaticky hlášení
  příští zastávky (`PZ`/`PZK`). **Odchylka** = skutečný čas − jízdní řád (před odjezdem záporná; zpoždění nad 30 s červeně).
- **Ručně** (▲ zelená; ◄ ► krokují): **Vyhlaš** 1× = aktuální zastávka · 2× = odjezd, přepne se na příští zastávku a zazní `PZ` ·
  3× = příjezd a aktuální · 4× = odjezd a `PZ` … (stále dokola; na konečné `KZ`).
- Všechny tři šipky jsou červené, **Vyhlaš** zelené (jako na přístroji).
- **F2 / F3** simulují zpoždění/náskok vozidla (úsek pak trvá o 30 s déle/kratší).
- Zadní vůz soupravy (terminál podřízený) tu není – simulace je jeden přístroj; hodiny jdou podle skutečného času.

### Menu
**Služba/Typ JŘ** · **Uzavření/Otevření odpočtu** (jen přepínač s hláškou) · **Telefon** (seznam čísel) · **Budík** (zadejte hodiny a minuty a Ent; v ten čas
zazní signál a „Odjezd ze zastávky“) · **Ruční hlášení** (doplňková funkce, bez hlasu) · **Další** (Menu 2: hlásič den/noc/mic,
**vynechání zastávek** – vynechané zastávky zmizí z hlášení i z panelu, noční zobrazení, jas).

## Hlášení (mp3)
Soubory z vašeho archivu jsou ve `data/audio` (přejmenované na bezpečné názvy, přiřazení je v `manifest.json`; skript `tools/prepare_audio.py`
přípravu zopakuje, i pro názvy s `#U00fa`). Význam podle vaší legendy:

| Předpona | Kdy zazní |
|---|---|
| `PZ` | příští zastávka (JMÉNO) – po Vyhlaš |
| *(bez předpony)* | aktuální zastávka – po Vyhlaš |
| `PZK` | příští zastávka je konečná |
| `KZ` | konečná zastávka |

Zastávky se hledají podle jména bez diakritiky/interpunkce (např. `Ulice 28.října`). U linky 17 jsou všechna hlášení k dispozici;
pro krátké spoje do **Arény** chybí `PZK/KZ Aréna`, použije se běžné hlášení. U 27 zastávek z celého GTFS chybí i základní hlášení
(např. Brandl, Liplastec, U Soudu, …) – panel je ukáže, jen bez zvuku.

## Informační panel (HTML, localhost)
`http://127.0.0.1:8017/` – otevřete v prohlížeči, na druhém monitoru nebo v celoobrazovkovém režimu (F11).
- Dole **skutečný čas** (HH:MM), vlevo číslo linky, sloupec **pásma**, názvy a **časy z GTFS**, nahoře cílová zastávka. Seznam se při změně
  plynule posouvá; tři čárky = další zastávky nejsou zobrazeny; na konečné zůstane jen cíl (jako v prezentaci).
- Ikona reproduktoru se rozsvítí při hlášení. Panel se aktualizuje 4× za sekundu (`/state` ve formátu JSON).
- Zvuk: ve výchozím stavu hraje aplikace. `?audio=1` (např. `http://127.0.0.1:8017/?audio=1`) přehraje hlášení v prohlížeči
  (po prvním kliknutí – prohlížeče blokují automatický zvuk); `?audio=0` ho ztiší.
- Pomocná API: `/api/step?d=1`, `/api/announce`, `/api/lag?s=30`, `/api/service?code=034&typ=3`.
Panel poslouchá jen na 127.0.0.1 (z jiných počítačů není dostupný).

## Omezení
- Polohu vozidla simuluje čas podle jízdního řádu (bez GPS). Odchylka je simulovaná tlačítky zdržení.
- Panel je kreslen z geometrie slidů (stejné rozložení a barvy) a přizpůsobuje se oknu; font Helvetica Neue je nahrazen dostupným písmem.
- Různé typy dnů jsou odvozeny z českého kalendáře svátků; platnost dat končí 12. 12. 2026 (pak nahraďte GTFS novějším).

## Struktura
`app.py` okno a ovládání · `apexsim/gtfs.py` data · `apexsim/engine.py` simulace · `apexsim/apexui.py` kresba APEXu · `apexsim/audio.py` hlášení ·
`apexsim/server.py` localhost server · `web/panel.html` panel · `data/gtfs`, `data/audio` · `tools/prepare_audio.py`.


## Přihlášení (otevření odpočtu), správa řidičů a ostatní novinky
- Bez přihlášení nejde zadat službu. V APEXu: **Menu → Otevření odpočtu** → ev. č. vozu, heslo, kód řidiče (Enter = další pole, na posledním přihlášení).
  Po přihlášení se rovnou nabídne zadání služby a typu JŘ; **Uzavření odpočtu** řidiče odhlásí.
- Výchozí účty nejsou. Řidiče vytvoříš na skryté stránce správy (F9): otevřeš ji heslem správce (nastavené v programu, v souborech je jen jeho hash), pak přidáš řidiče (jméno, heslo, kód). Hesla se ukládají jen jako hash se solí (PBKDF2), stránka je neukazuje a soubory s daty mají práva jen pro tvůj účet.
- **Správa řidičů přes server:** stránka je skrytá na **náhodné tajné adrese** (vypíše se při startu do konzole, uložená v `data/admin_path.txt`, otevře ji **F9**).
  Obsahuje jen jméno, heslo a číslo řidiče. Ev. číslo vozu při přihlášení může být libovolné (až 8 číslic). Data: `data/users.json`, protokol `data/log.csv`.
- **Zastávky na znamení** (oranžově vyplněné kolečko na panelu) se berou z trvalého seznamu (viz níže).
- **▲** přepíná režim: **červená = automat (výchozí), zelená = ruční režim**.
- Navíc: Menu → 2. strana → **Statistika směny** (nástupy, spoje, průměrná odchylka…), náhodné zprávy z dispečinku, simulace cestujících.
- Displej APEXu se vykresluje ve dvojnásobném rozlišení a plynule škáluje na velikost okna.
- `prehled_sluzeb.pdf`: rejstřík linek (klikací) a pro každou službu tabulka spojů – odjezd, odkud, kam, příjezd.

## Hledání spojů a služeb (`/sluzby`, klávesa F6)
Samostatná stránka: vyberete **zastávku**, **čas** a typ JŘ → ukáže nejbližší odjezdy z této zastávky (volitelně jen jedna linka nebo celý den)
a u každého **číslo služby, ve které ten spoj jede** (+ který je to spoj ve službě). Tlačítko „Zadat do APEXu“ službu rovnou načte (po přihlášení).

## Trvalá data mezi verzemi
Řidiči a hesla, zastávky na znamení, tajná adresa správy a protokol se ukládají **mimo složku programu**: `%APPDATA%\apex-sim` (Windows) nebo `~/.apex-sim`.
Při výměně verze (rozbalení nového zipu) se tak nic neztratí; cesta se vypíše při startu. Jinou složku lze nastavit proměnnou `APEX_SIM_HOME`.
Pokud máte starší verzi s `data/users.json`, soubor se při prvním spuštění sám převezme.

## Zastávky na znamení pro všechny linky
GTFS informaci o zastávkách na znamení neobsahuje. Označíte je na stránce pro správce (tajná adresa `…/znameni`, klávesa **F10**, vyžaduje heslo správce):
hledání, filtr podle linky, tlačítka „označit všechny zobrazené“. Označení platí pro všechny linky a směry a ukládá se trvale.

### Import zastávek na znamení z PDF jízdních řádů DPMLJ
V PDF jízdních řádech je před zastávkou na znamení malé „x“. Stáhněte PDF do jedné složky a spusťte `python tools/import_znameni.py SLOŽKA` (`--dry` jen vypíše).


Seznam zastávek na znamení z jízdních řádů DPMLJ (značka „x“, `data/znameni_dpmlj.json`) se při prvním spuštění přidá do vašeho trvalého seznamu; dál se upravuje na stránce zastávek na znamení (jen správce). Konečná zastávka na znamení nikdy není.

## X2 / X3 (výluka tramvají 2 a 3)
Na panelu a v APEXu se zobrazují jako **902 / 903**. Na konečné Fügnerova se hlásí „Přestup na tramvaj“ (X2, X3) a u tramvají 2, 3 „Přestup na NAD“. Po dojetí náhradní dopravy přepne APEX na **MANIPULAČNÍ JÍZDU** (příští zastávka Vozovna, hlášení Vozovna), panel ukáže cíl Vozovna. Bez zadané služby ukazuje panel cíl „Manipulační jízda“.

## Credity
Autor: **fifo1280**. Neoficiální fanouškovský projekt bez vazby na DPMLJ ani APEX; jízdní řády DPMLJ (GTFS), hlášení z nahrávek DPMLJ. Zobrazí se i v APEXu: Menu → Další → Verze prog. a dat.

## Budík
Minutu před odjezdem z první zastávky každého spoje zazvoní budík: APEX ukáže malé okno s barevným budíkem a nápisem „Odjezd ze zastávky“ a řidič ho potvrdí klepnutím (nebo klávesou). Vlastní budík (Menu → Budík) zobrazí jen „BUDÍK“. Na informačním panelu se zvonění neukazuje.

## Manipulační jízdy X2 / X3
Po dojetí na Fügnerovu následuje manipulační jízda do Vozovny (APEX: cíl MANIPULAČNÍ JÍZDA, příští zastávka Vozovna; panel: VOZOVNA), po příjezdu zpět na Fügnerovu (panel FÜGNEROVA) a potom další spoj.


## Instalace jedním kliknutím

- **Windows:** dvojklik na `APEX-Instalator-Windows.bat` (nainstaluje Python 3.12 jen pro vašeho uživatele, knihovny, ikonu na plochu a spustí program; potřebuje internet).
- **macOS:** dvojklik na `APEX-Instalator-macOS.command` (pravý klik → Otevřít, pokud ho macOS blokuje; stáhne Python z python.org, zeptá se na heslo správce, vytvoří aplikaci „APEX simulátor“ ve složce `~/Applications` a na ploše).

Program se kopíruje do `%LOCALAPPDATA%\APEX-Simulator` (Windows), resp. `~/APEX-Simulator` (macOS); řidiči a protokol zůstávají mimo něj, takže přeinstalace o nic nepřijde.

## macOS

**Nejrychleji (bez sestavování):** dvojklik na `mac/Spustit-na-macOS.command` – poprvé si samo vytvoří prostředí a nainstaluje závislosti (potřebuje Python 3). Pokud macOS soubor zablokuje: pravý klik → Otevřít, případně v Terminálu `chmod +x mac/*.command`.

**Samostatná aplikace APEX.app / APEX-macOS.dmg:** na Macu spusťte `bash mac/build_mac.sh` (vytvoří `dist/APEX.app` a `dist/APEX-macOS.dmg`). Bez Macu lze použít GitHub Actions (`.github/workflows/build-macos.yml`, sestaví Apple Silicon i Intel). Aplikace není podepsaná Apple certifikátem: při prvním spuštění pravý klik → Otevřít, nebo `xattr -dr com.apple.quarantine /Applications/APEX.app`.

Trvalá data (řidiči, hesla, protokol, PDF přehled) jsou v `~/Library/Application Support/apex-sim`.

Zkratky na MacBooku (F-klávesy vyžadují fn): **⌘P** panel · **⌘S** hledání spojů · **⌘Z** zastávky na znamení · **⌘A** správa řidičů · **⌘D** PDF přehled · **⌘F** celá obrazovka · **⌘[ / ⌘]** zdržení −/+30 s · **⌘Q** konec.


## Služební texty

Menu → 2. strana → **Služební text**: zadejte **linku** a/nebo **kód cíle** (nepovinné; Ent přepíná pole a potvrzuje). Kód je číslo zastávky (stop_code z GTFS, např. `106` = Kunratice Mšenská) nebo zvláštní text: `901` Čertovská jízda, `902` Mikulášská jízda, `903` Manipulační jízda, `904` Služební jízda, `905` Autoškola, `906` DPMLJ, `907` Vánoční jízda, `908` Zvláštní jízda, `909` Mimo provoz, `910` Nenastupovat, `911` Jízda do vozovny, `912` Zkušební jízda, `913` Vůz jede do garáží, `914` Vůz jede do vozovny, `915`–`932` další, `933` Smluvní doprava, `934`–`945` další (celý seznam je v PDF). Zadání služebního textu zruší aktuální službu (nepojede se podle jízdního řádu). Na panelu se objeví kód a cíl (např. zadáte-li jen kód `106`: „106 · KUNRATICE MŠENSKÁ“; u zvláštních textů pak číslo textu, např. „903 · MANIPULAČNÍ JÍZDA“), na APEXu se cíl ukáže v poli Cílová zastávka. Obě pole prázdná + Ent = zrušit; text se zruší i zadáním služby nebo odhlášením. PDF se všemi kódy: klávesa **F8**, uloží se do složky s trvalými daty jako `sluzebni_texty.pdf`.


## Venkovní panel
- Výběr panelu otevře v prohlížeči: oba vnitřní panely (šedý a zelený podle reálného APEXu). Přímé adresy: `/panel` (vnitřní panel 1, šedý), `/panel2` (vnitřní panel 2, zelený; `/venkovni` zůstává jako alias).
- Venkovní panel je živě vykreslený (ne hotové obrázky) – ukazuje linku, příští zastávku, řadu dalších zastávek se šipkou k cíli a konečnou stanici podle aktuální jízdy. Panely se otevírají každý na samostatné kartě.
- **F5** otevře v palubáku „Nastavení času simulace“ (hod, min, sek). Po **Ent** se čas přetočí na zadaný a aktivní služba se zařadí podle nového času.


## Ovládání z telefonu / tabletu (F9, ⌘R na Macu)
F9 zobrazí dva QR kódy: **APEX** (`/apex` – živý displej, dotyk i klávesnice se přenáší do simulátoru) a **Panely** (`/telefon` – APEX, vnitřní panel 1 a 2). Zařízení musí být ve stejné Wi-Fi. V rohu každé stránky je tlačítko ⛶ (celá obrazovka bez lišty prohlížeče; na iPhonu přes Sdílet → Přidat na plochu). Správa řidičů a zastávky na znamení zůstávají dostupné jen z tohoto počítače. Pokud se stránka z telefonu neotevře, povol program ve firewallu.
