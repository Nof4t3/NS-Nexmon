```
 ███╗   ██╗███████╗██╗  ██╗███╗   ███╗ ██████╗ ███╗   ██╗
 ████╗  ██║██╔════╝╚██╗██╔╝████╗ ████║██╔═══██╗████╗  ██║
 ██╔██╗ ██║█████╗   ╚███╔╝ ██╔████╔██║██║   ██║██╔██╗ ██║
 ██║╚██╗██║██╔══╝   ██╔██╗ ██║╚██╔╝██║██║   ██║██║╚██╗██║
 ██║ ╚████║███████╗██╔╝ ██╗██║ ╚═╝ ██║╚██████╔╝██║ ╚████║
 ╚═╝  ╚═══╝╚══════╝╚═╝  ╚═╝╚═╝     ╚═╝ ╚═════╝ ╚═╝  ╚═══╝
   monitor mode + frame injection
   Nintendo Switch V1 · Broadcom/Cypress BCM4356 · fw 7.35.252.108

        ╓────────────────────────────────────────────────╖
        ║        .  .                                     ║
        ║      _|__|_      in homage to the               ║
        ║     (  ..  )     CHAOS  COMPUTER  CLUB          ║
        ║      )    (                                     ║
        ║     (______)   »Öffentliche Daten nützen,       ║
        ║    ==[ CCC ]==    private Daten schützen.«       ║
        ╙────────────────────────────────────────────────╜
   Not affiliated with, nor endorsed by, the CCC — a tip of the hat only.
```

> **EN** · [English](#english) — **DE** · [Deutsch](#deutsch) — **FR** · [Français](#français)

---

## English

### What this is
A community **nexmon port** that unlocks **monitor mode *and* raw 802.11 frame
injection** on the **internal** Wi‑Fi chip (Broadcom/Cypress **BCM4356** A3,
`brcmfmac` FullMAC, PCIe) of a **Nintendo Switch V1** motherboard running L4T
Ubuntu — targeting the firmware actually loaded there, **`brcmfmac4356A3-pcie.bin`
v7.35.252.108** (the chip is Cypress‑provisioned, so the upstream brcm 7.35.101.5
image does **not** boot).

### Status — both proven on real hardware ✅
- **Capture**: `tcpdump` / `airodump-ng` decode real 802.11 frames in monitor mode.
- **Injection**: radiation **confirmed by an external sniffer** — 373 injected probe
  requests captured by another device at 1 Mb/s on channel 1, with valid FCS.

### Requirements
- The Switch board under L4T (aarch64, kernel 4.9.140‑l4t), `brcmfmac` FullMAC.
- A wired path (USB dock Ethernet) to drive it — swapping the firmware drops Wi‑Fi.
- The [nexmon](https://github.com/seemoo-lab/nexmon) build tree.

### Build
Drop `patch/` into nexmon as `patches/bcm4356/7_35_252_108/nexmon/`, add the
firmware definitions and the `wrapper.c` address entries, then `make`. Full steps and
the reverse‑engineered addresses are in [`patch/PORT-NOTES.md`](patch/PORT-NOTES.md).
Key findings: `wlc_sendctl = 0x19528C`; **`active_queue = 0x5D0`** (Cypress offset — the
`0x5C0` STA offset reads NULL and nothing radiates).

### Use
```bash
sudo ./tools/nsdeck-monitor on 1        # nexmon fw + monitor mode on channel 1
sudo tcpdump -i wlp1s0 -e               # raw 802.11 (no radiotap)
sudo python3 ./tools/inject.py 30       # inject probe requests for 30 s
sudo ./tools/nsdeck-monitor off         # restore stock fw, reconnect Wi‑Fi
```
Injection goes through the firmware ioctl **`NEX_INJECT_FRAME` (408)** driven by
`nexutil` (netlink) — **not** the netdev path (the driver treats that as Ethernet).

> ⚠️ **This chip does not capture its own TX** in monitor mode. Verify injection with a
> **third‑party sniffer** (another card in monitor, the Mac's Wireless Diagnostics on the
> right channel, a phone). An AP that stays silent means RF range — not a broken injector.
> Even without a third‑party sniffer, injection can be verified **on the board alone** via an
> auth round‑trip (`tools/inject_verify.py`) — see [`docs/injection-nexmon.md`](docs/injection-nexmon.md).

### Ethics & license
For **authorized** security research, education and interoperability on **your own**
hardware and networks only. Derived from **nexmon** — same license (see `LICENSE`).
Ship the **patch sources**, not the proprietary firmware binary.

---

## Deutsch

### Worum es geht
Ein Community‑**nexmon‑Port**, der **Monitor‑Modus *und* rohe 802.11‑Frame‑Injection**
auf dem **internen** WLAN‑Chip (Broadcom/Cypress **BCM4356** A3, `brcmfmac` FullMAC,
PCIe) eines **Nintendo‑Switch‑V1**‑Mainboards unter L4T Ubuntu freischaltet — für die
dort tatsächlich geladene Firmware **`brcmfmac4356A3-pcie.bin` v7.35.252.108** (der Chip
ist Cypress‑provisioniert, daher bootet das Upstream‑brcm‑Image 7.35.101.5 **nicht**).

### Status — beides auf echter Hardware nachgewiesen ✅
- **Mitschnitt**: `tcpdump` / `airodump-ng` dekodieren echte 802.11‑Frames im Monitor‑Modus.
- **Injection**: Abstrahlung **durch einen externen Sniffer bestätigt** — 373 injizierte
  Probe‑Requests von einem anderen Gerät mit 1 Mb/s auf Kanal 1 empfangen, FCS gültig.

### Voraussetzungen
- Das Switch‑Board unter L4T (aarch64, Kernel 4.9.140‑l4t), `brcmfmac` FullMAC.
- Ein kabelgebundener Zugang (USB‑Dock‑Ethernet) zur Steuerung — der Firmware‑Tausch
  trennt das WLAN.
- Der [nexmon](https://github.com/seemoo-lab/nexmon)‑Build‑Baum.

### Bauen
`patch/` als `patches/bcm4356/7_35_252_108/nexmon/` in nexmon ablegen, die
Firmware‑Definitionen und die `wrapper.c`‑Adresseinträge ergänzen, dann `make`. Alle
Schritte und die reverse‑engineerten Adressen stehen in
[`patch/PORT-NOTES.md`](patch/PORT-NOTES.md). Kernbefund: `wlc_sendctl = 0x19528C`;
**`active_queue = 0x5D0`** (Cypress‑Offset — der STA‑Offset `0x5C0` liefert NULL, dann
strahlt nichts ab).

### Benutzung
```bash
sudo ./tools/nsdeck-monitor on 1        # nexmon-Firmware + Monitor-Modus, Kanal 1
sudo tcpdump -i wlp1s0 -e               # rohes 802.11 (kein radiotap)
sudo python3 ./tools/inject.py 30       # 30 s lang Probe-Requests injizieren
sudo ./tools/nsdeck-monitor off         # Stock-Firmware zurück, WLAN neu verbinden
```
Die Injection läuft über den Firmware‑ioctl **`NEX_INJECT_FRAME` (408)**, gesteuert per
`nexutil` (netlink) — **nicht** über den netdev‑Pfad (den behandelt der Treiber als Ethernet).

> ⚠️ **Dieser Chip fängt sein eigenes TX nicht ein** im Monitor‑Modus. Injection mit einem
> **Fremd‑Sniffer** prüfen (weitere Karte im Monitor, macOS Wireless Diagnostics auf dem
> richtigen Kanal, ein Smartphone). Ein stummer AP = RF‑Reichweite, kein Defekt.
> Auch ohne Fremd‑Sniffer lässt sich Injection **allein auf dem Board** per Auth‑Round‑Trip
> prüfen (`tools/inject_verify.py`) — siehe [`docs/injection-nexmon.md`](docs/injection-nexmon.md).

### Ethik & Lizenz
Nur für **autorisierte** Sicherheitsforschung, Lehre und Interoperabilität an **eigener**
Hardware und in **eigenen** Netzen. Abgeleitet von **nexmon** — gleiche Lizenz (siehe
`LICENSE`). Verbreite die **Patch‑Quellen**, nicht das proprietäre Firmware‑Binary.

---

## Français

### De quoi il s'agit
Un **port nexmon** communautaire qui débloque le **mode moniteur *et* l'injection de
trames 802.11 brutes** sur la puce Wi‑Fi **interne** (Broadcom/Cypress **BCM4356** A3,
`brcmfmac` FullMAC, PCIe) d'une carte mère de **Nintendo Switch V1** sous L4T Ubuntu —
pour le firmware réellement chargé, **`brcmfmac4356A3-pcie.bin` v7.35.252.108** (la puce
est provisionnée Cypress, donc l'image amont brcm 7.35.101.5 ne **boote pas**).

### État — les deux prouvés sur matériel réel ✅
- **Capture** : `tcpdump` / `airodump-ng` décodent de vraies trames 802.11 en moniteur.
- **Injection** : radiation **confirmée par un sniffer externe** — 373 probe‑requests
  injectées reçues par un autre appareil à 1 Mb/s sur le canal 1, FCS valide.

### Prérequis
- La carte Switch sous L4T (aarch64, noyau 4.9.140‑l4t), `brcmfmac` FullMAC.
- Un accès filaire (Ethernet du dock USB) pour la piloter — changer le firmware coupe le Wi‑Fi.
- L'arbre de build [nexmon](https://github.com/seemoo-lab/nexmon).

### Build
Placer `patch/` dans nexmon en `patches/bcm4356/7_35_252_108/nexmon/`, ajouter les
définitions firmware et les entrées d'adresses de `wrapper.c`, puis `make`. Toutes les
étapes et les adresses reverse‑engineerées sont dans
[`patch/PORT-NOTES.md`](patch/PORT-NOTES.md). Découvertes clés : `wlc_sendctl = 0x19528C` ;
**`active_queue = 0x5D0`** (offset Cypress — l'offset STA `0x5C0` lit NULL et rien ne radie).

### Utilisation
```bash
sudo ./tools/nsdeck-monitor on 1        # firmware nexmon + mode moniteur, canal 1
sudo tcpdump -i wlp1s0 -e               # 802.11 brut (sans radiotap)
sudo python3 ./tools/inject.py 30       # injecte des probe-requests pendant 30 s
sudo ./tools/nsdeck-monitor off         # restaure le firmware stock, reconnecte le Wi‑Fi
```
L'injection passe par l'ioctl firmware **`NEX_INJECT_FRAME` (408)** piloté par `nexutil`
(netlink) — **pas** par le chemin netdev (que le pilote traite comme de l'Ethernet).

> ⚠️ **Cette puce ne capture pas son propre TX** en moniteur. Vérifier l'injection avec un
> **sniffer tiers** (autre carte en moniteur, Diagnostic sans fil du Mac sur le bon canal,
> un téléphone). Un AP muet = portée RF, pas un défaut d'injection.
> Même sans sniffer tiers, l'injection se vérifie **sur la carte seule** par un round‑trip
> d'auth (`tools/inject_verify.py`) — voir [`docs/injection-nexmon.md`](docs/injection-nexmon.md).

### Éthique & licence
Uniquement pour la recherche en sécurité **autorisée**, l'enseignement et
l'interopérabilité sur **votre propre** matériel et **vos** réseaux. Dérivé de **nexmon** —
même licence (voir `LICENSE`). Diffuser les **sources du patch**, pas le binaire firmware
propriétaire.

---

<sub>Built with stubborn reverse‑engineering · Gebaut mit sturem Reverse‑Engineering ·
Bâti à coups de reverse‑engineering obstiné — 73s de/from/à la scène. ⚡</sub>
```
            .                                                   .
   .  *  .     *       keep the networks free, and curious.         *  .
       .    ⚡   ·   Netze frei und neugierig halten.  ⚡   .
   *        .   des réseaux libres et curieux.    .      *       .
```
