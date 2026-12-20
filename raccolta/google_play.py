# Google Play: i report che Play Console deposita nell'archivio Cloud Storage dello sviluppatore.
# Si leggono tre CSV per mese: installazioni, visite alla scheda per provenienza e campagna, crash.
# Google li aggiorna con qualche giorno di ritardo e riscrive tutto il mese: si rileggono il mese in corso e quello prima.
import csv
import datetime as dt
import io
import urllib.error
import urllib.parse
import urllib.request

from .comune import UA, ErroreFonte, http_json, scrivi_json

ARCHIVIO = "pubsite_prod_6946944218570674795"
APP = "it.flbanca.arrivato"
SCOPE = "https://www.googleapis.com/auth/devstorage.read_only"
API = "https://storage.googleapis.com/storage/v1/b"

INSTALLAZIONI = {"installazioni_utente": "Daily User Installs", "disinstallazioni_utente": "Daily User Uninstalls",
                 "installazioni_dispositivo": "Daily Device Installs", "aggiornamenti": "Daily Device Upgrades",
                 "dispositivi_attivi": "Active Device Installs"}
SCHEDA = {"fonte": "Traffic source", "ricerca": "Search term", "utm_source": "UTM source", "utm_campaign": "UTM campaign"}
SCHEDA_NUMERI = {"acquisizioni": "Store listing acquisitions", "visitatori": "Store listing visitors"}
CRASH = {"crash": "Daily Crashes", "anr": "Daily ANRs"}


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def mesi(oggi):
    prima = oggi.replace(day=1) - dt.timedelta(days=1)
    return [prima.strftime("%Y%m"), oggi.strftime("%Y%m")]


def testo(dati):
    """Google scrive i CSV in UTF-16 con BOM; si accetta anche UTF-8, se un giorno cambia."""
    if dati[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return dati.decode("utf-16")
    return dati.decode("utf-8-sig")


def scarica(url, token):
    req = urllib.request.Request(url, headers={"User-Agent": UA, **_auth(token)})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        raise ErroreFonte(f"Google Play: GET {url.split('?')[0]}: HTTP {e.code}") from None
    except (urllib.error.URLError, TimeoutError) as e:
        raise ErroreFonte(f"Google Play: GET {url.split('?')[0]}: {e}") from None


def _elenco(token, http):
    r = http(f"{API}/{ARCHIVIO}/o?prefix={urllib.parse.quote('stats/')}&maxResults=1000", intestazioni=_auth(token))
    return {x["name"] for x in r.get("items", [])}


def _righe(nome, token, scarica):
    url = f"{API}/{ARCHIVIO}/o/{urllib.parse.quote(nome, safe='')}?alt=media"
    return list(csv.DictReader(io.StringIO(testo(scarica(url, token)))))


def _intero(riga, colonna, nome):
    if colonna not in riga:
        raise ErroreFonte(f"Google Play: in {nome} manca la colonna «{colonna}»")
    try:
        return int(float(riga[colonna] or 0))
    except ValueError:
        raise ErroreFonte(f"Google Play: in {nome} la colonna «{colonna}» non è un numero") from None


def _per_giorno(righe, nome, colonne):
    """Una voce per giorno con i numeri di `colonne` (nome nostro -> colonna di Google)."""
    return {r["Date"]: {k: _intero(r, c, nome) for k, c in colonne.items()} for r in righe}


def raccogli(token, cartella, oggi, http=http_json, scarica=scarica):
    elenco = _elenco(token, http)
    if not any(APP in n for n in elenco):
        raise ErroreFonte("Google Play: l'archivio non ha report per l'app (l'account di servizio va invitato in Play Console)")
    giorni = {"installazioni": {}, "scheda": {}, "crash": {}}
    for mese in mesi(oggi):
        nome = f"stats/installs/installs_{APP}_{mese}_overview.csv"
        if nome in elenco:
            giorni["installazioni"].update(_per_giorno(_righe(nome, token, scarica), nome, INSTALLAZIONI))
        nome = f"stats/store_performance/store_performance_{APP}_{mese}_traffic_source.csv"
        if nome in elenco:
            for r in _righe(nome, token, scarica):
                voce = {k: r.get(c, "") for k, c in SCHEDA.items()}
                voce.update({k: _intero(r, c, nome) for k, c in SCHEDA_NUMERI.items()})
                giorni["scheda"].setdefault(r["Date"], []).append(voce)
        # Il file dei crash esiste solo nei mesi in cui ce n'è stato almeno uno.
        nome = f"stats/crashes/crashes_{APP}_{mese}_overview.csv"
        if nome in elenco:
            giorni["crash"].update(_per_giorno(_righe(nome, token, scarica), nome, CRASH))
    scritti = []
    for tipo, per_giorno in giorni.items():
        for data, valori in sorted(per_giorno.items()):
            oggetto = {"data": data, "righe": valori} if tipo == "scheda" else {"data": data, **valori}
            if scrivi_json(f"{cartella}/{tipo}/{data}.json", oggetto):
                scritti.append(f"{tipo}/{data}")
    return scritti
