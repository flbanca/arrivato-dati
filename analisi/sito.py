# Visite al sito da Cloudflare Web Analytics, per pagina e per provenienza. Giorni di Torino.
import os

from raccolta.comune import leggi_json


def _righe(cartella, giorni):
    for g in giorni:
        d = leggi_json(os.path.join(cartella, f"{g.isoformat()}.json"))
        if d is not None:
            yield d.get("righe", [])


def totali(cartella, giorni):
    out = {"giorni": 0, "visite": 0, "pagine_viste": 0}
    for righe in _righe(cartella, giorni):
        out["giorni"] += 1
        for r in righe:
            out["visite"] += r["visite"]
            out["pagine_viste"] += r["pagine_viste"]
    return out


def per_percorso(cartella, giorni):
    out = {}
    for righe in _righe(cartella, giorni):
        for r in righe:
            t = out.setdefault(r["percorso"], {"visite": 0, "pagine_viste": 0})
            t["visite"] += r["visite"]
            t["pagine_viste"] += r["pagine_viste"]
    return out


def per_provenienza(cartella, giorni):
    out = {}
    for righe in _righe(cartella, giorni):
        for r in righe:
            k = r["provenienza"] or "(diretto)"
            out[k] = out.get(k, 0) + r["visite"]
    return out
