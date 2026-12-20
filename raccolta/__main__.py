# python -m raccolta [--da AAAA-MM-GG]
# Ogni fonte gira da sola: se una non risponde, le altre continuano. L'esito va in dati/esito.json.
import argparse
import datetime as dt
import glob
import json
import os
import sys

from . import app_store, cloudflare, conteggi, google_auth, google_play, inserzioni, meta, search_console, vendite
from .comune import ErroreFonte, giorni, http_json, oggi_roma, scrivi_json

IG_USER = "17841453280752624"
PAGINA = "1441718615691796"
SEGRETI = {
    "google": ["GSC_SERVICE_ACCOUNT"],
    "google-play": ["GSC_SERVICE_ACCOUNT"],  # lo stesso account di servizio, invitato anche in Play Console
    "instagram": ["META_INSIGHTS_TOKEN"],
    "facebook": ["META_INSIGHTS_TOKEN"],
    "inserzioni": ["META_INSIGHTS_TOKEN"],
    "cloudflare": ["CF_API_TOKEN", "CF_ACCOUNT_ID"],
    "app-store": ["ASC_KEY_ID", "ASC_ISSUER_ID", "ASC_PRIVATE_KEY"],
    "vendite": ["ASC_KEY_ID", "ASC_ISSUER_ID", "ASC_PRIVATE_KEY", "ASC_VENDOR_NUMBER"],
}
# Inizio dello storico: Search Console dal 22/11, il beacon di Cloudflare è attivo dal 4/12.
INIZIO_GSC = dt.date(2026, 11, 22)
INIZIO_CF = dt.date(2026, 12, 4)
VITA_NORMALE = 30
VITA_TUTTA = 10000  # alla prima raccolta di Meta si prendono tutti i post
# Segreti nati durante la raccolta (il token di accesso Google): mascherati come quelli dell'ambiente.
SEGRETI_TROVATI = set()


def _credenziali_google(testo):
    try:
        return json.loads(testo)
    except ValueError:
        # Mai citare il testo: e' la chiave dell'account di servizio.
        raise ErroreFonte("GSC_SERVICE_ACCOUNT non è un JSON valido") from None


def _da_mascherare(ambiente):
    valori = {ambiente.get(nome) for nome in {s for lista in SEGRETI.values() for s in lista}}
    try:
        credenziali = json.loads(ambiente.get("GSC_SERVICE_ACCOUNT") or "")
    except ValueError:
        credenziali = None
    if isinstance(credenziali, dict):
        chiave = credenziali.get("private_key")
        if isinstance(chiave, str):
            valori |= {chiave, chiave.replace("\n", "\\n"), chiave.strip(), chiave.strip().replace("\n", "\\n")}
        if isinstance(credenziali.get("private_key_id"), str):
            valori.add(credenziali["private_key_id"])
    valori |= SEGRETI_TROVATI
    # Prima i più lunghi, così un pezzo non lascia scoperto il resto di un segreto che lo contiene.
    return sorted((v for v in valori if v and len(v) >= 4), key=len, reverse=True)


def _senza_segreti(msg, ambiente):
    for valore in _da_mascherare(ambiente):
        msg = msg.replace(valore, "***")
    return msg


def _token_google(ambiente, http, scope=google_auth.SCOPE):
    token = google_auth.token_accesso(_credenziali_google(ambiente["GSC_SERVICE_ACCOUNT"]), scope=scope, http=http)
    SEGRETI_TROVATI.add(token)
    return token


def _token_app_store(ambiente):
    token = app_store.token(ambiente)
    SEGRETI_TROVATI.add(token)
    return token


def _vuota(cartella, schema):
    return not glob.glob(os.path.join(cartella, schema))


def _inizio(da, inizio_storico, cartella, normale):
    """--da vince (ma mai prima dell'inizio dello storico); cartella senza giorni = prima raccolta, storico intero."""
    if da:
        return max(da, inizio_storico)
    if _vuota(cartella, "????-??-??.json"):
        return inizio_storico
    return normale


def esegui(argv, ambiente, http=http_json, adesso=None, radice="dati"):
    p = argparse.ArgumentParser(prog="raccolta")
    p.add_argument("--da", type=dt.date.fromisoformat, help="prima data per lo storico")
    a = p.parse_args(argv)
    oggi = oggi_roma(adesso)
    # Un esito di ieri non deve sopravvivere a una raccolta che si ferma a metà.
    if os.path.exists(f"{radice}/esito.json"):
        os.remove(f"{radice}/esito.json")
    ieri = oggi - dt.timedelta(days=1)
    cartelle = {f: f"{radice}/{f}" for f in ("search-console", "instagram", "facebook", "inserzioni", "cloudflare", "app-store", "google-play")}
    # Meta non dipende da --da: senza post salvati si prendono tutti, poi solo quelli degli ultimi 30 giorni.
    vita = {f: VITA_TUTTA if _vuota(cartelle[f], "*.json") else VITA_NORMALE for f in ("instagram", "facebook")}

    lavori = {
        # Search Console arriva con 2-3 giorni di ritardo: si riscaricano gli ultimi 5.
        "google": lambda: search_console.raccogli(
            giorni(_inizio(a.da, INIZIO_GSC, cartelle["search-console"], oggi - dt.timedelta(days=5)), ieri),
            _token_google(ambiente, http), cartelle["search-console"], http),
        # Google Play riscrive i report del mese con qualche giorno di ritardo: si rileggono mese in corso e mese prima.
        "google-play": lambda: google_play.raccogli(
            _token_google(ambiente, http, google_play.SCOPE), cartelle["google-play"], oggi, http),
        "instagram": lambda: meta.raccogli_instagram(
            IG_USER, ambiente["META_INSIGHTS_TOKEN"], oggi, cartelle["instagram"], http, vita["instagram"]),
        "facebook": lambda: meta.raccogli_facebook(
            PAGINA, ambiente["META_INSIGHTS_TOKEN"], oggi, cartelle["facebook"], http, vita["facebook"]),
        # Inserzioni: la prima volta tutto lo storico, poi gli ultimi 7 giorni (Meta li assesta dopo).
        "inserzioni": lambda: inserzioni.raccogli(
            inserzioni.ACCOUNT, ambiente["META_INSIGHTS_TOKEN"], oggi, cartelle["inserzioni"], http),
        "cloudflare": lambda: cloudflare.raccogli(
            giorni(_inizio(a.da, INIZIO_CF, cartelle["cloudflare"], oggi - dt.timedelta(days=2)), ieri),
            ambiente["CF_ACCOUNT_ID"], ambiente["CF_API_TOKEN"], cartelle["cloudflare"], http),
        # Le elaborazioni di Apple si rileggono da sole (ultimi 5 giorni): --da non serve.
        "app-store": lambda: app_store.raccogli(
            app_store.APP, _token_app_store(ambiente), cartelle["app-store"], http, oggi=oggi),
        # I report di vendita danno le unità dal lancio: la prima volta tutta la storia, poi gli ultimi 5 giorni.
        "vendite": lambda: vendite.raccogli(
            app_store.APP, ambiente["ASC_VENDOR_NUMBER"], _token_app_store(ambiente), cartelle["app-store"], oggi),
    }
    esito = {}
    for fonte, lavoro in lavori.items():
        if not all(ambiente.get(s) for s in SEGRETI[fonte]):
            esito[fonte] = "saltata: mancano i segreti"
            continue
        try:
            # Nell'esito solo "ok": così una nuova raccolta senza novità non cambia il file.
            print(f"{fonte}: {len(lavoro())} file aggiornati")
            esito[fonte] = "ok"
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
