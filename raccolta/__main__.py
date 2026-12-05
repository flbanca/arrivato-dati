# python -m raccolta [--da AAAA-MM-GG]
# Ogni fonte gira da sola: se una non risponde, le altre continuano. L'esito va in dati/esito.json.
import argparse
import datetime as dt
import json
import os
import sys

from . import cloudflare, conteggi, google_auth, meta, search_console
from .comune import ErroreFonte, giorni, http_json, oggi_roma, scrivi_json

IG_USER = "17841453280752624"
PAGINA = "1441718615691796"
SEGRETI = {
    "google": ["GSC_SERVICE_ACCOUNT"],
    "instagram": ["META_INSIGHTS_TOKEN"],
    "facebook": ["META_INSIGHTS_TOKEN"],
    "cloudflare": ["CF_API_TOKEN", "CF_ACCOUNT_ID"],
}


def _credenziali_google(testo):
    try:
        return json.loads(testo)
    except ValueError:
        # Mai citare il testo: e' la chiave dell'account di servizio.
        raise ErroreFonte("GSC_SERVICE_ACCOUNT non è un JSON valido") from None


def _senza_segreti(msg, ambiente):
    for nome in {s for lista in SEGRETI.values() for s in lista}:
        valore = ambiente.get(nome)
        if valore and len(valore) >= 4:
            msg = msg.replace(valore, "***")
    return msg


def esegui(argv, ambiente, http=http_json, adesso=None, radice="dati"):
    p = argparse.ArgumentParser(prog="raccolta")
    p.add_argument("--da", type=dt.date.fromisoformat, help="prima data per lo storico")
    a = p.parse_args(argv)
    oggi = oggi_roma(adesso)
    ieri = oggi - dt.timedelta(days=1)
    vita = max(30, (oggi - a.da).days) if a.da else 30

    lavori = {
        # Search Console arriva con 2-3 giorni di ritardo: si riscaricano gli ultimi 5.
        "google": lambda: search_console.raccogli(
            giorni(a.da or oggi - dt.timedelta(days=5), ieri),
            google_auth.token_accesso(_credenziali_google(ambiente["GSC_SERVICE_ACCOUNT"]), http=http),
            f"{radice}/search-console", http),
        "instagram": lambda: meta.raccogli_instagram(IG_USER, ambiente["META_INSIGHTS_TOKEN"], oggi, f"{radice}/instagram", http, vita),
        "facebook": lambda: meta.raccogli_facebook(PAGINA, ambiente["META_INSIGHTS_TOKEN"], oggi, f"{radice}/facebook", http, vita),
        "cloudflare": lambda: cloudflare.raccogli(
            giorni(a.da or oggi - dt.timedelta(days=2), ieri), ambiente["CF_ACCOUNT_ID"], ambiente["CF_API_TOKEN"],
            f"{radice}/cloudflare", http),
    }
    esito = {}
    for fonte, lavoro in lavori.items():
        if not all(ambiente.get(s) for s in SEGRETI[fonte]):
            esito[fonte] = "saltata: mancano i segreti"
            continue
        try:
            esito[fonte] = f"ok: {len(lavoro())} file"
        except Exception as e:  # una fonte rotta non deve fermare le altre
            msg = str(e) if isinstance(e, ErroreFonte) else f"{type(e).__name__}: {e}"
            esito[fonte] = f"errore: {_senza_segreti(msg, ambiente)[:400]}"
    conteggi.scrivi(radice)
    scrivi_json(f"{radice}/esito.json", {"giorno": oggi.isoformat(), "fonti": esito})
    return esito


def main():
    esito = esegui(sys.argv[1:], os.environ)
    for fonte, testo in esito.items():
        print(f"{fonte}: {testo}")


if __name__ == "__main__":
    main()
