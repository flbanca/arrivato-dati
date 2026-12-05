# Search Console: per ogni giorno e ogni proprietà verificata, totali per pagina e dettaglio per ricerca.
import urllib.parse

from .comune import ErroreFonte, http_json, scrivi_json

BASE = "https://searchconsole.googleapis.com/webmasters/v3"
DETTAGLIO = ["query", "page", "country", "device"]
LIMITE = 25000


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def siti(token, http=http_json):
    r = http(f"{BASE}/sites", intestazioni=_auth(token))
    return sorted(s["siteUrl"] for s in r.get("siteEntry", []) if s.get("permissionLevel") != "siteUnverifiedUser")


def normalizza(riga, dimensioni):
    out = dict(zip(dimensioni, riga["keys"]))
    out.update(clic=int(riga.get("clicks", 0)), impressioni=int(riga.get("impressions", 0)),
               ctr=round(float(riga.get("ctr", 0)), 4), posizione=round(float(riga.get("position", 0)), 2))
    return out


def interroga(sito, giorno, dimensioni, token, http=http_json):
    url = f"{BASE}/sites/{urllib.parse.quote(sito, safe='')}/searchAnalytics/query"
    righe, inizio = [], 0
    while True:
        r = http(url, metodo="POST", intestazioni=_auth(token), dati={
            "startDate": giorno.isoformat(), "endDate": giorno.isoformat(), "dimensions": dimensioni,
            "rowLimit": LIMITE, "startRow": inizio, "dataState": "all"})
        blocco = r.get("rows", [])
        righe += [normalizza(x, dimensioni) for x in blocco]
        if len(blocco) < LIMITE:
            return righe
        inizio += LIMITE


def raccogli(giorni, token, cartella, http=http_json):
    elenco = siti(token, http)
    if not elenco:
        raise ErroreFonte("Search Console: l'account di servizio non vede nessuna proprietà (va aggiunto come utente)")
    scritti, errori = [], []
    for g in giorni:
        try:
            dati = {"data": g.isoformat(), "siti": {
                s: {"pagine": interroga(s, g, ["page"], token, http), "dettaglio": interroga(s, g, DETTAGLIO, token, http)}
                for s in elenco}}
        except ErroreFonte as e:  # un giorno che non risponde non ferma gli altri; si riprova alla raccolta dopo
            errori.append(f"{g.isoformat()}: {e}")
            continue
        if scrivi_json(f"{cartella}/{g.isoformat()}.json", dati):
            scritti.append(g.isoformat())
    if errori:
        raise ErroreFonte(f"Search Console: {len(errori)} giorni non scaricati ({len(scritti)} aggiornati). " + "; ".join(errori))
    return scritti
