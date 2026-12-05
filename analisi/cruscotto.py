# Pagina pubblica dei numeri (docs/index.html, servita da GitHub Pages): rigenerata a ogni raccolta dai file di dati/.
import csv
import datetime as dt
import json
import os

from analisi import google, sito, social

INIZIO = dt.date(2026, 11, 22)  # primo giorno di Search Console
MODELLO = os.path.join(os.path.dirname(__file__), "cruscotto.html")
TIPI = {"FEED": "post", "CAROUSEL_ALBUM": "carosello", "REELS": "reel"}


def _giorni(fino_a):
    n = (fino_a - INIZIO).days + 1
    return [INIZIO + dt.timedelta(days=i) for i in range(max(n, 0))]


def _post(cartella):
    out = []
    for p in social.carica(cartella):
        if p.get("tipo") == "STORY" or not p.get("misure"):
            continue
        giorno = max(p["misure"])
        m = p["misure"][giorno]
        out.append({"post": p.get("coda") or p["media_id"], "pubblicato": p["giorno"].isoformat(),
                    "tipo": TIPI.get(p.get("tipo"), "post"), "copertura": m.get("reach"),
                    "visualizzazioni": m.get("views"), "salvati": m.get("saved"), "condivisioni": m.get("shares"),
                    "misurato_il": giorno, "link": p.get("permalink")})
    return sorted(out, key=lambda r: r["pubblicato"])


def _pos(v):
    return round(v, 1) if v is not None else None


def dati(radice_dati, oggi):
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
    return {
        "giorni": conteggi,
        "post": _post(os.path.join(radice_dati, "instagram")),
        "prov": [{"provenienza": k, "visite": v} for k, v in prov],
        "pag": [{"pagina": k, "impressioni": v["impressioni"], "clic": v["clic"], "posizione_media": _pos(v["posizione"])}
                for k, v in pagine[:30]],
        "ricerche": [{"ricerca": k, "impressioni": v["impressioni"], "clic": v["clic"], "posizione_media": _pos(v["posizione"]),
                      "pagina": v["pagina"]} for k, v in ricerche[:40]],
        "aggiornato": oggi.isoformat(),
    }


def scrivi(radice_dati, percorso, oggi):
    """Scrive la pagina; True se il contenuto è cambiato."""
    with open(MODELLO, encoding="utf-8") as f:
        modello = f.read()
    # "</" spezzato: nessun testo raccolto può chiudere lo <script> della pagina.
    blocco = "const D = " + json.dumps(dati(radice_dati, oggi), ensure_ascii=False).replace("</", "<\\/") + ";"
    testo = modello.replace("/*DATI*/", blocco)
    if os.path.exists(percorso):
        with open(percorso, encoding="utf-8") as f:
            if f.read() == testo:
                return False
    os.makedirs(os.path.dirname(percorso) or ".", exist_ok=True)
    with open(percorso, "w", encoding="utf-8") as f:
        f.write(testo)
    return True
