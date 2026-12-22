# Injection 802.11 sur la Switch (BCM4356 Cypress) — vérification & notes firmware

> Complément au [`README`](../README.md). L'injection est
> **prouvée** sur cette plateforme (port nexmon maison, firmware 7.35.252.108). Ce
> document décrit une **méthode de vérification sur la carte seule** (sans sniffer tiers)
> et consigne deux comportements du firmware découverts à l'occasion.

## Rappel du chemin d'injection

- ioctl `NEX_INJECT_FRAME` = **408**, pilotage via `nexutil -I <if> -s408 -l<len> -b -v<b64>`.
- `struct inject_frame` : `u16 len(=4+trame)`, `u8 pad`, `u8 type` (0 = 802.11 nu, radiotap
  factice ajouté par le fw ; 1 = la trame commence par un radiotap fourni), `data[]`, puis
  **4 octets nuls** de fin.
- Correctif clé : offset **`active_queue = 0x5D0`** (Cypress ; pas `0x5C0` de la variante
  STA — sinon file TX NULL, rien ne radie). Voir `re/porting-map.md`.

## Vérifier l'injection **sur la carte seule** (round-trip auth)

La puce **ne capture pas sa propre TX**, mais elle **capture la réponse d'un AP**. On
exploite ça : injecter une trame qui *déclenche une réponse*, puis capturer cette réponse.

Trame idéale = **Authentication request open-system** adressée à un AP qu'on contrôle :

1. On injecte une auth-req (`algo=0`, `seq=1`, `status=0`) avec un **SA usurpé**
   (ex. `de:ad:be:ef:ca:fe`), `addr1=addr3=<BSSID-TEST>`.
2. L'AP répond par une **Authentication response** (`seq=2`) **adressée au SA usurpé**
   (l'injection brute préserve `addr2`).
3. La carte capture cette réponse → **succès si `status=0` et `DA == notre SA`**.

Outil clé-en-main : [`../tools/inject_verify.py`](../tools/inject_verify.py)

```bash
sudo nsdeck-monitor on 1                       # monitor + canal
sudo ./tools/inject_verify.py --bssid <BSSID-TEST> --type auth --chan 1
# → "N Authentication response(s) vers notre SA — ✅ INJECTION PROUVÉE"
```

Résultat type (AP de test isolé, canal 1) : plusieurs centaines d'auth-responses
`algo=0 seq=2 status=0 (SUCCES)` adressées à `de:ad:be:ef:ca:fe`. L'AP **accepte** notre
authentification open-system usurpée → injection bidirectionnelle confirmée, **sans
sniffer externe**.

> ⚠️ N'injecter que contre un AP / un réseau que **vous contrôlez**.

## Deux comportements du firmware (découverts 2026‑12‑22)

### 1. La probe-req injectée est détournée vers le chemin de SCAN natif
Une **probe-req** (subtype 4) injectée voit son **`addr2` réécrit par le MAC matériel** de
la puce : les probe-responses reviennent vers le MAC réel, **pas** vers le SA usurpé. La
probe-req est donc **inadaptée** à la preuve d'injection par round-trip. En revanche
l'**auth** (subtype 11) et la **deauth** (subtype 12) partent en **brut**, SA usurpé
**préservé**. → préférer l'auth pour la vérification.

### 2. `libnexmon.so` remet le monitor à 0 en se fermant
Utilisé en `LD_PRELOAD` pour la capture, `libnexmon.so` **désactive le monitor** (`-m0`) à
sa fermeture → les captures suivantes retournent 0 paquet. Pour **capturer pendant
l'injection**, utiliser la **capture brute** (sans `libnexmon`) :

```bash
sudo tcpdump -i wlp1s0 -nn -s0 -w /tmp/cap.pcap
```

En monitor nexmon, les trames RX arrivent **dès l'octet 0 = en-tête 802.11** (pas de
radiotap côté réception) ; `tcpdump` les affiche à tort comme de l'« 802.3 » mais le
contenu est correct. Un parseur minimal (lecture directe du pcap, FC à l'octet 0, `addr1`
à l'offset 4, `addr2` à l'offset 10) suffit — c'est ce que fait `inject_verify.py`.

## Pilotage du canal (bugs corrigés 2026‑12‑22)

Deux défauts du pilotage canal/monitor, repérés en testant la deauth :

1. **`nsdeck-monitor on <ch>` ne réglait que le canal 1.** Le script utilisait
   `iw dev <if> set channel`, qui **échoue en silence** sur ce pilote FullMAC
   (brcmfmac) → le canal restait collé à 1. **Corrigé** : réglage via
   **`nexutil -I<if> -k<ch>`**, qui marche en **2.4 ET 5 GHz** (ex. `-k36` →
   chanspec `0xd024`, 5180 MHz), avec vérification du chanspec.
2. **`nexutil -k` avec certains canaux 5 GHz hauts (149‑161)** est mal interprété par
   ce build : chanspec **6 GHz** bidon (`0x6863`, « 6g85/160 ») **et le monitor retombe à
   0** → captures vides, injection qui traîne (~2 s/trame). Les canaux 5 GHz 20 MHz
   **36/40/44/48** passent bien ; `nsdeck-monitor` **avertit** si le chanspec obtenu est
   inattendu.

**Méthode canal fiable** (toute séquence de test) :

```bash
sudo nsdeck-monitor on 1      # monitor:2 garanti (canal 1)
sudo nexutil -k9              # déplacer vers le canal voulu (2.4 : 1-13 ; 5 GHz : 36/40/44/48)
nexutil -k                    # vérifier → "chanspec: 0x1009, 9"
```

Si le chanspec part en `*6g*`/`invalid`, relancer `nsdeck-monitor on 1` pour repartir d'un
état propre avant de re-régler le canal.

## Deauth — ✅ effet réel confirmé (2026‑12‑22)

Deauth injectée, **radiée correctement** (contrôle positif : auth round‑trip sur le même
canal répond) et **efficace** contre un client associé — à condition de viser le **bon
canal/bande**.

**Piège majeur — band‑steering.** L'AP expose le même SSID sur plusieurs BSSID (2.4 **et**
5 GHz). Un client bi‑bande peut être réellement sur le **5 GHz** alors qu'on le croit en
2.4 : la deauth sur le mauvais canal ne le touche pas. Nos premières tentatives
échouaient pour ça (client 5 GHz visé en 2.4), **pas** à cause d'une protection (RSN cap
`0x000c` : PMF absent).

**Méthode qui marche :**
1. **Localiser** le client — balayer 2.4 (1‑13) **et** 5 GHz (36/40/44/48) et noter le
   BSSID avec lequel il échange des data, et le canal (cf. le correctif canal plus haut).
2. Se mettre sur **ce** canal, puis **deauth** `DA=<client>` / `SA=<BSSID>` / reason 7
   (et l'inverse pour forcer la purge d'association côté AP).

**Résultats :**
- Client **IoT 2.4 GHz** (ESP) sur son canal : actif (≈12 trames data / 6 s) → **totalement
  muet** après deauth (0 trame sur 50 s). Déconnexion nette (reconnexion à backoff long).
- Client **bi‑bande** (objet Amazon) trouvé sur le **5 GHz** : deauth sur son canal réel →
  **reconnexion capturée** (AUTH + ASSOC‑REQ + ASSOC‑RESP ~0,3 s après le burst) **et**
  coupure visible sur l'appareil. Effet réel prouvé des deux côtés.

## Types de trames testés

| Type | Sous-type | Injection | Vérification on-card |
|---|---|---|---|
| Auth-req (open) | 11 | ✅ SA usurpé préservé | ✅ round-trip (auth-resp `status=0`) |
| Deauth | 12 | ✅ SA usurpé préservé | ✅ déconnexion + reconnexion capturée (viser le vrai canal/bande du client) |
| Probe-req | 4 | ⚠️ `addr2` réécrit (chemin scan) | — (réponses vers MAC réel) |

Pour un test **deauth** avec effet observable, il faut un **client associé** à l'AP cible :
la deauth broadcast (DA=`ff:ff:ff:ff:ff:ff`, SA=`<BSSID-TEST>`) le fait tomber, et on
capture ensuite ses trames de reconnexion (auth/assoc). Sur un AP sans client, la deauth
part bien mais n'a rien à faire tomber (la TX reste prouvée par le round-trip auth).
