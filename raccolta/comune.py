# Parti comuni: date di Torino, richieste HTTP oneste, file JSON stabili.
import datetime as dt
import json
import os
import tempfile
import urllib.error
import urllib.request
from zoneinfo import ZoneInfo

ROMA = ZoneInfo("Europe/Rome")
UA = "arrivaTO-dati/1.0 (unofficial; +https://arriva-to.it/)"


class ErroreFonte(Exception):
    """Una fonte ha risposto male. Il messaggio finisce nell'esito e nella issue: mai token dentro."""


def oggi_roma(adesso=None):
    adesso = adesso or dt.datetime.now(dt.timezone.utc)
    return adesso.astimezone(ROMA).date()


def giorni(da, a):
    if a < da:
        return []
    return [da + dt.timedelta(days=i) for i in range((a - da).days + 1)]


def http_json(url, *, metodo="GET", dati=None, intestazioni=None, timeout=60):
    h = {"User-Agent": UA, "Accept": "application/json"}
    h.update(intestazioni or {})
    corpo = None
    if dati is not None:
        if isinstance(dati, str):
            corpo = dati.encode()
        else:
            corpo = json.dumps(dati).encode()
            h.setdefault("Content-Type", "application/json")
    pulito = url.split("?")[0]
    req = urllib.request.Request(url, data=corpo, headers=h, method=metodo)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        testo = e.read().decode(errors="replace")[:500]
        raise ErroreFonte(f"{metodo} {pulito}: HTTP {e.code} {testo}") from None
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
        raise ErroreFonte(f"{metodo} {pulito}: {e}") from None


def stessa_voce(valore, atteso):
    """Confronta un'etichetta di Apple senza badare a maiuscole e spazi: Apple scrive «First-time download»."""
    return (valore or "").strip().lower() == atteso.lower()


def leggi_json(percorso):
    try:
        with open(percorso, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return None


def scrivi_json(percorso, oggetto):
    nuovo = json.dumps(oggetto, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    try:
        with open(percorso, encoding="utf-8") as f:
            if f.read() == nuovo:
                return False
    except FileNotFoundError:
        pass
    cartella = os.path.dirname(percorso) or "."
    os.makedirs(cartella, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=cartella, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(nuovo)
    os.replace(tmp, percorso)
    return True
