# Cloudflare Web Analytics (senza cookie): visite per pagina, provenienza, dispositivo e paese, per giorno di Torino.
import datetime as dt

from .comune import ROMA, ErroreFonte, http_json, leggi_json, scrivi_json

API = "https://api.cloudflare.com/client/v4"
LIMITE = 5000  # righe massime per richiesta: se arrivano tutte, la finestra si divide a metà
HOST = "arriva-to.it"
QUERY = """query Visite($account: String!, $filtro: AccountRumPageloadEventsAdaptiveGroupsFilter_InputObject!) {
  viewer { accounts(filter: {accountTag: $account}) {
    rumPageloadEventsAdaptiveGroups(filter: $filtro, limit: 5000) {
      count
      sum { visits }
      dimensions { requestPath refererHost deviceType countryName }
    }
  } }
}"""


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def site_tag(account, token, http=http_json):
    r = http(f"{API}/accounts/{account}/rum/site_info/list", intestazioni=_auth(token))
    for s in r.get("result") or []:
        if s.get("host") == HOST:
            return s["site_tag"]
    raise ErroreFonte(f"Cloudflare: nessun sito Web Analytics per {HOST}")


def limiti(giorno):
    """Mezzanotte di Torino di `giorno` e del giorno dopo, in UTC (la dimensione `date` di Cloudflare è in UTC)."""
    def utc(d):
        return dt.datetime.combine(d, dt.time(), ROMA).astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return utc(giorno), utc(giorno + dt.timedelta(days=1))


def _gruppi(account, tag, da, a, token, http):
    r = http(f"{API}/graphql", metodo="POST", intestazioni=_auth(token), dati={
        "query": QUERY, "variables": {"account": account, "filtro": {"siteTag": tag, "datetime_geq": _iso(da), "datetime_lt": _iso(a)}}})
    if r.get("errors"):
        raise ErroreFonte("Cloudflare: " + "; ".join(e.get("message", "") for e in r["errors"]))
    gruppi = r["data"]["viewer"]["accounts"][0]["rumPageloadEventsAdaptiveGroups"]
    if len(gruppi) < LIMITE:
        return gruppi
    if a - da <= dt.timedelta(minutes=15):
        raise ErroreFonte(f"Cloudflare: più di {LIMITE} righe anche in 15 minuti ({_iso(da)})")
    meta = da + (a - da) / 2
    return _gruppi(account, tag, da, meta, token, http) + _gruppi(account, tag, meta, a, token, http)


def _iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def visite(account, tag, giorno, token, http=http_json):
    da, a = (dt.datetime.strptime(x, "%Y-%m-%dT%H:%M:%SZ") for x in limiti(giorno))
    somme = {}
    for x in _gruppi(account, tag, da, a, token, http):
        d = x["dimensions"]
        chiave = (d["requestPath"], d["refererHost"] or "", d["deviceType"], d["countryName"])
        v = somme.setdefault(chiave, [0, 0])
        v[0] += x["count"]
        v[1] += x["sum"]["visits"]
    return [{"percorso": k[0], "provenienza": k[1], "dispositivo": k[2], "paese": k[3], "pagine_viste": v[0], "visite": v[1]}
            for k, v in somme.items()]


def raccogli(giorni, account, token, cartella, http=http_json):
    tag = site_tag(account, token, http)
    scritti = []
    for g in giorni:
        percorso = f"{cartella}/{g.isoformat()}.json"
        righe = visite(account, tag, g, token, http)
        # Cloudflare a volte risponde con un campione (meno righe, numeri tondi) o con niente per un giorno che aveva già
        # dato per intero: un giorno passato non perde righe, quindi la risposta più povera non sostituisce quella salvata.
        gia = (leggi_json(percorso) or {}).get("righe") or []
        if len(righe) < len(gia):
            continue
        if scrivi_json(percorso, {"data": g.isoformat(), "righe": righe}):
            scritti.append(g.isoformat())
    return scritti
