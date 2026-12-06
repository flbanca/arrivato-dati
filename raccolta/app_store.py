# App Store Connect, Analytics Reports API: download e visite alla scheda dello Store, per giorno.
# Numeri aggregati da Apple (i report «Detailed» aggiungono un piccolo rumore e tolgono le righe con meno di 5
# persone). Chiave con ruolo «Sales and Reports»; la richiesta ONGOING si crea una volta con una chiave Admin
# (workflow «Richiesta report App Store»). Documentazione: «Downloading Analytics Reports» e
# «Data Completeness and Corrections» su developer.apple.com.
import base64
import csv
import datetime as dt
import gzip
import io
import json
import os
import subprocess
import tempfile
import time
import urllib.parse
import urllib.request

from .comune import UA, ErroreFonte, http_json, leggi_json, scrivi_json

BASE = "https://api.appstoreconnect.apple.com"
APP = "6833643923"
DURATA = 1200  # Apple non accetta token che scadono più di 20 minuti dopo
GIORNI_DI_NUOVO = 5  # Apple completa i dati in 2-3 giorni: si rileggono le elaborazioni recenti
# chiave -> (categoria, parola nel nome, suffisso, colonne per cui sommare)
REPORT = {
    "download": ("COMMERCE", "Download", "Standard", ["Download Type", "Source Type", "Device"]),
    "download-campagne": ("COMMERCE", "Download", "Detailed", ["Campaign", "Download Type"]),
    "scheda": ("APP_STORE_ENGAGEMENT", "Discovery and Engagement", "Standard", ["Event", "Source Type"]),
    "scheda-campagne": ("APP_STORE_ENGAGEMENT", "Discovery and Engagement", "Detailed", ["Campaign", "Event"]),
}
NOME_WORKFLOW = "Richiesta report App Store"


def _b64(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def raw_da_der(der):
    """Firma ECDSA da DER (quella di openssl) a r||s di 32 byte ciascuno (quella dei JWT ES256)."""
    if len(der) < 8 or der[0] != 0x30:
        raise ErroreFonte("firma ES256 non valida")
    i, interi = 2, []
    for _ in range(2):
        if der[i] != 0x02:
            raise ErroreFonte("firma ES256 non valida")
        n = der[i + 1]
        interi.append(int.from_bytes(der[i + 2:i + 2 + n], "big"))
        i += 2 + n
    return b"".join(x.to_bytes(32, "big") for x in interi)


def der_da_raw(raw):
    def intero(b):
        b = b.lstrip(b"\x00") or b"\x00"
        if b[0] & 0x80:
            b = b"\x00" + b
        return bytes([0x02, len(b)]) + b
    corpo = intero(raw[:32]) + intero(raw[32:])
    return bytes([0x30, len(corpo)]) + corpo


def jwt_firmato(chiave_pem, key_id, issuer, ora):
    testa = _b64(json.dumps({"alg": "ES256", "kid": key_id, "typ": "JWT"}).encode())
    corpo = _b64(json.dumps({"iss": issuer, "iat": ora, "exp": ora + DURATA, "aud": "appstoreconnect-v1"}).encode())
    fd, nome = tempfile.mkstemp(suffix=".p8")  # 0600: solo questo processo
    try:
        with os.fdopen(fd, "w") as f:
            f.write(chiave_pem)
        der = subprocess.run(["openssl", "dgst", "-sha256", "-sign", nome],
                             input=f"{testa}.{corpo}".encode(), capture_output=True, check=True).stdout
    except subprocess.CalledProcessError as e:
        raise ErroreFonte(f"firma del token App Store non riuscita: {e.stderr.decode(errors='replace')[:200]}") from None
    finally:
        os.unlink(nome)
    return f"{testa}.{corpo}.{_b64(raw_da_der(der))}"


def token(ambiente, ora=None):
    return jwt_firmato(ambiente["ASC_PRIVATE_KEY"], ambiente["ASC_KEY_ID"], ambiente["ASC_ISSUER_ID"], int(ora or time.time()))


def scarica_file(url):
    # URL già firmati da Apple: niente token, che non deve uscire dal dominio dell'API.
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.read()
    except OSError as e:
        raise ErroreFonte(f"download di un report App Store non riuscito: {type(e).__name__}") from None


def _get(url, tok, http):
    return http(url, intestazioni={"Authorization": f"Bearer {tok}"})


def _tutte(url, tok, http):
    voci = []
    while url:
        r = _get(url, tok, http)
        voci += r.get("data", [])
        url = (r.get("links") or {}).get("next")
    return voci


def _richiesta_attiva(app, tok, http):
    q = urllib.parse.urlencode({"filter[accessType]": "ONGOING"})
    for r in _tutte(f"{BASE}/v1/apps/{app}/analyticsReportRequests?{q}", tok, http):
        a = r.get("attributes", {})
        if a.get("accessType") == "ONGOING" and not a.get("stoppedDueToInactivity"):
            return r["id"]
    return None


def richiedi(app, tok, http=http_json):
    """Crea la richiesta ONGOING se non c'è già. Serve una chiave Admin; si usa una volta sola."""
    attiva = _richiesta_attiva(app, tok, http)
    if attiva:
        return attiva
    corpo = {"data": {"type": "analyticsReportRequests", "attributes": {"accessType": "ONGOING"},
                      "relationships": {"app": {"data": {"type": "apps", "id": app}}}}}
    r = http(f"{BASE}/v1/analyticsReportRequests", metodo="POST", dati=corpo, intestazioni={"Authorization": f"Bearer {tok}"})
    return r["data"]["id"]


def scegli_report(report):
    scelti = {}
    for chiave, (categoria, parola, suffisso, _) in REPORT.items():
        for r in report:
            a = r.get("attributes", {})
            nome = a.get("name", "")
            if a.get("category") == categoria and parola in nome and nome.endswith(suffisso):
                scelti[chiave] = r["id"]
                break
    return scelti


def leggi_segmento(dati):
    if dati[:2] == b"\x1f\x8b":
        dati = gzip.decompress(dati)
    testo = dati.decode("utf-8-sig")
    separatore = "\t" if "\t" in testo.split("\n", 1)[0] else ","
    return list(csv.DictReader(io.StringIO(testo), delimiter=separatore))


def _numero(v):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return 0


def aggrega(righe, colonne):
    """Per giorno (colonna Date): somma Counts (e Unique Counts, se c'è) per combinazione di colonne."""
    giorni = {}
    for r in righe:
        data = (r.get("Date") or "").strip()
        if not data:
            continue
        chiave = tuple((c, (r.get(c) or "").strip()) for c in colonne)
        t = giorni.setdefault(data, {}).setdefault(chiave, {})
        t["conteggi"] = t.get("conteggi", 0) + _numero(r.get("Counts"))
        if "Unique Counts" in r:
            t["unici"] = t.get("unici", 0) + _numero(r.get("Unique Counts"))
    out = {}
    for data, gruppi in giorni.items():
        out[data] = sorted(({**dict(k), **v} for k, v in gruppi.items()),
                           key=lambda x: tuple(x.get(c, "") for c in colonne))
    return out


def raccogli(app, tok, cartella, http=http_json, scarica=scarica_file, oggi=None):
    oggi = oggi or dt.date.today()
    richiesta = _richiesta_attiva(app, tok, http)
    if not richiesta:
        raise ErroreFonte(f"nessuna richiesta di report ONGOING attiva: lancia una volta il workflow «{NOME_WORKFLOW}» "
                          "con la chiave Admin")
    report = _tutte(f"{BASE}/v1/analyticsReportRequests/{richiesta}/reports?limit=200", tok, http)
    scrivi_json(os.path.join(cartella, "report.json"),
                {"report": sorted(r.get("attributes", {}).get("name", "") for r in report)})
    scritti = []
    for chiave, rid in scegli_report(report).items():
        colonne = REPORT[chiave][3]
        sotto = os.path.join(cartella, chiave)
        prima_volta = not (os.path.isdir(sotto) and os.listdir(sotto))
        limite = None if prima_volta else (oggi - dt.timedelta(days=GIORNI_DI_NUOVO)).isoformat()
        q = urllib.parse.urlencode({"filter[granularity]": "DAILY", "limit": 200})
        istanze = _tutte(f"{BASE}/v1/analyticsReports/{rid}/instances?{q}", tok, http)
        istanze = sorted((i for i in istanze if limite is None or i["attributes"]["processingDate"] >= limite),
                         key=lambda i: i["attributes"]["processingDate"])
        for ist in istanze:
            elaborato = ist["attributes"]["processingDate"]
            righe = []
            for seg in _tutte(f"{BASE}/v1/analyticsReportInstances/{ist['id']}/segments", tok, http):
                a = seg["attributes"]
                dati = scarica(a["url"])
                if a.get("sizeInBytes") and len(dati) != a["sizeInBytes"]:
                    raise ErroreFonte(f"report App Store {chiave} del {elaborato}: file incompleto")
                righe += leggi_segmento(dati)
            for data, gruppi in aggrega(righe, colonne).items():
                percorso = os.path.join(sotto, f"{data}.json")
                vecchio = leggi_json(percorso)
                # Un'elaborazione più recente sostituisce le precedenti per lo stesso giorno: mai sommarle.
                if vecchio and vecchio.get("elaborato", "") > elaborato:
                    continue
                if scrivi_json(percorso, {"data": data, "elaborato": elaborato, "righe": gruppi}):
                    scritti.append(percorso)
    return scritti
