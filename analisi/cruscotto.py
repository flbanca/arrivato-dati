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


def _facebook(cartella, coda=None):
    extra = _dalla_coda(coda)
    out = []
    for f in sorted(glob.glob(os.path.join(cartella, "*.json"))):
        p = leggi_json(f)
        if not p or not p.get("misure"):
            continue
        giorno = max(p["misure"])
        m = p["misure"][giorno]
        e = extra.get(p.get("coda"), {})
        out.append({"pubblicato": p["pubblicato"][:10], "reazioni": m.get("reazioni"), "commenti": m.get("commenti"),
                    "condivisioni": m.get("condivisioni"), "misurato_il": giorno, "link": p.get("permalink"),
                    "immagine": e.get("immagine"), "titolo": e.get("titolo")})
    return sorted(out, key=lambda r: r["pubblicato"])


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
        "fb": _facebook(os.path.join(radice_dati, "facebook"), coda),
        "app": _app_store(os.path.join(radice_dati, "app-store"), giorni),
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
