# Pagina pubblica dei numeri (docs/index.html, servita da GitHub Pages): rigenerata a ogni raccolta dai file di dati/.
import csv
import datetime as dt
import glob
import json
import os
import re

from analisi import consigli as regole
from analisi import google, periodi, sito, social
from raccolta import vendite
from raccolta.comune import leggi_json, stessa_voce

INIZIO = dt.date(2026, 11, 22)  # primo giorno di Search Console
MODELLO = os.path.join(os.path.dirname(__file__), "cruscotto.html")
SOGLIE = os.path.join(os.path.dirname(__file__), "soglie.json")
TEMI = os.path.join(os.path.dirname(__file__), "temi.json")
SOCIAL = ("facebook.com", "instagram.com")  # provenienze: anche m.facebook.com, l.instagram.com…
TIPI = {"FEED": "post", "CAROUSEL_ALBUM": "carosello", "REELS": "reel"}
SITO_SOCIAL = "https://arriva-to.it/social/"
TIPI_CODA = {"feed": "post", "carousel": "carosello", "reel": "reel"}
IMMAGINE = re.compile(r"^img/[A-Za-z0-9._-]+\.(jpg|jpeg|png)$")


def _dalla_coda(coda):
    """Per ogni post della coda: la miniatura (sul nostro sito, non su Instagram: quei link scadono) e il titolo."""
    out = {}
    for p in coda or []:
        if not isinstance(p, dict) or not isinstance(p.get("id"), str):
            continue
        img = p.get("cover") or p.get("image") or (p.get("images") or [None])[0]
        prima = str(p.get("caption") or "").strip().split("\n")[0]
        out[p["id"]] = {"immagine": SITO_SOCIAL + img if isinstance(img, str) and IMMAGINE.match(img) else None,
                        "titolo": _titolo(prima), "_prima": prima}
        if p.get("type") in TIPI_CODA:  # Instagram chiama FEED anche i caroselli: la coda sa cos'erano
            out[p["id"]]["tipo"] = TIPI_CODA[p["type"]]
    return out


def _titolo(riga, n=70):
    """La prima frase della didascalia, accorciata a parola intera."""
    riga = re.split(r"(?<=[.!?])\s", riga, maxsplit=1)[0].rstrip(".")
    if len(riga) <= n:
        return riga
    return riga[:n].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def _giorni(fino_a):
    n = (fino_a - INIZIO).days + 1
    return [INIZIO + dt.timedelta(days=i) for i in range(max(n, 0))]


def _sponsorizzati(post, campagne):
    """Segna i post spinti da un'inserzione. Meta chiama la campagna «Post di Instagram: <inizio della didascalia>...»:
    tra i post che iniziano così vale l'ultimo uscito prima che la campagna partisse."""
    for c in campagne:
        m = re.match(r"^Post di Instagram:\s*(.+?)(\.\.\.|…)?$", c["campagna"])
        if not m or len(m.group(1)) < 10:
            continue
        prima = [p for p in post if p["_prima"].startswith(m.group(1)) and p["pubblicato"] <= c["dal"]]
        if prima:
            max(prima, key=lambda p: p["pubblicato"])["sponsorizzato"] = True


def _post(cartella, coda=None, campagne=(), temi=()):
    extra = _dalla_coda(coda)
    out = []
    for p in social.carica(cartella):
        if p.get("tipo") == "STORY" or not p.get("misure"):
            continue
        giorno = max(p["misure"])
        m = p["misure"][giorno]
        out.append({"post": p.get("coda") or p["media_id"], "pubblicato": p["giorno"].isoformat(),
                    "tipo": TIPI.get(p.get("tipo"), "post"), "copertura": m.get("reach"),
                    "visualizzazioni": m.get("views"), "salvati": m.get("saved"), "condivisioni": m.get("shares"),
                    "misurato_il": giorno, "link": p.get("permalink"),
                    **extra.get(p.get("coda"), {"immagine": None, "titolo": None})})
        out[-1].setdefault("_prima", "")
        out[-1]["tema"] = regole.tema(out[-1]["_prima"], temi)
        out[-1]["sponsorizzato"] = False
    _sponsorizzati(out, campagne)
    for r in out:
        del r["_prima"]
    return sorted(out, key=lambda r: r["pubblicato"])


def _pos(v):
    return round(v, 1) if v is not None else None


def _app_store(cartella, giorni):
    """Download nuovi per fonte; download e visite alla scheda per campagna (cioè per sezione del sito)."""
    fonti, campagne = {}, {}
    for g in giorni:
        dl = leggi_json(os.path.join(cartella, "download", f"{g.isoformat()}.json"))
        for r in (dl or {}).get("righe", []):
            if stessa_voce(r.get("Download Type"), "First-time Download"):
                fonti[r.get("Source Type") or "n.d."] = fonti.get(r.get("Source Type") or "n.d.", 0) + r["conteggi"]
        for sotto, campo, filtro in (("download-campagne", "download", ("Download Type", "First-time Download")),
                                     ("scheda-campagne", "viste", ("Event", "Page view"))):
            f = leggi_json(os.path.join(cartella, sotto, f"{g.isoformat()}.json"))
            for r in (f or {}).get("righe", []):
                if stessa_voce(r.get(filtro[0]), filtro[1]) and r.get("Campaign"):
                    c = campagne.setdefault(r["Campaign"], {"campagna": r["Campaign"], "download": 0, "viste": 0})
                    c[campo] += r["conteggi"]
    return {"fonti": [{"fonte": k, "download": v} for k, v in sorted(fonti.items(), key=lambda kv: (-kv[1], kv[0]))],
            "campagne": sorted(campagne.values(), key=lambda c: (-c["download"], -c["viste"], c["campagna"])),
            **_download_dal_lancio(cartella)}


def _google_play(cartella, giorni):
    """Visite alla scheda di Play per provenienza e per campagna (utm_campaign), installazioni e crash negli stessi giorni."""
    fonti, campagne, inst, crash, letti = {}, {}, None, None, []
    for g in giorni:
        k = g.isoformat()
        for r in (leggi_json(os.path.join(cartella, "scheda", f"{k}.json")) or {}).get("righe", []):
            f = fonti.setdefault(r["fonte"], {"fonte": r["fonte"], "visitatori": 0, "installazioni": 0})
            f["visitatori"] += r["visitatori"]
            f["installazioni"] += r["acquisizioni"]
            if r.get("utm_campaign") not in ("", "Other", None):
                c = campagne.setdefault(r["utm_campaign"], {"campagna": r["utm_campaign"], "visitatori": 0, "installazioni": 0})
                c["visitatori"] += r["visitatori"]
                c["installazioni"] += r["acquisizioni"]
        i = leggi_json(os.path.join(cartella, "installazioni", f"{k}.json"))
        if i:
            inst = (inst or 0) + i["installazioni_utente"]
            letti.append(i)
        c = leggi_json(os.path.join(cartella, "crash", f"{k}.json"))
        if c:
            crash = (crash or 0) + c["crash"]
    ultimo = max(letti, key=lambda x: x["data"]) if letti else None
    ordina = lambda d: sorted(d.values(), key=lambda x: (-x["visitatori"], -x["installazioni"], x.get("fonte") or x.get("campagna")))
    return {"fonti": ordina(fonti), "campagne": ordina(campagne), "installazioni": inst, "crash": crash,
            "ultimo": ultimo["data"] if ultimo else None, "attivi": ultimo["dispositivi_attivi"] if ultimo else None}


def _download_dal_lancio(cartella):
    """Primi download giorno per giorno dai report di vendita, dal primo giorno con almeno un download."""
    file = [leggi_json(p) for p in sorted(glob.glob(os.path.join(cartella, "vendite", "????-??-??.json")))]
    serie = [{"data": f["data"], "download": vendite.nuovi(f)} for f in file if f]
    while serie and not serie[0]["download"]:
        serie.pop(0)
    if not serie:
        return {"totale": None, "storia": []}
    # I giorni senza file in mezzo valgono zero: Apple non manda il report quando non c'è stato nessun download.
    per_giorno = {s["data"]: s["download"] for s in serie}
    primo, ultimo = dt.date.fromisoformat(serie[0]["data"]), dt.date.fromisoformat(serie[-1]["data"])
    storia = [{"data": (primo + dt.timedelta(days=k)).isoformat(),
               "download": per_giorno.get((primo + dt.timedelta(days=k)).isoformat(), 0)} for k in range((ultimo - primo).days + 1)]
    return {"totale": sum(s["download"] for s in storia), "storia": storia}


def _per_nome(radice_dati, conteggi, fino_a, n=14):
    """Giorno per giorno, chi ci cerca già per nome: su Google, nell'App Store e seguendo il profilo Instagram."""
    follower = {r["data"]: int(float(r["ig_follower"])) for r in conteggi if r.get("ig_follower")}
    sc, dl = os.path.join(radice_dati, "search-console"), os.path.join(radice_dati, "app-store", "download")
    out = []
    for g in (fino_a - dt.timedelta(days=i) for i in range(n)):
        k = g.isoformat()
        goo = google.per_nome(sc, g)
        f = leggi_json(os.path.join(dl, f"{k}.json"))
        app = None if f is None else sum(r["conteggi"] for r in f.get("righe", [])
                                          if stessa_voce(r.get("Download Type"), "First-time Download") and r.get("Source Type") == "App Store search")
        if goo is None and app is None and follower.get(k) is None:
            continue
        out.append({"data": k, "google": goo["impressioni"] if goo else None, "google_clic": goo["clic"] if goo else None,
                    "app_ricerca": app, "follower": follower.get(k)})
    return out


def _cpc(spesa, clic):
    return round(spesa / clic, 2) if clic else None


def _nome_campagna(n):
    """Nomi automatici di Meta resi leggibili: «[01/12/2026] Promozione di www.fb.com/615…» → «Promozione della Pagina Facebook»."""
    n = re.sub(r"^\[\d{2}/\d{2}/\d{4}\]\s*", "", n or "").strip()
    n = re.sub(r"^Promozione di (www\.)?fb\.com/\d+$", "Promozione della Pagina Facebook", n)
    return n or "Senza nome"


# Le reazioni, i commenti, le condivisioni e i salvataggi che Meta conta su un'inserzione (campo «azioni»).
INTERAZIONI = ("post_reaction", "comment", "post", "onsite_conversion.post_save")


def _verdetto(c, media, s):
    """Come è andata una campagna rispetto alla media, in parole: serve al grafico del costo per clic."""
    if c["clic"] == 0 and c.get("interazioni"):
        return "cercava interazioni, non clic"  # un post messo in evidenza per i «mi piace»: i clic non la misurano
    if c["clic"] == 0:
        return "nessun clic" if c["spesa"] >= s["ads_spesa_min"] else "ha speso troppo poco"
    if c["clic"] < s["ads_clic_min"] or not media:
        return "troppo pochi clic"
    return "costa meno della media" if c["cpc"] <= media else "costa più della media"


def _risultato(c):
    """Che cosa ha portato un'inserzione, nella misura che le spetta: clic verso il sito, clic verso la Pagina
    o il profilo, oppure interazioni. Il costo è la spesa divisa per quel numero."""
    if c["clic_link"]:
        tipo, n = ("pagina" if c["verso_pagina"] else "sito"), c["clic_link"]
    elif c["interazioni"]:
        tipo, n = "interazioni", c["interazioni"]
    else:
        return {"tipo": None, "n": 0, "costo": None}
    return {"tipo": tipo, "n": n, "costo": round(c["spesa"] / n, 2)}


def _inserzioni(cartella, giorni, soglie=None):
    """Inserzioni Meta: totali per campagna e i 7 giorni fino all'ultimo con dati, con il costo per clic."""
    # Tutti i giorni salvati, anche prima dell'inizio della pagina: le inserzioni possono essere più vecchie.
    fino = giorni[-1].isoformat() if giorni else ""
    file = [f for f in (leggi_json(p) for p in sorted(glob.glob(os.path.join(cartella, "????-??-??.json"))))
            if f and f.get("righe") and f["data"] <= fino]
    camp, valuta = {}, ""
    for f in file:
        valuta = f.get("valuta") or valuta
        for r in f["righe"]:
            nome = _nome_campagna(r["campagna"])
            c = camp.setdefault(nome, {"campagna": nome, "spesa": 0.0, "impressioni": 0, "clic": 0,
                                                "clic_link": 0, "interazioni": 0, "dal": f["data"], "al": f["data"],
                                                "verso_pagina": bool(VERSO_LA_PAGINA.match(r["campagna"] or ""))})
            for k in ("spesa", "impressioni", "clic", "clic_link"):
                c[k] += r.get(k, 0)
            c["interazioni"] += sum((r.get("azioni") or {}).get(a, 0) for a in INTERAZIONI)
            c["al"] = f["data"]
    campagne = []
    media = _cpc(sum(c["spesa"] for c in camp.values()), sum(c["clic"] for c in camp.values()))
    for c in camp.values():
        c["spesa"] = round(c["spesa"], 2)
        campagne.append({**c, "cpc": _cpc(c["spesa"], c["clic"]), "risultato": _risultato(c)})
        if soglie:
            campagne[-1]["verdetto"] = _verdetto(campagne[-1], media, soglie)
    sette = None
    if file:
        ultimo = dt.date.fromisoformat(file[-1]["data"])
        dentro = [f for f in file if dt.date.fromisoformat(f["data"]) > ultimo - dt.timedelta(days=7)]
        spesa = round(sum(r["spesa"] for f in dentro for r in f["righe"]), 2)
        clic = sum(r["clic"] for f in dentro for r in f["righe"])
        sette = {"dal": dentro[0]["data"], "al": dentro[-1]["data"], "spesa": spesa, "clic": clic,
                 "impressioni": sum(r["impressioni"] for f in dentro for r in f["righe"]), "cpc": _cpc(spesa, clic)}
    return {"valuta": valuta, "sette": sette, "media_cpc": media,
            "giorni": [{"data": f["data"], "spesa": round(sum(r.get("spesa", 0) for r in f["righe"]), 2)} for f in file],
            "campagne": sorted(campagne, key=lambda c: (-c["spesa"], c["campagna"]))}


SOMME = {"google_impressioni": "google_impressioni", "google_clic": "google_clic", "sito_visite": "sito_visite",
         "sito_pagine_viste": "sito_pagine_viste", "ig_visite_profilo": "ig_visite_profilo", "ig_tocchi_link": "ig_tocchi_link",
         "app_download": "app_primi_download", "app_viste": "app_viste_scheda",
         "play_download": "play_installazioni", "play_viste": "play_visite_scheda"}


def _serie(conteggi, colonna):
    return [(dt.date.fromisoformat(r["data"]), float(r[colonna]) if r.get(colonna) not in ("", None) else None) for r in conteggi]


def _intero(p):
    """I conteggi sono interi: 454, non 454.0."""
    for k in ("valore", "prima"):
        if p and p.get(k) is not None:
            p[k] = int(p[k])
    return p


def _periodi(conteggi, cartella_ads, fino_a):
    """Per 7 e 28 giorni: ogni numero in alto nella pagina con il confronto sul periodo prima."""
    spesa, clic = [], []
    for percorso in sorted(glob.glob(os.path.join(cartella_ads, "????-??-??.json"))):
        f = leggi_json(percorso)
        if f and f.get("righe") and f["data"] <= fino_a.isoformat():
            g = dt.date.fromisoformat(f["data"])
            spesa.append((g, sum(r.get("spesa", 0) for r in f["righe"])))
            clic.append((g, sum(r.get("clic", 0) for r in f["righe"])))
    out = {}
    for n in (7, 28):
        p = {k: _intero(periodi.periodo(_serie(conteggi, col), n)) for k, col in SOMME.items()}
        p["ig_follower"] = _intero(periodi.livello(_serie(conteggi, "ig_follower"), n))
        p["ads_spesa"], p["ads_clic"] = periodi.periodo(spesa, n), _intero(periodi.periodo(clic, n))
        p["ads_cpc"] = periodi.rapporto(p["ads_spesa"], p["ads_clic"])
        out[str(n)] = p
    return out


# Le campagne «Promozione di …» che Meta crea dal pulsante «Promuovi» portano alla Pagina Facebook o al profilo
# Instagram, non al sito: i loro clic sul link non si contano tra quelli che dovrebbero arrivare ad arriva-to.it.
VERSO_LA_PAGINA = re.compile(r"^(\[\d{2}/\d{2}/\d{4}\]\s*)?Promozione di ")


def _ads_giorno(cartella, giorno):
    """Le inserzioni di un giorno: quante volte sono state viste (tutte) e i clic sul link che portano al sito."""
    f = leggi_json(os.path.join(cartella, f"{giorno.isoformat()}.json"))
    righe = (f or {}).get("righe") or []
    if not righe:
        return None
    return {"impressioni": sum(r.get("impressioni", 0) for r in righe),
            "clic_link": sum(r.get("clic_link", 0) for r in righe if not VERSO_LA_PAGINA.match(r.get("campagna") or ""))}


def _visite_per_provenienza(cartella_sito, giorni):
    """Le visite al sito divise per provenienza; None se in quei giorni il sito non ha dati."""
    if not cartella_sito or not sito.totali(cartella_sito, giorni)["giorni"]:
        return None
    prov = sito.per_provenienza(cartella_sito, giorni)
    da_google = sum(v for k, v in prov.items() if k.startswith(("google.", "www.google.")))
    da_social = sum(v for k, v in prov.items() if k.endswith(SOCIAL))
    return [{"fonte": "google", "valore": da_google, "nome": "da Google"},
            {"fonte": "instagram", "valore": da_social, "nome": "da Facebook e Instagram"},
            {"fonte": "sito", "valore": sum(prov.values()) - da_google - da_social, "nome": "dirette e altre"}]


def _imbuto(conteggi, cartella_ads, fino_a, n, cartella_sito=None):
    """Cinque passi negli stessi n giorni, per fonte. None = quella fonte non ha dati in quei giorni (non zero)."""
    giorni = [fino_a - dt.timedelta(days=i) for i in range(n)]
    dentro = [r for r in conteggi if dt.date.fromisoformat(r["data"]) in giorni]
    ads = [a for a in (_ads_giorno(cartella_ads, g) for g in giorni) if a]
    visite = _visite_per_provenienza(cartella_sito, giorni)

    def col(c):
        v = [float(r[c]) for r in dentro if r.get(c) not in ("", None)]
        return int(sum(v)) if v else None

    def da_ads(k):
        return sum(a[k] for a in ads) if ads else None

    passi = [("Ci hanno visto", [("google", col("google_impressioni")), ("instagram", col("ig_copertura")), ("inserzioni", da_ads("impressioni"))]),
             ("Hanno cliccato", [("google", col("google_clic")), ("instagram", col("ig_visite_profilo")), ("inserzioni", da_ads("clic_link"))]),
             ("Visite al sito", [("sito", col("sito_visite"))]),
             ("Scheda negli store", [("app", col("app_viste_scheda")), ("play", col("play_visite_scheda"))]),
             ("Download nuovi", [("app", col("app_primi_download")), ("play", col("play_installazioni"))])]
    out = [{"passo": nome, "parti": [{"fonte": f, "valore": v} for f, v in parti],
            "totale": sum(v for _, v in parti if v is not None) if any(v is not None for _, v in parti) else None}
           for nome, parti in passi]
    out[1]["parti"][1]["nome"] = "visite al profilo Instagram"
    out[1]["parti"][2]["nome"] = "clic delle inserzioni verso il sito"
    # Chi clicca e chi visita non sono le stesse persone (più di metà delle visite non ha provenienza):
    # tra questi due passi la pagina non scrive «ne restano N su 100».
    out[2]["senza_confronto"] = True
    if visite:
        out[2]["parti"], out[2]["totale"] = visite, sum(v["valore"] for v in visite)
    return {"dal": giorni[-1].isoformat(), "al": fino_a.isoformat(), "passi": out}


def _destinazione(radice_dati, fino_a, n=7):
    """Clic pagati sui link e visite al sito da Facebook e Instagram, solo nei giorni in cui il sito ha dati."""
    cf, ads = os.path.join(radice_dati, "cloudflare"), os.path.join(radice_dati, "inserzioni")
    giorni = [g for g in (fino_a - dt.timedelta(days=i) for i in range(n)) if os.path.exists(os.path.join(cf, f"{g.isoformat()}.json"))]
    if not giorni:
        return None
    visite = sum(v for k, v in sito.per_provenienza(cf, giorni).items() if k.endswith(SOCIAL))
    clic = sum((_ads_giorno(ads, g) or {"clic_link": 0})["clic_link"] for g in giorni)
    return {"clic_link": clic, "visite": visite, "giorni_sito": len(giorni), "dal": min(giorni), "al": max(giorni)}


def _contesto(radice_dati, oggi, coda, ads, post, per):
    ieri = oggi - dt.timedelta(days=1)
    g28 = [ieri - dt.timedelta(days=i) for i in range(28)]
    sc = os.path.join(radice_dati, "search-console")
    vp, tl, cpc = per["7"]["ig_visite_profilo"], per["7"]["ig_tocchi_link"], per["28"]["ads_cpc"]
    return {"campagne": ads["campagne"], "cpc_account": cpc["valore"] if cpc else None,
            "destinazione": _destinazione(radice_dati, ieri), "coda": coda,
            "ricerche28": google.per_query(sc, g28), "pagine28": google.per_pagina(sc, g28), "post": post,
            "profilo": {"visite": vp["valore"], "tocchi": tl["valore"] if tl else 0} if vp else None}


def dati(radice_dati, oggi, coda=None):
    giorni = _giorni(oggi - dt.timedelta(days=1))
    try:
        with open(os.path.join(radice_dati, "conteggi.csv"), encoding="utf-8") as f:
            conteggi = list(csv.DictReader(f))
    except FileNotFoundError:  # prima raccolta non ancora fatta
        conteggi = []
    sc = os.path.join(radice_dati, "search-console")
    pagine = sorted(google.per_pagina(sc, giorni).items(), key=lambda kv: (-kv[1]["impressioni"], kv[0]))
    ricerche = sorted(google.per_query(sc, giorni).items(), key=lambda kv: (-kv[1]["impressioni"], kv[0]))
    prov = sorted(sito.per_provenienza(os.path.join(radice_dati, "cloudflare"), giorni).items(), key=lambda kv: (-kv[1], kv[0]))
    ai = sorted(sito.per_assistente(os.path.join(radice_dati, "cloudflare"), giorni).items(), key=lambda kv: (-kv[1], kv[0]))
    ieri = oggi - dt.timedelta(days=1)
    cartella_ads = os.path.join(radice_dati, "inserzioni")
    soglie = leggi_json(SOGLIE)
    ads = _inserzioni(cartella_ads, giorni, soglie)
    post = _post(os.path.join(radice_dati, "instagram"), coda, ads["campagne"], leggi_json(TEMI) or [])
    per = _periodi(conteggi, cartella_ads, ieri)
    contesto = _contesto(radice_dati, oggi, coda, ads, post, per)

    def vicina(q):  # la stessa soglia della regola «google-vicina», sui 28 giorni
        v = contesto["ricerche28"].get(q)
        return bool(v and v["impressioni"] >= soglie["query_min_28g"] and v["posizione"] is not None
                    and soglie["vicina_da"] <= v["posizione"] <= soglie["vicina_a"])
    return {
        "giorni": conteggi,
        "post": post,
        "consigli": regole.consigli(contesto, soglie, oggi),
        "temi": regole.temi_tabella(contesto, soglie, oggi),
        "rubriche": leggi_json(TEMI) or [],  # la pagina riconosce con le stesse regole la rubrica dei post in programma
        "imbuto": {str(n): _imbuto(conteggi, cartella_ads, ieri, n, os.path.join(radice_dati, "cloudflare")) for n in (7, 28)},
        "prov": [{"provenienza": k, "visite": v} for k, v in prov],
        "ai": [{"assistente": k, "visite": v} for k, v in ai],
        "app": _app_store(os.path.join(radice_dati, "app-store"), giorni),
        "play": _google_play(os.path.join(radice_dati, "google-play"), giorni),
        "ads": ads,
        "pag": [{"pagina": k, "impressioni": v["impressioni"], "clic": v["clic"], "posizione_media": _pos(v["posizione"])}
                for k, v in pagine[:30]],
        "ricerche": [{"ricerca": k, "impressioni": v["impressioni"], "clic": v["clic"], "posizione_media": _pos(v["posizione"]),
                      "pagina": v["pagina"], "vicina": vicina(k)} for k, v in ricerche[:40]],
        "periodi": per,
        "nome": _per_nome(radice_dati, conteggi, ieri),
        "aggiornato": oggi.isoformat(),
    }


def scrivi(radice_dati, percorso, oggi, coda=None, errori=None):
    """Scrive la pagina; True se il contenuto è cambiato. In `errori` (una lista) finiscono le regole dei consigli che si sono rotte."""
    with open(MODELLO, encoding="utf-8") as f:
        modello = f.read()
    # "</" spezzato: nessun testo raccolto può chiudere lo <script> della pagina.
    d = dati(radice_dati, oggi, coda)
    if errori is not None:
        errori.extend(d["consigli"].pop("errori"))
    blocco = "const D = " + json.dumps(d, ensure_ascii=False).replace("</", "<\\/") + ";"
    testo = modello.replace("/*DATI*/", blocco)
    if os.path.exists(percorso):
        with open(percorso, encoding="utf-8") as f:
            if f.read() == testo:
                return False
    os.makedirs(os.path.dirname(percorso) or ".", exist_ok=True)
    with open(percorso, "w", encoding="utf-8") as f:
        f.write(testo)
    return True
