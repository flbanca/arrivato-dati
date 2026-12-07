# App Store Connect, report di vendita («Sales and Trends»): le unità scaricate giorno per giorno, dal lancio.
# Sono i numeri che App Store Connect mostra in «Tendenze → Unità di app». Servono per la storia: i report
# Analytics (app_store.py) partono solo dal giorno della richiesta. Chiave con ruolo «Sales and Reports» e
# numero fornitore (ASC_VENDOR_NUMBER). I giorni sono quelli del Pacifico; il report di un giorno arriva
# il giorno dopo. Documentazione: «Download Sales and Trends Reports» su developer.apple.com.
import datetime as dt
import os
import urllib.error
import urllib.parse
import urllib.request

from .app_store import BASE, leggi_segmento
from .comune import UA, ErroreFonte, leggi_json, scrivi_json

INIZIO = dt.date(2026, 11, 7)  # l'app è sullo Store da metà novembre 2026
GIORNI_DI_NUOVO = 5
ATTESA = 3  # un giorno senza report si considera a zero solo dopo tre giorni
VERSIONI = ("1_1", "1_0")
# Identificatori di Apple («Product Type Identifiers»): 1, 1F, 1T, F1 sono i primi download di un'app.
TIPI = {"1": "nuovo", "7": "aggiornamento", "3": "reinstallazione"}


def tipo(identificatore):
    cifre = "".join(c for c in (identificatore or "") if c.isdigit())
    return TIPI.get(cifre, "altro")


def scarica_report(url, tok):
    """I byte del report, oppure None se Apple risponde 404 (nessuna unità quel giorno, o report non ancora pronto)."""
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/a-gzip",
                                               "Authorization": f"Bearer {tok}"})
    pulito = url.split("?")[0]
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise ErroreFonte(f"GET {pulito}: HTTP {e.code} {e.read().decode(errors='replace')[:300]}") from None
    except OSError as e:
        raise ErroreFonte(f"GET {pulito}: {type(e).__name__}") from None


def _url(fornitore, giorno, versione):
    q = urllib.parse.urlencode({"filter[frequency]": "DAILY", "filter[reportType]": "SALES",
                                "filter[reportSubType]": "SUMMARY", "filter[vendorNumber]": fornitore,
                                "filter[reportDate]": giorno.isoformat(), "filter[version]": versione})
    return f"{BASE}/v1/salesReports?{q}"


def aggrega(righe, app):
    """Unità per tipo (nuovo, aggiornamento, reinstallazione) e dispositivo, solo per questa app."""
    gruppi = {}
    for r in righe:
        if (r.get("Apple Identifier") or "").strip() != app:
            continue
        try:
            unita = int(float(r.get("Units") or 0))
        except ValueError:
            continue
        chiave = (tipo(r.get("Product Type Identifier")), (r.get("Device") or "").strip() or "n.d.")
        gruppi[chiave] = gruppi.get(chiave, 0) + unita
    return [{"tipo": t, "dispositivo": d, "unita": u} for (t, d), u in sorted(gruppi.items())]


def _un_giorno(fornitore, giorno, tok, scarica):
    ultimo = None
    for versione in VERSIONI:
        try:
            return scarica(_url(fornitore, giorno, versione), tok)
        except ErroreFonte as e:  # una versione che Apple non accetta più: si prova l'altra
            if "HTTP 400" not in str(e):
                raise
            ultimo = e
    raise ultimo


def raccogli(app, fornitore, tok, cartella, oggi, scarica=scarica_report):
    sotto = os.path.join(cartella, "vendite")
    prima_volta = not (os.path.isdir(sotto) and os.listdir(sotto))
    da = INIZIO if prima_volta else oggi - dt.timedelta(days=GIORNI_DI_NUOVO)
    scritti = []
    giorno = da
    while giorno < oggi:
        dati = _un_giorno(fornitore, giorno, tok, scarica)
        percorso = os.path.join(sotto, f"{giorno.isoformat()}.json")
        if dati is None:
            # Un 404 recente può voler dire «non ancora pronto»: non si scrive uno zero finché non è passato qualche giorno.
            # E un giorno già salvato con dei numeri non si azzera mai.
            if giorno <= oggi - dt.timedelta(days=ATTESA) and not leggi_json(percorso):
                if scrivi_json(percorso, {"data": giorno.isoformat(), "righe": []}):
                    scritti.append(percorso)
        elif scrivi_json(percorso, {"data": giorno.isoformat(), "righe": aggrega(leggi_segmento(dati), app)}):
            scritti.append(percorso)
        giorno += dt.timedelta(days=1)
    return scritti


def nuovi(file):
    """Primi download di un giorno salvato."""
    return sum(r["unita"] for r in (file or {}).get("righe", []) if r.get("tipo") == "nuovo")
