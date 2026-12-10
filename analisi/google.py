# Numeri di Search Console per pagina e per ricerca. Le due proprietà (dominio nuovo e vecchio) si sommano per percorso.
import os
import re
from urllib.parse import urlsplit

from raccolta.comune import leggi_json


def percorso(url):
    return urlsplit(url).path or "/"


def e_guida(p):
    return p.startswith("/come-arrivare/") and p.endswith(".html")


def _file(cartella, giorno):
    return leggi_json(os.path.join(cartella, f"{giorno.isoformat()}.json")) or {}


def _aggiungi(tot, chiave, r):
    t = tot.setdefault(chiave, {"impressioni": 0, "clic": 0, "_pos": 0.0})
    t["impressioni"] += r["impressioni"]
    t["clic"] += r["clic"]
    t["_pos"] += r["posizione"] * r["impressioni"]
    return t


def _chiudi(t):
    imp = t["impressioni"]
    return {"impressioni": imp, "clic": t["clic"],
            "ctr": t["clic"] / imp if imp else 0.0,
            "posizione": t["_pos"] / imp if imp else None}


def per_pagina(cartella, giorni):
    tot = {}
    for g in giorni:
        for sito in _file(cartella, g).get("siti", {}).values():
            for r in sito.get("pagine", []):
                _aggiungi(tot, percorso(r["page"]), r)
    return {k: _chiudi(v) for k, v in tot.items()}


def per_query(cartella, giorni):
    tot, pagine = {}, {}
    for g in giorni:
        for sito in _file(cartella, g).get("siti", {}).values():
            for r in sito.get("dettaglio", []):
                _aggiungi(tot, r["query"], r)
                conta = pagine.setdefault(r["query"], {})
                p = percorso(r["page"])
                conta[p] = conta.get(p, 0) + r["impressioni"]
    out = {}
    for q, t in tot.items():
        out[q] = _chiudi(t)
        out[q]["pagina"] = max(sorted(pagine[q]), key=lambda p: pagine[q][p])
    return out


def totali(pagine):
    tot = {"impressioni": 0, "clic": 0, "_pos": 0.0}
    for v in pagine.values():
        tot["impressioni"] += v["impressioni"]
        tot["clic"] += v["clic"]
        tot["_pos"] += (v["posizione"] or 0.0) * v["impressioni"]
    return _chiudi(tot)


def giorni_con_dati(cartella, giorni):
    n = 0
    for g in giorni:
        siti = _file(cartella, g).get("siti", {}).values()
        if any(s.get("pagine") or s.get("dettaglio") for s in siti):
            n += 1
    return n


def opportunita(pagine28, query28, soglie):
    """Candidati sopra soglia, in ordine di impressioni. La sessione decide se diventano azioni."""
    out = []
    for p, v in sorted(pagine28.items(), key=lambda kv: (-kv[1]["impressioni"], kv[0])):
        if not e_guida(p) or v["impressioni"] < soglie["impressioni_min_28g"]:
            continue
        if v["ctr"] < soglie["ctr_basso"]:
            out.append({"tipo": "ctr_basso", "pagina": p, **v})
        if v["posizione"] is not None and soglie["posizione_da"] <= v["posizione"] <= soglie["posizione_a"]:
            out.append({"tipo": "posizione", "pagina": p, **v})
    for q, v in sorted(query28.items(), key=lambda kv: (-kv[1]["impressioni"], kv[0])):
        if v["impressioni"] >= soglie["query_min_28g"] and not e_guida(v["pagina"]):
            out.append({"tipo": "query_senza_guida", "query": q, **v})
    return out


# Il nostro nome scritto in una ricerca: «arrivaTO», «arriva to», «arriva-to». «arriva torino» resta fuori: è l'azienda di autobus Arriva.
NOME = re.compile(r"\barriva\s*-?\s*to\b|\barrivato\b", re.I)


def per_nome(cartella, giorno):
    """Volte e clic delle ricerche con il nostro nome in un giorno; None se quel giorno manca."""
    f = _file(cartella, giorno)
    if not f:
        return None
    imp = clic = 0
    for sito in f.get("siti", {}).values():
        for r in sito.get("dettaglio", []):
            if NOME.search(r.get("query") or ""):
                imp += r["impressioni"]
                clic += r["clic"]
    return {"impressioni": imp, "clic": clic}
