# Pagina pubblica dei numeri (docs/index.html, servita da GitHub Pages): rigenerata a ogni raccolta dai file di dati/.
import csv
import datetime as dt
import glob
import json
import os
import re

from analisi import google, sito, social
from raccolta.comune import leggi_json

INIZIO = dt.date(2026, 11, 22)  # primo giorno di Search Console
MODELLO = os.path.join(os.path.dirname(__file__), "cruscotto.html")
TIPI = {"FEED": "post", "CAROUSEL_ALBUM": "carosello", "REELS": "reel"}
SITO_SOCIAL = "https://arriva-to.it/social/"
TIPI_CODA = {"feed": "post", "carousel": "carosello", "reel": "reel"}
IMMAGINE = re.compile(r"^img/[A-Za-z0-9._-]+\.(jpg|jpeg|png)$")


def _dalla_coda(coda):
    """Per ogni post della coda: la miniatura (sul nostro sito, non su Instagram: quei link scadono) e il titolo."""
    out = {}
    for p in coda or []:
        if not isinstance(p, dict) or not isinstance(p.get("id"), str):
            continue
        img = p.get("cover") or p.get("image") or (p.get("images") or [None])[0]
        prima = str(p.get("caption") or "").strip().split("\n")[0]
        out[p["id"]] = {"immagine": SITO_SOCIAL + img if isinstance(img, str) and IMMAGINE.match(img) else None,
                        "titolo": _titolo(prima)}
        if p.get("type") in TIPI_CODA:  # Instagram chiama FEED anche i caroselli: la coda sa cos'erano
            out[p["id"]]["tipo"] = TIPI_CODA[p["type"]]
    return out


def _titolo(riga, n=70):
    """La prima frase della didascalia, accorciata a parola intera."""
    riga = re.split(r"(?<=[.!?])\s", riga, maxsplit=1)[0].rstrip(".")
    if len(riga) <= n:
        return riga
    return riga[:n].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def _giorni(fino_a):
    n = (fino_a - INIZIO).days + 1
    return [INIZIO + dt.timedelta(days=i) for i in range(max(n, 0))]


def _post(cartella, coda=None):
    extra = _dalla_coda(coda)
    out = []
    for p in social.carica(cartella):
        if p.get("tipo") == "STORY" or not p.get("misure"):
            continue
        giorno = max(p["misure"])
        m = p["misure"][giorno]
        out.append({"post": p.get("coda") or p["media_id"], "pubblicato": p["giorno"].isoformat(),
                    "tipo": TIPI.get(p.get("tipo"), "post"), "copertura": m.get("reach"),
                    "visualizzazioni": m.get("views"), "salvati": m.get("saved"), "condivisioni": m.get("shares"),
                    "misurato_il": giorno, "link": p.get("permalink"),
                    **extra.get(p.get("coda"), {"immagine": None, "titolo": None})})
    return sorted(out, key=lambda r: r["pubblicato"])


def _pos(v):
    return round(v, 1) if v is not None else None


def _app_store(cartella, giorni):
    """Download nuovi per fonte; download e visite alla scheda per campagna (cioè per sezione del sito)."""
    fonti, campagne = {}, {}
    for g in giorni:
        dl = leggi_json(os.path.join(cartella, "download", f"{g.isoformat()}.json"))
        for r in (dl or {}).get("righe", []):
            if r.get("Download Type") == "First-time Download":
                fonti[r.get("Source Type") or "n.d."] = fonti.get(r.get("Source Type") or "n.d.", 0) + r["conteggi"]
        for sotto, campo, filtro in (("download-campagne", "download", ("Download Type", "First-time Download")),
                                     ("scheda-campagne", "viste", ("Event", "Page view"))):
            f = leggi_json(os.path.join(cartella, sotto, f"{g.isoformat()}.json"))
            for r in (f or {}).get("righe", []):
                if r.get(filtro[0]) == filtro[1] and r.get("Campaign"):
                    c = campagne.setdefault(r["Campaign"], {"campagna": r["Campaign"], "download": 0, "viste": 0})
                    c[campo] += r["conteggi"]
    return {"fonti": [{"fonte": k, "download": v} for k, v in sorted(fonti.items(), key=lambda kv: (-kv[1], kv[0]))],
            "campagne": sorted(campagne.values(), key=lambda c: (-c["download"], -c["viste"], c["campagna"]))}


def _cpc(spesa, clic):
    return round(spesa / clic, 2) if clic else None


def _nome_campagna(n):
    """Nomi automatici di Meta resi leggibili: «[01/12/2026] Promozione di www.fb.com/615…» → «Promozione della Pagina Facebook»."""
    n = re.sub(r"^\[\d{2}/\d{2}/\d{4}\]\s*", "", n or "").strip()
    n = re.sub(r"^Promozione di (www\.)?fb\.com/\d+$", "Promozione della Pagina Facebook", n)
    return n or "Senza nome"


def _inserzioni(cartella, giorni):
    """Inserzioni Meta: totali per campagna e i 7 giorni fino all'ultimo con dati, con il costo per clic."""
    # Tutti i giorni salvati, anche prima dell'inizio della pagina: le inserzioni possono essere più vecchie.
    fino = giorni[-1].isoformat() if giorni else ""
    file = [f for f in (leggi_json(p) for p in sorted(glob.glob(os.path.join(cartella, "????-??-??.json"))))
            if f and f.get("righe") and f["data"] <= fino]
    camp, valuta = {}, ""
    for f in file:
        valuta = f.get("valuta") or valuta
        for r in f["righe"]:
            nome = _nome_campagna(r["campagna"])
            c = camp.setdefault(nome, {"campagna": nome, "spesa": 0.0, "impressioni": 0, "clic": 0,
                                                "clic_link": 0, "dal": f["data"], "al": f["data"]})
            for k in ("spesa", "impressioni", "clic", "clic_link"):
                c[k] += r.get(k, 0)
            c["al"] = f["data"]
    campagne = []
    for c in camp.values():
        c["spesa"] = round(c["spesa"], 2)
        campagne.append({**c, "cpc": _cpc(c["spesa"], c["clic"])})
    sette = None
    if file:
        ultimo = dt.date.fromisoformat(file[-1]["data"])
        dentro = [f for f in file if dt.date.fromisoformat(f["data"]) > ultimo - dt.timedelta(days=7)]
        spesa = round(sum(r["spesa"] for f in dentro for r in f["righe"]), 2)
        clic = sum(r["clic"] for f in dentro for r in f["righe"])
        sette = {"dal": dentro[0]["data"], "al": dentro[-1]["data"], "spesa": spesa, "clic": clic,
                 "impressioni": sum(r["impressioni"] for f in dentro for r in f["righe"]), "cpc": _cpc(spesa, clic)}
    return {"valuta": valuta, "sette": sette,
            "campagne": sorted(campagne, key=lambda c: (-c["spesa"], c["campagna"]))}


def dati(radice_dati, oggi, coda=None):
    giorni = _giorni(oggi - dt.timedelta(days=1))
    try:
        with open(os.path.join(radice_dati, "conteggi.csv"), encoding="utf-8") as f:
            conteggi = list(csv.DictReader(f))
    except FileNotFoundError:  # prima raccolta non ancora fatta
        conteggi = []
    sc = os.path.join(radice_dati, "search-console")
    pagine = sorted(google.per_pagina(sc, giorni).items(), key=lambda kv: (-kv[1]["impressioni"], kv[0]))
    ricerche = sorted(google.per_query(sc, giorni).items(), key=lambda kv: (-kv[1]["impressioni"], kv[0]))
    prov = sorted(sito.per_provenienza(os.path.join(radice_dati, "cloudflare"), giorni).items(), key=lambda kv: (-kv[1], kv[0]))
    ai = sorted(sito.per_assistente(os.path.join(radice_dati, "cloudflare"), giorni).items(), key=lambda kv: (-kv[1], kv[0]))
    return {
        "giorni": conteggi,
        "post": _post(os.path.join(radice_dati, "instagram"), coda),
        "prov": [{"provenienza": k, "visite": v} for k, v in prov],
        "ai": [{"assistente": k, "visite": v} for k, v in ai],
        "app": _app_store(os.path.join(radice_dati, "app-store"), giorni),
        "ads": _inserzioni(os.path.join(radice_dati, "inserzioni"), giorni),
        "pag": [{"pagina": k, "impressioni": v["impressioni"], "clic": v["clic"], "posizione_media": _pos(v["posizione"])}
                for k, v in pagine[:30]],
        "ricerche": [{"ricerca": k, "impressioni": v["impressioni"], "clic": v["clic"], "posizione_media": _pos(v["posizione"]),
                      "pagina": v["pagina"]} for k, v in ricerche[:40]],
        "aggiornato": oggi.isoformat(),
    }


def scrivi(radice_dati, percorso, oggi, coda=None):
    """Scrive la pagina; True se il contenuto è cambiato."""
    with open(MODELLO, encoding="utf-8") as f:
        modello = f.read()
    # "</" spezzato: nessun testo raccolto può chiudere lo <script> della pagina.
    blocco = "const D = " + json.dumps(dati(radice_dati, oggi, coda), ensure_ascii=False).replace("</", "<\\/") + ";"
    testo = modello.replace("/*DATI*/", blocco)
    if os.path.exists(percorso):
        with open(percorso, encoding="utf-8") as f:
            if f.read() == testo:
                return False
    os.makedirs(os.path.dirname(percorso) or ".", exist_ok=True)
    with open(percorso, "w", encoding="utf-8") as f:
        f.write(testo)
    return True
