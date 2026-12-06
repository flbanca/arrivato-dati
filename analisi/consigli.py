# Consigli della pagina: regole fisse sui dati raccolti, niente AI. A parità di dati escono sempre gli stessi.
# Ogni regola ha un minimo di dati: sotto quello non consiglia niente e finisce tra le regole in attesa.
import datetime as dt
import statistics

from analisi import social

GIORNI = ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"]
ALTRI = "Altri post"  # i post che non rientrano in un tema: un gruppo misto, non si confronta


def _eur(v):
    return f"{v:.2f}".replace(".", ",") + " €"


def _n(v):
    return f"{v:,}".replace(",", ".")


def _gm(d):
    return f"{d.day}/{d.month}"


def _pos(v):
    return f"{v:.1f}".replace(".", ",")


def tema(prima_riga, temi):
    """Il tema di un post dall'inizio della didascalia; i temi sono in temi.json."""
    for t in temi:
        if any((prima_riga or "").startswith(i) for i in t["inizia_con"]):
            return t["tema"]
    return ALTRI


def _attive(c, oggi, s):
    da = (oggi - dt.timedelta(days=s["ads_giorni_attiva"])).isoformat()
    return [x for x in c.get("campagne") or [] if x["al"] >= da]


def ads_ferma(c, s, oggi):
    attive = _attive(c, oggi, s)
    if not attive:
        return f"nessuna inserzione negli ultimi {s['ads_giorni_attiva']} giorni"
    sopra = [x for x in attive if x["spesa"] >= s["ads_spesa_min"]]
    if not sopra:
        return f"nessuna inserzione in corso sopra {_eur(s['ads_spesa_min'])} di spesa"
    media = c.get("cpc_account")
    care = [x for x in sopra if x["clic"] == 0 or (media and x["cpc"] >= round(s["ads_cpc_caro"] * media, 2))]
    if not care:
        return None
    x = max(care, key=lambda x: (x["spesa"], x["campagna"]))
    numeri = f"{_eur(x['spesa'])} spesi, 0 clic." if x["clic"] == 0 else \
        f"{_eur(x['cpc'])} per clic, la media è {_eur(media)}."
    return {"fonte": "inserzioni", "titolo": f"Ferma l'inserzione «{x['campagna']}»", "numeri": numeri}


def ads_destinazione(c, s, oggi):
    d = c.get("destinazione")
    if not d or d["giorni_sito"] < s["sito_giorni_min"]:
        return f"servono {s['sito_giorni_min']} giorni di visite al sito insieme alle inserzioni"
    if d["clic_link"] < s["ads_link_min"]:
        return f"meno di {s['ads_link_min']} clic pagati sui link"
    if d["clic_link"] < s["ads_link_per_visita"] * d["visite"]:
        return None
    return {"fonte": "inserzioni", "titolo": "Controlla dove portano le inserzioni",
            "numeri": f"{_n(d['clic_link'])} clic pagati sui link, {_n(d['visite'])} visite al sito da Facebook e Instagram "
                      f"({_gm(d['dal'])}–{_gm(d['al'])})."}


def ads_sposta(c, s, oggi):
    media, tutte = c.get("cpc_account"), c.get("campagne") or []
    if len(tutte) < 2 or not media:
        return "servono almeno 2 inserzioni con dei clic"
    if isinstance(ads_destinazione(c, s, oggi), dict):  # clic che non arrivano: un costo per clic basso non dice niente
        return "prima va chiarito dove portano i clic"
    buone = [x for x in _attive(c, oggi, s) if x["clic"] >= s["ads_clic_min"]]
    if not buone:
        return f"nessuna inserzione in corso con almeno {s['ads_clic_min']} clic"
    x = min(buone, key=lambda x: (x["cpc"], x["campagna"]))
    if x["cpc"] > round(s["ads_cpc_buono"] * media, 2):
        return None
    return {"fonte": "inserzioni", "titolo": f"Sposta la spesa su «{x['campagna']}»",
            "numeri": f"{_eur(x['cpc'])} per clic, la media è {_eur(media)}."}


def coda_da_approvare(c, s, oggi):
    if c.get("coda") is None:
        return "la coda dei post non si è letta"
    l = social.da_approvare(c["coda"], oggi, s["coda_giorni_approvare"])
    if not l:
        return None
    p = l[0]
    quando = "oggi" if p["giorno"] == oggi else "domani" if p["giorno"] == oggi + dt.timedelta(days=1) \
        else f"{GIORNI[p['giorno'].weekday()]} {p['giorno'].day}"
    quanti = "1 post" if len(l) == 1 else f"{len(l)} post"
    return {"fonte": "calendario", "titolo": f"Approva {quanti}",
            "numeri": f"{'Esce' if len(l) == 1 else 'Il primo esce'} {quando} alle {p['ora']}."}


def coda_corta(c, s, oggi):
    if c.get("coda") is None:
        return "la coda dei post non si è letta"
    fine = oggi + dt.timedelta(days=s["coda_giorni"])
    n = 0
    for p in c["coda"]:
        if p.get("type") == "story" or p.get("status") != "scheduled":
            continue
        try:
            giorno = dt.datetime.fromisoformat(p["publish_at"]).astimezone(social.ROMA).date()
        except (KeyError, TypeError, ValueError):
            continue
        n += oggi <= giorno < fine
    if n >= s["coda_post_min"]:
        return None
    return {"fonte": "calendario", "titolo": "Prepara altri post",
            "numeri": f"Nei prossimi {s['coda_giorni']} giorni {'ce n’è 1' if n == 1 else f'ce ne sono {n}'} in programma."}


def google_vicina(c, s, oggi):
    sopra = {q: v for q, v in (c.get("ricerche28") or {}).items() if v["impressioni"] >= s["query_min_28g"]}
    if not sopra:
        return f"nessuna ricerca sopra {s['query_min_28g']} volte in 28 giorni"
    vicine = {q: v for q, v in sopra.items() if v["posizione"] is not None and s["vicina_da"] <= v["posizione"] <= s["vicina_a"]}
    if not vicine:
        return None
    q, v = max(vicine.items(), key=lambda kv: (kv[1]["impressioni"], kv[0]))
    return {"fonte": "google", "titolo": f"Porta tra le prime tre la ricerca «{q}»",
            "numeri": f"Comparsa {_n(v['impressioni'])} volte in posizione {_pos(v['posizione'])}, {_n(v['clic'])} clic. "
                      f"La pagina è {v['pagina']}."}


def google_titolo(c, s, oggi):
    sopra = {p: v for p, v in (c.get("pagine28") or {}).items() if v["impressioni"] >= s["impressioni_min_28g"]}
    if not sopra:
        return f"nessuna pagina sopra {s['impressioni_min_28g']} volte in 28 giorni"
    deboli = {p: v for p, v in sopra.items()
              if v["posizione"] is not None and v["posizione"] <= s["titolo_posizione"] and v["ctr"] < s["ctr_basso"]}
    if not deboli:
        return None
    p, v = max(deboli.items(), key=lambda kv: (kv[1]["impressioni"], kv[0]))
    return {"fonte": "google", "titolo": f"Riscrivi titolo e descrizione di {p}",
            "numeri": f"Posizione {_pos(v['posizione'])}, {_n(v['clic'])} clic su {_n(v['impressioni'])} volte."}


def _temi(c, s, oggi):
    """Mediana della copertura per tema e di tutti i post, senza gli sponsorizzati e senza quelli troppo recenti."""
    da, a = oggi - dt.timedelta(days=s["post_finestra_giorni"]), oggi - dt.timedelta(days=s["post_eta_giorni"])
    validi = [p for p in c.get("post") or [] if not p.get("sponsorizzato") and p.get("copertura") is not None
              and da <= dt.date.fromisoformat(p["pubblicato"]) <= a]
    gruppi = {}
    for p in validi:
        gruppi.setdefault(p.get("tema") or ALTRI, []).append(p["copertura"])
    temi = {t: statistics.median(v) for t, v in gruppi.items() if t != ALTRI and len(v) >= s["tema_post_min"]}
    return temi, (statistics.median(p["copertura"] for p in validi) if validi else None)


def temi_tabella(c, s, oggi):
    """Per il grafico: ogni tema con quanti post conta e la mediana della copertura, più la mediana di tutti."""
    da, a = oggi - dt.timedelta(days=s["post_finestra_giorni"]), oggi - dt.timedelta(days=s["post_eta_giorni"])
    validi = [p for p in c.get("post") or [] if not p.get("sponsorizzato") and p.get("copertura") is not None
              and da <= dt.date.fromisoformat(p["pubblicato"]) <= a]
    gruppi = {}
    for p in validi:
        gruppi.setdefault(p.get("tema") or ALTRI, []).append(p["copertura"])
    righe = [{"tema": t, "post": len(v), "mediana": round(statistics.median(v)), "pochi": len(v) < s["tema_post_min"]}
             for t, v in gruppi.items()]
    # Prima i temi con abbastanza post: un post solo non fa una rubrica.
    return {"temi": sorted(righe, key=lambda r: (r["pochi"], -r["mediana"], r["tema"])),
            "tutti": round(statistics.median(p["copertura"] for p in validi)) if validi else None,
            "post": len(validi), "dal": da.isoformat(), "al": a.isoformat()}


def _tema(c, s, oggi, forte):
    temi, tutti = _temi(c, s, oggi)
    if not temi or not tutti:
        return f"nessun tema con {s['tema_post_min']} post di almeno {s['post_eta_giorni']} giorni"
    t, m = (max if forte else min)(temi.items(), key=lambda kv: (kv[1], kv[0]))
    if (forte and m < s["tema_forte"] * tutti) or (not forte and m > s["tema_debole"] * tutti):
        return None
    return {"fonte": "instagram", "titolo": f"Fai più post «{t}»" if forte else f"Cambia formato a «{t}»",
            "numeri": f"Arrivano a {_n(round(m))} persone, la mediana di tutti i post è {_n(round(tutti))}."}


def ig_tema_forte(c, s, oggi):
    return _tema(c, s, oggi, True)


def ig_tema_debole(c, s, oggi):
    return _tema(c, s, oggi, False)


def ig_link(c, s, oggi):
    p = c.get("profilo")
    if not p or p["visite"] < s["profilo_visite_min"]:
        return f"meno di {s['profilo_visite_min']} visite al profilo in 7 giorni"
    if p["tocchi"] >= s["profilo_link_min"] * p["visite"]:
        return None
    return {"fonte": "instagram", "titolo": "Rendi più chiaro il link in bio",
            "numeri": f"{_n(p['visite'])} visite al profilo, {_n(p['tocchi'])} tocchi sul link."}


# L'ordine è quello della pagina: prima i soldi, poi le scadenze, poi le occasioni.
REGOLE = [("ads-ferma", ads_ferma), ("ads-sposta", ads_sposta), ("ads-destinazione", ads_destinazione),
          ("coda-da-approvare", coda_da_approvare), ("coda-corta", coda_corta),
          ("google-vicina", google_vicina), ("google-titolo", google_titolo),
          ("ig-tema-forte", ig_tema_forte), ("ig-tema-debole", ig_tema_debole), ("ig-link", ig_link)]
NOMI = {"ads-ferma": "Inserzione da fermare", "ads-sposta": "Inserzione che rende di più",
        "ads-destinazione": "Clic pagati che non arrivano al sito", "coda-da-approvare": "Post da approvare",
        "coda-corta": "Pochi post in programma", "google-vicina": "Ricerca vicina alle prime tre",
        "google-titolo": "Pagina vista ma poco cliccata", "ig-tema-forte": "Tema che va meglio",
        "ig-tema-debole": "Tema che va peggio", "ig-link": "Link in bio poco toccato"}


def consigli(contesto, soglie, oggi, regole=None):
    """{"consigli": [...], "in_attesa": [...], "errori": [id]}. Una regola che si rompe non ferma le altre."""
    fatti, attesa, errori = [], [], []
    for ident, regola in regole or REGOLE:
        try:
            r = regola(contesto, soglie, oggi)
        except Exception:  # la pagina esce comunque; l'errore va nell'esito e apre una issue
            errori.append(ident)
            attesa.append({"id": ident, "nome": NOMI.get(ident, ident), "motivo": "errore nel calcolo"})
            continue
        if isinstance(r, dict):
            fatti.append({"id": ident, **r})
        elif isinstance(r, str):
            attesa.append({"id": ident, "nome": NOMI.get(ident, ident), "motivo": r})
    return {"consigli": fatti, "in_attesa": attesa, "errori": errori}
