# Inserzioni su Meta (Instagram e Facebook): spesa, impressioni, copertura e clic per inserzione e per giorno.
# Marketing API, /act_<id>/insights; il token è quello della raccolta, con il permesso ads_read.
import datetime as dt
import json
import os

from . import meta
from .comune import http_json, scrivi_json

ACCOUNT = "404959949561786"
INIZIO = dt.date(2026, 10, 1)  # prima della prima inserzione: la prima raccolta prende tutto
GIORNI_DI_NUOVO = 7  # Meta assesta i numeri per qualche giorno dopo
CAMPI = "ad_id,ad_name,campaign_name,spend,impressions,reach,clicks,inline_link_clicks,actions"


def _intero(v):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return 0


def _riga(r):
    azioni = {}
    for a in r.get("actions") or []:
        azioni[a.get("action_type", "")] = azioni.get(a.get("action_type", ""), 0) + _intero(a.get("value"))
    return {"annuncio": r.get("ad_name", ""), "campagna": r.get("campaign_name", ""), "id": r.get("ad_id", ""),
            "spesa": round(float(r.get("spend") or 0), 2), "impressioni": _intero(r.get("impressions")),
            "copertura": _intero(r.get("reach")), "clic": _intero(r.get("clicks")),
            "clic_link": _intero(r.get("inline_link_clicks")), "azioni": azioni}


def raccogli(account, token, oggi, cartella, http=http_json):
    ieri = oggi - dt.timedelta(days=1)
    gia = os.path.isdir(cartella) and any(n.endswith(".json") for n in os.listdir(cartella))
    da = max(INIZIO, oggi - dt.timedelta(days=GIORNI_DI_NUOVO + 1)) if gia else INIZIO
    valuta = meta._get(f"act_{account}", token, http, fields="currency").get("currency", "")
    righe = meta._tutte(f"act_{account}/insights", token, http, level="ad", time_increment=1, fields=CAMPI, limit=500,
                        time_range=json.dumps({"since": da.isoformat(), "until": ieri.isoformat()}, separators=(",", ":")))
    giorni = {}
    for r in righe:
        giorni.setdefault(r["date_start"], []).append(_riga(r))
    scritti = []
    for data, lista in sorted(giorni.items()):
        lista.sort(key=lambda x: (-x["spesa"], x["id"]))
        if scrivi_json(os.path.join(cartella, f"{data}.json"), {"data": data, "valuta": valuta, "righe": lista}):
            scritti.append(data)
    return scritti
