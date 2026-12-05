# Cloudflare Web Analytics (senza cookie): visite per pagina, provenienza, dispositivo e paese, per giorno di Torino.
import datetime as dt

from .comune import ROMA, ErroreFonte, http_json, scrivi_json

API = "https://api.cloudflare.com/client/v4"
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


def visite(account, tag, giorno, token, http=http_json):
    da, a = limiti(giorno)
    r = http(f"{API}/graphql", metodo="POST", intestazioni=_auth(token), dati={
        "query": QUERY, "variables": {"account": account, "filtro": {"siteTag": tag, "datetime_geq": da, "datetime_lt": a}}})
    if r.get("errors"):
        raise ErroreFonte("Cloudflare: " + "; ".join(e.get("message", "") for e in r["errors"]))
    gruppi = r["data"]["viewer"]["accounts"][0]["rumPageloadEventsAdaptiveGroups"]
    return [{"percorso": x["dimensions"]["requestPath"], "provenienza": x["dimensions"]["refererHost"] or "",
             "dispositivo": x["dimensions"]["deviceType"], "paese": x["dimensions"]["countryName"],
             "pagine_viste": x["count"], "visite": x["sum"]["visits"]} for x in gruppi]


def raccogli(giorni, account, token, cartella, http=http_json):
    tag = site_tag(account, token, http)
    scritti = []
    for g in giorni:
        if scrivi_json(f"{cartella}/{g.isoformat()}.json", {"data": g.isoformat(), "righe": visite(account, tag, g, token, http)}):
            scritti.append(g.isoformat())
    return scritti
