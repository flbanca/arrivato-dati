# raccolta/meta.py
# Instagram e Pagina Facebook: numeri per post (per 30 giorni dall'uscita) e totali del profilo.
import datetime as dt
import re
import urllib.parse

from .comune import ROMA, ErroreFonte, http_json, leggi_json, scrivi_json

G = "https://graph.facebook.com/v27.0"
CODA = "https://raw.githubusercontent.com/flbanca/arrivato-app/main/social/posts.json"
METRICHE = {
    "FEED": ["reach", "views", "likes", "comments", "shares", "saved", "total_interactions"],
    "REELS": ["reach", "views", "likes", "comments", "shares", "saved", "total_interactions"],
    "STORY": ["reach", "views", "replies", "shares", "total_interactions"],
}
ACCOUNT = ["reach", "profile_views", "website_clicks", "accounts_engaged", "total_interactions"]


def _get(percorso, token, http, **parametri):
    return http(f"{G}/{percorso}?{urllib.parse.urlencode({**parametri, 'access_token': token})}")


def _tutte(percorso, token, http, ferma=None, **parametri):
    """Segue la paginazione; con `ferma(elemento)` si arresta alla pagina in cui l'ultimo elemento è fuori finestra."""
    r = _get(percorso, token, http, **parametri)
    dati = list(r.get("data", []))
    while r.get("paging", {}).get("next") and not (ferma and dati and ferma(dati[-1])):
        r = http(r["paging"]["next"])
        dati += r.get("data", [])
    return dati


def _valore(m):
    if "total_value" in m:
        return m["total_value"].get("value", 0)
    return (m.get("values") or [{}])[-1].get("value", 0)


def insights(percorso, metriche, token, http, **extra):
    """Chiede le metriche; se Meta ne rifiuta una, la toglie e riprova."""
    metriche, mancanti = list(metriche), []
    while metriche:
        try:
            r = _get(percorso, token, http, metric=",".join(metriche), **extra)
            return {m["name"]: _valore(m) for m in r.get("data", [])}, mancanti
        except ErroreFonte as e:
            msg = str(e)
            tolta = None
            m = re.search(r"\bmetric(?:\[\d+\])?\s+must be one of", msg)
            if m:
                ammesse = {x.strip(" ,.:;\"'{}()[]") for x in re.split(r"[\s,]+", msg[m.end():])}
                tolta = next((x for x in metriche if x not in ammesse), None)
            elif "must be one of" not in msg:
                nomi = {x.strip(" ,.:;\"'{}()[]") for x in re.split(r"[\s,]+", msg)}
                tolta = next((x for x in metriche if x in nomi), None)
            if not tolta:
                raise
            metriche.remove(tolta)
            mancanti.append(tolta)
    return {}, mancanti


def _coda(http, chiave):
    out = {}
    for p in http(CODA).get("posts", []):
        rid = (p.get("result") or {}).get(chiave, {}).get("id")
        if rid:
            out[rid] = p["id"]
            out[rid.split("_")[-1]] = p["id"]
        testo = _testo(p.get("caption"))
        if testo:
            out.setdefault(testo, p["id"])
    return out


def _testo(didascalia):
    """Chiave per riconoscere un post dalla didascalia: serve per quelli pubblicati a mano, che nella coda non
    hanno l'id di Instagram. Primi 60 caratteri, minuscoli, spazi uniti. La didascalia non viene salvata."""
    if not isinstance(didascalia, str) or len(didascalia.strip()) < 20:
        return None
    return "testo:" + " ".join(didascalia.lower().split())[:60]


def _quando(ts):
    return dt.datetime.fromisoformat(ts.replace("+0000", "+00:00"))


def _recente(ts, oggi, giorni_vita):
    return (oggi - _quando(ts).astimezone(ROMA).date()).days <= giorni_vita


def raccogli_instagram(ig, token, oggi, cartella, http=http_json, giorni_vita=30):
    coda = _coda(http, "ig")
    vecchio = lambda m: not _recente(m["timestamp"], oggi, giorni_vita)  # noqa: E731
    media = _tutte(f"{ig}/media", token, http, ferma=vecchio, fields="id,timestamp,media_product_type,permalink,caption", limit=50)
    media += _tutte(f"{ig}/stories", token, http, fields="id,timestamp,media_product_type,permalink")
    scritti, non_misurati = [], []
    for m in media:
        if not _recente(m["timestamp"], oggi, giorni_vita):
            continue
        tipo = m.get("media_product_type", "FEED")
        percorso = f"{cartella}/{m['id']}.json"
        scheda = leggi_json(percorso) or {"media_id": m["id"], "coda": None, "tipo": tipo,
                                          "pubblicato": m["timestamp"], "permalink": m.get("permalink"), "misure": {}}
        if not scheda.get("coda"):  # anche per i post già salvati: la coda può arrivare dopo
            scheda["coda"] = coda.get(m["id"]) or coda.get(_testo(m.get("caption")))
        try:
            valori, mancanti = insights(f"{m['id']}/insights", METRICHE.get(tipo, METRICHE["FEED"]), token, http)
        except ErroreFonte:
            non_misurati.append(m["id"])
            continue  # per esempio una storia scaduta tra l'elenco e la richiesta: si salta e si va avanti
        scheda["misure"][oggi.isoformat()] = valori
        if mancanti:
            scheda["non_disponibili"] = sorted(set(scheda.get("non_disponibili", [])) | set(mancanti))
        if scrivi_json(percorso, scheda):
            scritti.append(m["id"])
    # Totali del profilo per ieri (giornata intera, ora di Torino).
    ieri = oggi - dt.timedelta(days=1)
    inizio = int(dt.datetime.combine(ieri, dt.time(), ROMA).timestamp())
    valori, mancanti = insights(f"{ig}/insights", ACCOUNT, token, http, period="day", metric_type="total_value",
                                since=inizio, until=inizio + 86400)
    valori["follower_alla_raccolta"] = _get(ig, token, http, fields="followers_count").get("followers_count")
    if mancanti:
        valori["non_disponibili"] = mancanti
    if non_misurati:
        valori["non_misurati"] = non_misurati
    if scrivi_json(f"{cartella}/account/{ieri.isoformat()}.json", {"data": ieri.isoformat(), **valori}):
        scritti.append("account")
    return scritti


def raccogli_facebook(pagina, token, oggi, cartella, http=http_json, giorni_vita=30):
    token_pagina = _get(pagina, token, http, fields="access_token")["access_token"]
    coda = _coda(http, "fb")
    campi = "id,created_time,permalink_url,shares,comments.summary(true).limit(0),reactions.summary(true).limit(0)"
    scritti = []
    for p in _tutte(f"{pagina}/posts", token_pagina, http, ferma=lambda p: not _recente(p["created_time"], oggi, giorni_vita),
                    fields=campi, limit=50):
        if not _recente(p["created_time"], oggi, giorni_vita):
            continue
        percorso = f"{cartella}/{p['id']}.json"
        scheda = leggi_json(percorso) or {"post_id": p["id"], "coda": coda.get(p["id"]) or coda.get(p["id"].split("_")[-1]),
                                          "pubblicato": p["created_time"], "permalink": p.get("permalink_url"), "misure": {}}
        scheda["misure"][oggi.isoformat()] = {
            "reazioni": p.get("reactions", {}).get("summary", {}).get("total_count", 0),
            "commenti": p.get("comments", {}).get("summary", {}).get("total_count", 0),
            "condivisioni": p.get("shares", {}).get("count", 0),
        }
        if scrivi_json(percorso, scheda):
            scritti.append(p["id"])
    return scritti
