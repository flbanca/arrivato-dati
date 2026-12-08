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


def _posto(v):
    """6,2 → «6º»: nel parlato la posizione media è un posto in classifica."""
    return f"{max(1, round(v))}º"


def _pagina(p):
    return "la home" if p == "/" else p


def _quanti(n, uno, tanti, zero=None):
    """La frase giusta per 0, 1 o più: «è arrivata 1 visita», «sono arrivate 12 visite»."""
    return zero if n == 0 and zero else uno if n == 1 else tanti.format(_n(n))


CODA_NON_LETTA = "Oggi il calendario dei post non si è caricato."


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
        return f"Negli ultimi {s['ads_giorni_attiva']} giorni non c'erano inserzioni attive."
    sopra = [x for x in attive if x["spesa"] >= s["ads_spesa_min"]]
    if not sopra:
        return f"Nessuna inserzione in corso ha speso almeno {_eur(s['ads_spesa_min'])}: è troppo poco per giudicarla."
    media = c.get("cpc_account")
    # Un'inserzione senza clic ma con reazioni e condivisioni cercava interazioni: i clic non la misurano.
    sociali = [x for x in sopra if x["clic"] == 0 and x.get("interazioni")]
    care = [x for x in sopra if x not in sociali
            and (x["clic"] == 0 or (media and x["cpc"] >= round(s["ads_cpc_caro"] * media, 2)))]
    if not care and sociali:
        x = max(sociali, key=lambda x: (x["spesa"], x["campagna"]))
        return (f"L'inserzione «{x['campagna']}» ha speso {_eur(x['spesa'])} senza clic, ma ha raccolto "
                f"{_quanti(x['interazioni'], '1 interazione', '{} interazioni')}: cercava «mi piace» e condivisioni, quindi non la giudichiamo dai clic.")
    if not care:
        return None
    x = max(care, key=lambda x: (x["spesa"], x["campagna"]))
    numeri = f"Ha speso {_eur(x['spesa'])} e non ha portato nessun clic." if x["clic"] == 0 else \
        f"Ogni clic costa {_eur(x['cpc'])}, contro una media di {_eur(media)}."
    return {"fonte": "inserzioni", "titolo": f"Ferma l'inserzione «{x['campagna']}»", "numeri": numeri}


def ads_destinazione(c, s, oggi):
    d = c.get("destinazione")
    if not d or d["giorni_sito"] < s["sito_giorni_min"]:
        return f"Per capire se i clic pagati arrivano al sito servono almeno {s['sito_giorni_min']} giorni di visite."
    if d["clic_link"] < s["ads_link_min"]:
        return f"I clic pagati sui link sono meno di {s['ads_link_min']}: troppo pochi per dire se arrivano al sito."
    if d["clic_link"] < s["ads_link_per_visita"] * d["visite"]:
        return None
    return {"fonte": "inserzioni", "titolo": "Controlla dove portano le inserzioni",
            "numeri": f"Dal {_gm(d['dal'])} al {_gm(d['al'])} abbiamo pagato {_n(d['clic_link'])} clic sui link, ma al sito da "
                      f"Facebook e Instagram {_quanti(d['visite'], 'è arrivata 1 visita', 'sono arrivate {} visite', 'non è arrivata nessuna visita')}."}


def ads_sposta(c, s, oggi):
    media, tutte = c.get("cpc_account"), c.get("campagne") or []
    if len(tutte) < 2 or not media:
        return "Per confrontare le inserzioni tra loro ne servono almeno due con dei clic."
    if isinstance(ads_destinazione(c, s, oggi), dict):  # clic che non arrivano: un costo per clic basso non dice niente
        return "Non diciamo quale inserzione rende di più finché non è chiaro dove portano i clic."
    buone = [x for x in _attive(c, oggi, s) if x["clic"] >= s["ads_clic_min"]]
    if not buone:
        return f"Nessuna inserzione in corso ha almeno {s['ads_clic_min']} clic: sono troppo pochi per confrontarle."
    x = min(buone, key=lambda x: (x["cpc"], x["campagna"]))
    if x["cpc"] > round(s["ads_cpc_buono"] * media, 2):
        return None
    return {"fonte": "inserzioni", "titolo": f"Metti più soldi su «{x['campagna']}»",
            "numeri": f"Ogni clic costa {_eur(x['cpc'])}, contro una media di {_eur(media)}."}


def coda_da_approvare(c, s, oggi):
    if c.get("coda") is None:
        return CODA_NON_LETTA
    l = social.da_approvare(c["coda"], oggi, s["coda_giorni_approvare"])
    if not l:
        return None
    p = l[0]
    quando = "oggi" if p["giorno"] == oggi else "domani" if p["giorno"] == oggi + dt.timedelta(days=1) \
        else f"{GIORNI[p['giorno'].weekday()]} {p['giorno'].day}"
    return {"fonte": "calendario", "titolo": _quanti(len(l), "C'è un post da approvare", "Ci sono {} post da approvare"),
            "numeri": f"{'Esce' if len(l) == 1 else 'Il primo esce'} {quando} alle {p['ora']}."}


def coda_corta(c, s, oggi):
    if c.get("coda") is None:
        return CODA_NON_LETTA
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
            "numeri": f"Per i prossimi {s['coda_giorni']} giorni "
                      f"{_quanti(n, 'c’è un solo post', 'ci sono solo {} post', 'non c’è nessun post')} in programma."}


def google_vicina(c, s, oggi):
    sopra = {q: v for q, v in (c.get("ricerche28") or {}).items() if v["impressioni"] >= s["query_min_28g"]}
    if not sopra:
        return f"Nessuna ricerca ci ha fatto comparire almeno {s['query_min_28g']} volte in quattro settimane."
    vicine = {q: v for q, v in sopra.items() if v["posizione"] is not None and s["vicina_da"] <= v["posizione"] <= s["vicina_a"]}
    if not vicine:
        return None
    q, v = max(vicine.items(), key=lambda kv: (kv[1]["impressioni"], kv[0]))
    return {"fonte": "google", "titolo": f"Porta tra i primi tre risultati la ricerca «{q}»",
            "numeri": f"Google ci ha mostrato {_n(v['impressioni'])} volte, in media al {_posto(v['posizione'])} posto, e "
                      f"{_quanti(v['clic'], 'ha cliccato 1 persona', 'hanno cliccato {} persone', 'non ha cliccato nessuno')}. "
                      f"La pagina che esce è {_pagina(v['pagina'])}."}


def google_titolo(c, s, oggi):
    sopra = {p: v for p, v in (c.get("pagine28") or {}).items() if v["impressioni"] >= s["impressioni_min_28g"]}
    if not sopra:
        return f"Nessuna pagina è comparsa su Google almeno {s['impressioni_min_28g']} volte in quattro settimane."
    deboli = {p: v for p, v in sopra.items()
              if v["posizione"] is not None and v["posizione"] <= s["titolo_posizione"] and v["ctr"] < s["ctr_basso"]}
    if not deboli:
        return None
    p, v = max(deboli.items(), key=lambda kv: (kv[1]["impressioni"], kv[0]))
    return {"fonte": "google", "titolo": f"Riscrivi titolo e descrizione di {_pagina(p)}",
            "numeri": f"Google la mostra in media al {_posto(v['posizione'])} posto, ma su {_n(v['impressioni'])} volte "
                      f"{_quanti(v['clic'], 'ha cliccato 1 persona', 'hanno cliccato {} persone', 'non ha cliccato nessuno')}."}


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
        return f"Per confrontare le rubriche di Instagram servono almeno {s['tema_post_min']} post per rubrica, usciti da più di una settimana."
    t, m = (max if forte else min)(temi.items(), key=lambda kv: (kv[1], kv[0]))
    if (forte and m < s["tema_forte"] * tutti) or (not forte and m > s["tema_debole"] * tutti):
        return None
    return {"fonte": "instagram", "titolo": f"Fai più post della rubrica «{t}»" if forte else f"Ripensa la rubrica «{t}»",
            "numeri": f"Di solito un suo post arriva a {_n(round(m))} persone, gli altri a {_n(round(tutti))}."}


def ig_tema_forte(c, s, oggi):
    return _tema(c, s, oggi, True)


def ig_tema_debole(c, s, oggi):
    return _tema(c, s, oggi, False)


def _validi(c, s, oggi):
    """I post che si possono confrontare: non sponsorizzati, usciti da più di una settimana, nelle ultime quattro."""
    da, a = oggi - dt.timedelta(days=s["post_finestra_giorni"]), oggi - dt.timedelta(days=s["post_eta_giorni"])
    return [p for p in c.get("post") or [] if not p.get("sponsorizzato") and p.get("copertura") is not None
            and da <= dt.date.fromisoformat(p["pubblicato"]) <= a]


def ig_condivisioni(c, s, oggi):
    validi = _validi(c, s, oggi)
    si = [p["copertura"] for p in validi if (p.get("condivisioni") or 0) > 0]
    no = [p["copertura"] for p in validi if not (p.get("condivisioni") or 0)]
    if min(len(si), len(no)) < s["condivisi_post_min"]:
        return (f"Per capire quanto contano le condivisioni servono almeno {s['condivisi_post_min']} post condivisi "
                f"e {s['condivisi_post_min']} no, usciti da più di una settimana.")
    m_si, m_no = statistics.median(si), statistics.median(no)
    if m_si < s["condivisi_forte"] * m_no:
        return None
    return {"fonte": "instagram", "titolo": "Fai più post da mandare a un amico",
            "numeri": f"Un post condiviso almeno una volta arriva di solito a {_n(round(m_si))} persone, gli altri a {_n(round(m_no))}. "
                      f"Nelle ultime quattro settimane sono stati condivisi {len(si)} post su {len(validi)}."}


def ig_link(c, s, oggi):
    p = c.get("profilo")
    if not p or p["visite"] < s["profilo_visite_min"]:
        return f"Il profilo Instagram ha avuto meno di {s['profilo_visite_min']} visite in una settimana: troppo poche per giudicare il link in bio."
    if p["tocchi"] >= s["profilo_link_min"] * p["visite"]:
        return None
    return {"fonte": "instagram", "titolo": "Rendi più chiaro il link nella bio di Instagram",
            "numeri": f"In una settimana il profilo ha avuto {_n(p['visite'])} visite e il link "
                      f"{_quanti(p['tocchi'], 'è stato toccato 1 volta', 'è stato toccato {} volte', 'non è stato toccato')}."}


# L'ordine è quello della pagina: prima i soldi, poi le scadenze, poi le occasioni.
REGOLE = [("ads-ferma", ads_ferma), ("ads-sposta", ads_sposta), ("ads-destinazione", ads_destinazione),
          ("coda-da-approvare", coda_da_approvare), ("coda-corta", coda_corta),
          ("google-vicina", google_vicina), ("google-titolo", google_titolo),
          ("ig-condivisioni", ig_condivisioni), ("ig-tema-forte", ig_tema_forte), ("ig-tema-debole", ig_tema_debole),
          ("ig-link", ig_link)]


def consigli(contesto, soglie, oggi, regole=None):
    """{"consigli": [...], "in_attesa": [...], "errori": [id]}. Una regola che si rompe non ferma le altre.

    In attesa: le regole che non hanno ancora abbastanza numeri, ognuna con una frase intera che dice cosa manca.
    Due regole con la stessa frase (le due sulle rubriche) la dicono una volta sola."""
    fatti, attesa, errori = [], [], []
    for ident, regola in regole or REGOLE:
        try:
            r = regola(contesto, soglie, oggi)
        except Exception:  # la pagina esce comunque; l'errore va nell'esito e apre una issue
            errori.append(ident)
            attesa.append({"id": ident, "motivo": "Un controllo oggi ha dato errore e non è stato calcolato."})
            continue
        if isinstance(r, dict):
            fatti.append({"id": ident, **r})
        elif isinstance(r, str) and r not in [x["motivo"] for x in attesa]:
            attesa.append({"id": ident, "motivo": r})
    return {"consigli": fatti, "in_attesa": attesa, "errori": errori}
