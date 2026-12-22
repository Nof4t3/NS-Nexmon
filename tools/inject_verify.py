#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
inject_verify.py — vérification ON-CARD de l'injection 802.11
(port nexmon maison pour la BCM4356 A3 Cypress, firmware 7.35.252.108).

Principe
--------
La puce ne capture PAS sa propre TX, mais elle capture très bien la RÉPONSE d'un AP.
On injecte donc une trame de management qui *déclenche une réponse*, puis on capture
cette réponse sur la carte elle-même — le round-trip prouve l'injection **sans
sniffer tiers**.

  - type=auth  (recommandé) : Authentication request open-system → l'AP renvoie une
    Authentication response adressée au MAC usurpé. L'injection brute préserve addr2,
    donc DA(réponse) == notre SA usurpé. Succès si status=0.
  - type=deauth : deauth broadcast usurpant l'AP (pas de réponse à capturer ; sert à
    tester l'effet sur un client — observable seulement s'il y a un client associé).
  - type=probe : probe-req dirigée. ATTENTION : le firmware route la probe-req injectée
    via le chemin de SCAN natif (addr2 réécrit au MAC matériel), donc la probe-resp
    revient vers le MAC réel, pas vers le SA usurpé — inadaptée à la preuve d'injection.

La capture se fait en BRUT (pas de libnexmon en LD_PRELOAD : il remet le monitor à 0
en se fermant). En monitor nexmon, les trames arrivent dès l'octet 0 = en-tête 802.11
(pas de radiotap côté RX).

Usage (root, monitor déjà actif sur le bon canal) :
  sudo ./inject_verify.py --bssid AA:BB:CC:DD:EE:FF --type auth
  sudo ./inject_verify.py --bssid AA:BB:CC:DD:EE:FF --type auth --sa de:ad:be:ef:ca:fe \
                          --iface wlp1s0 --chan 1 --dur 8

⚠️  À n'utiliser QUE contre un AP / un réseau que vous contrôlez.
"""
import argparse, base64, os, struct, subprocess, sys, tempfile, time

NEX_INJECT = "s408"  # ioctl NEX_INJECT_FRAME


def mac(s):
    b = bytes.fromhex(s.replace(":", "").replace("-", ""))
    if len(b) != 6:
        raise argparse.ArgumentTypeError("MAC invalide: %r" % s)
    return b


def radiotap(rate=0x02):  # rate en unités de 500 kb/s → 0x02 = 1 Mb/s
    return struct.pack("<BBHI", 0, 0, 9, 0x00000004) + bytes([rate])


def mgmt_hdr(subtype, a1, a2, a3):
    fc = (subtype << 4) & 0xF0  # type 0 (management), flags 0
    return bytes([fc, 0, 0, 0]) + a1 + a2 + a3 + b"\x00\x00"


def frame_auth(bssid, sa):
    # Authentication : algo=0 (open), seq=1, status=0
    return mgmt_hdr(0xB, bssid, sa, bssid) + struct.pack("<HHH", 0, 1, 0)


def frame_deauth(bssid, sa, da, reason=7):
    return mgmt_hdr(0xC, da, sa, bssid) + struct.pack("<H", reason)


def frame_probe(bssid, sa, ssid):
    return (mgmt_hdr(0x4, bssid, sa, bssid)
            + b"\x00" + bytes([len(ssid)]) + ssid        # SSID
            + b"\x01\x04\x02\x04\x0b\x16")               # supported rates


def inject_record(frame):
    # struct inject_frame : u16 len(=4+trame), u8 pad, u8 type(1=radiotap fourni), data[], 4 x 0
    return struct.pack("<HBB", 4 + len(frame), 0, 1) + frame + b"\x00\x00\x00\x00"


def send(iface, rec):
    b64 = base64.b64encode(rec).decode()
    subprocess.run(["nexutil", "-I", iface, "-" + NEX_INJECT, "-l", str(len(rec)),
                    "-b", "-v", b64], capture_output=True)


def iter_pcap(path):
    with open(path, "rb") as f:
        gh = f.read(24)
        if len(gh) < 24:
            return
        le = struct.unpack("<I", gh[:4])[0] in (0xA1B2C3D4, 0xA1B23C4D)
        endf = "<" if le else ">"
        while True:
            rh = f.read(16)
            if len(rh) < 16:
                break
            _, _, caplen, _ = struct.unpack(endf + "IIII", rh)
            data = f.read(caplen)
            if len(data) >= 10:
                yield data


def fmt(b):
    return ":".join("%02x" % x for x in b)


def monitor_on(iface):
    out = subprocess.run(["nexutil", "-m"], capture_output=True, text=True).stdout
    return "monitor: 2" in out


def main():
    ap = argparse.ArgumentParser(description="Vérification on-card de l'injection 802.11")
    ap.add_argument("--bssid", type=mac, required=True, help="BSSID de l'AP cible (le vôtre)")
    ap.add_argument("--sa", type=mac, default=mac("de:ad:be:ef:ca:fe"), help="MAC source usurpé")
    ap.add_argument("--da", type=mac, default=mac("ff:ff:ff:ff:ff:ff"), help="DA (deauth)")
    ap.add_argument("--type", choices=["auth", "deauth", "probe"], default="auth")
    ap.add_argument("--ssid", default="", help="SSID (probe dirigée)")
    ap.add_argument("--iface", default="wlp1s0")
    ap.add_argument("--chan", type=int, default=0, help="forcer le canal (sinon canal courant)")
    ap.add_argument("--dur", type=float, default=8.0, help="durée d'injection (s)")
    ap.add_argument("--gap", type=float, default=0.03, help="pause entre trames (s)")
    args = ap.parse_args()

    if os.geteuid() != 0:
        sys.exit("Doit être lancé en root (sudo).")
    if not monitor_on(args.iface):
        sys.exit("Monitor inactif. Lancez d'abord :  sudo nsdeck-monitor on <canal>")
    if args.chan:
        subprocess.run(["nexutil", "-k", str(args.chan)], capture_output=True)

    if args.type == "auth":
        frame = frame_auth(args.bssid, args.sa)
    elif args.type == "deauth":
        frame = frame_deauth(args.bssid, args.sa, args.da)
    else:
        frame = frame_probe(args.bssid, args.sa, args.ssid.encode())
    rec = inject_record(radiotap() + frame)

    pcap = tempfile.NamedTemporaryFile(prefix="injverify_", suffix=".pcap", delete=False).name
    td = subprocess.Popen(["tcpdump", "-i", args.iface, "-nn", "-s0", "-w", pcap],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1.0)
    print("[*] injection %s vers %s (SA %s) pendant %.0fs..."
          % (args.type, fmt(args.bssid), fmt(args.sa), args.dur), flush=True)
    t0 = time.time(); n = 0
    while time.time() - t0 < args.dur:
        send(args.iface, rec); n += 1
        time.sleep(args.gap)
    time.sleep(1.5)
    td.terminate(); td.wait()
    print("[*] %d trames injectées." % n)

    # Analyse de la réponse
    if args.type == "auth":
        ok = 0
        for d in iter_pcap(pcap):
            if d[0] == 0xB0 and d[4:10] == args.sa and len(d) >= 30:
                algo, seq, status = struct.unpack("<HHH", d[24:30])
                if seq == 2:
                    ok += 1
                    if ok == 1:
                        print("    auth-resp: algo=%d seq=%d status=%d (%s) SA=%s"
                              % (algo, seq, status, "SUCCES" if status == 0 else "refus",
                                 fmt(d[10:16])))
        verdict = "✅ INJECTION PROUVÉE" if ok else "❌ aucune réponse"
        print("[=] %d Authentication response(s) vers notre SA — %s" % (ok, verdict))
        rc = 0 if ok else 1
    else:
        # deauth/probe : pas de preuve par round-trip ici
        print("[=] %s injectée(s). Vérif de l'effet/TX : client associé ou sniffer tiers requis." % args.type)
        rc = 0
    try:
        os.unlink(pcap)
    except OSError:
        pass
    sys.exit(rc)


if __name__ == "__main__":
    main()
