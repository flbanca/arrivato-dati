# Il file dei numeri della settimana: solo aritmetica, sempre uguale a parità di dati.
# Il ragionamento (azioni, proposte) lo scrive la sessione settimanale in resoconti/AAAA-Sxx.md.
import csv
import datetime as dt
import io
import os

from analisi import azioni as az
from analisi import google, settimane, sito, social

CAMPI_PUBBLICI = ["settimana", "google_impressioni", "google_clic", "google_giorni", "sito_visite", "sito_pagine_viste",
                  "sito_giorni", "ig_copertura_somma", "ig_visite_profilo", "ig_tocchi_link", "ig_follower", "ig_giorni",
                  "post_pubblicati"]
METRICHE_IG = ["reach", "views", "saved", "shares"]


def _gm(d):
    return f"{d.day}/{d.month}"


def _intervallo(giorni):
    return f"{_gm(giorni[0])}–{_gm(giorni[-1])}"


def _num(v, decimali=0):
    if v is None:
        return "n.d."
    if decimali:
        return f"{v:.{decimali}f}".replace(".", ",")
    if isinstance(v, float) and not v.is_integer():
        return f"{v:.1f}".replace(".", ",")
    return str(int(v))


def _pct(v):
    return "n.d." if v is None else f"{v * 100:.1f}%".replace(".", ",")


def variazione(ora, prima):
    if not prima:
        return "n.d."
    return f"{(ora - prima) / prima * 100:+.0f}%"


def barra(valore, massimo, larghezza=20):
    if not massimo or not valore:
        return ""
    return "█" * max(1, round(valore / massimo * larghezza))


def _tabella(intestazione, righe):
    out = ["| " + " | ".join(intestazione) + " |", "|" + "---|" * len(intestazione)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in righe]
    return out


def _sezione_google(radice, sett, soglie):
    cartella = f"{radice}/search-console"
    fin = settimane.finestra_google(sett)
    prima = settimane.indietro(fin, 1)
    quattro = settimane.indietro(fin, 4)
    ora_t = google.totali(google.per_pagina(cartella, fin))
    prima_t = google.totali(google.per_pagina(cartella, prima))
    q_t = google.totali(google.per_pagina(cartella, quattro))
    r = [f"## Google ({_intervallo(fin)})", "",
         f"Giorni con dati: {google.giorni_con_dati(cartella, fin)} su 7. I giorni di Search Console sono quelli del Pacifico.", ""]
    r += _tabella(["", "Questa settimana", "Settimana prima", "Variazione", "Media 4 settimane prima"], [
        ["Impressioni", ora_t["impressioni"], prima_t["impressioni"], variazione(ora_t["impressioni"], prima_t["impressioni"]),
         _num(q_t["impressioni"] / 4, 1)],
        ["Clic", ora_t["clic"], prima_t["clic"], variazione(ora_t["clic"], prima_t["clic"]), _num(q_t["clic"] / 4, 1)],
        ["CTR", _pct(ora_t["ctr"] if ora_t["impressioni"] else None), _pct(prima_t["ctr"] if prima_t["impressioni"] else None), "", ""],
        ["Posizione media", _num(ora_t["posizione"], 1), _num(prima_t["posizione"], 1), "", ""],
    ])
    pagine = google.per_pagina(cartella, fin)
    if pagine:
        top = sorted(pagine.items(), key=lambda kv: (-kv[1]["impressioni"], kv[0]))[:15]
        massimo = top[0][1]["impressioni"]
        r += ["", "### Pagine", ""]
        r += _tabella(["Pagina", "Impressioni", "", "Clic", "CTR", "Posizione"],
                      [[p, v["impressioni"], barra(v["impressioni"], massimo), v["clic"], _pct(v["ctr"]), _num(v["posizione"], 1)]
                       for p, v in top])
    query = google.per_query(cartella, fin)
    if query:
        top = sorted(query.items(), key=lambda kv: (-kv[1]["impressioni"], kv[0]))[:20]
        r += ["", "### Ricerche", ""]
        r += _tabella(["Ricerca", "Impressioni", "Clic", "Posizione", "Pagina"],
                      [[q, v["impressioni"], v["clic"], _num(v["posizione"], 1), v["pagina"]] for q, v in top])
    ultimi28 = [fin[-1] - dt.timedelta(days=27 - i) for i in range(28)]
    opp = google.opportunita(google.per_pagina(cartella, ultimi28), google.per_query(cartella, ultimi28), soglie)
    r += ["", f"### Candidati sopra soglia (28 giorni, {_intervallo(ultimi28)})", ""]
    if opp:
        for o in opp:
            chi = f"«{o['query']}» → {o['pagina']}" if o["tipo"] == "query_senza_guida" else o["pagina"]
            r.append(f"- {o['tipo']}: {chi}: {o['impressioni']} impressioni, CTR {_pct(o['ctr'])}, posizione {_num(o['posizione'], 1)}")
    else:
        r.append(f"Nessuno: nessuna guida supera {soglie['impressioni_min_28g']} impressioni in 28 giorni "
                 f"e nessuna ricerca senza guida supera {soglie['query_min_28g']}.")
    return r, ora_t, google.giorni_con_dati(cartella, fin)


def _sezione_social(radice, sett, soglie):
    giorni = settimane.giorni_di(sett)
    prima = settimane.indietro(giorni, 1)
    ig = social.carica(f"{radice}/instagram")
    fb = social.carica(f"{radice}/facebook")
    acc = social.account(f"{radice}/instagram/account", giorni)
    acc_p = social.account(f"{radice}/instagram/account", prima)
    r = [f"## Instagram ({_intervallo(giorni)})", "", f"Giorni con dati dell'account: {acc['giorni']} su 7.", ""]
    r += _tabella(["", "Questa settimana", "Settimana prima", "Variazione"], [
        ["Copertura (somma dei giorni)", acc["copertura_somma"], acc_p["copertura_somma"],
         variazione(acc["copertura_somma"], acc_p["copertura_somma"])],
        ["Visite al profilo", acc["visite_profilo"], acc_p["visite_profilo"], variazione(acc["visite_profilo"], acc_p["visite_profilo"])],
        ["Tocchi sul link", acc["tocchi_link"], acc_p["tocchi_link"], variazione(acc["tocchi_link"], acc_p["tocchi_link"])],
        ["Follower a fine settimana", _num(acc["follower"]), _num(acc_p["follower"]), ""],
    ])
    eta = soglie["post_eta_giorni"]
    med = social.mediane(ig, giorni[-1], soglie["post_finestra_giorni"], eta, METRICHE_IG)
    post = social.della_settimana(ig, giorni)
    r += ["", "### Post della settimana", "",
          f"Misure a {eta} giorni dalla pubblicazione (o l'ultima disponibile, con la sua età). "
          f"Mediana: stessi tipi di post degli ultimi {soglie['post_finestra_giorni']} giorni.", ""]
    if post:
        righe = []
        for p in post:
            m, anni = social.misura_a(p, eta)
            m = m or {}
            mt = med.get(p.get("tipo"), {})
            righe.append([_gm(p["giorno"]), p.get("tipo", "?"), p.get("coda") or p.get("permalink", ""), _num(anni),
                          f"{_num(m.get('reach'))} (mediana {_num(mt.get('reach'), 0)})", _num(m.get("views")),
                          _num(m.get("saved")), _num(m.get("shares"))])
        r += _tabella(["Giorno", "Tipo", "Post", "Età misura", "Copertura", "Visualizzazioni", "Salvati", "Condivisioni"], righe)
    else:
        r.append("Nessun post pubblicato.")
    post_fb = social.della_settimana(fb, giorni)
    r += ["", f"## Facebook ({_intervallo(giorni)})", ""]
    if post_fb:
        righe = []
        for p in post_fb:
            m, anni = social.misura_a(p, eta)
            m = m or {}
            righe.append([_gm(p["giorno"]), p.get("coda") or p.get("permalink", ""), _num(anni), _num(m.get("reazioni")),
                          _num(m.get("commenti")), _num(m.get("condivisioni"))])
        r += _tabella(["Giorno", "Post", "Età misura", "Reazioni", "Commenti", "Condivisioni"], righe)
    else:
        r.append("Nessun post pubblicato.")
    return r, acc, len(post)


def _sezione_sito(radice, sett):
    cartella = f"{radice}/cloudflare"
    giorni = settimane.giorni_di(sett)
    t = sito.totali(cartella, giorni)
    tp = sito.totali(cartella, settimane.indietro(giorni, 1))
    r = [f"## Sito ({_intervallo(giorni)})", "", f"Giorni con dati: {t['giorni']} su 7.", ""]
    r += _tabella(["", "Questa settimana", "Settimana prima", "Variazione"], [
        ["Visite", t["visite"], tp["visite"], variazione(t["visite"], tp["visite"])],
        ["Pagine viste", t["pagine_viste"], tp["pagine_viste"], variazione(t["pagine_viste"], tp["pagine_viste"])],
    ])
    pagine = sorted(sito.per_percorso(cartella, giorni).items(), key=lambda kv: (-kv[1]["visite"], kv[0]))[:15]
    if pagine:
        massimo = pagine[0][1]["visite"]
        r += ["", "### Pagine", ""]
        r += _tabella(["Pagina", "Visite", "", "Pagine viste"],
                      [[p, v["visite"], barra(v["visite"], massimo), v["pagine_viste"]] for p, v in pagine])
    prov = sorted(sito.per_provenienza(cartella, giorni).items(), key=lambda kv: (-kv[1], kv[0]))[:10]
    if prov:
        r += ["", "### Da dove arrivano", ""]
        r += _tabella(["Provenienza", "Visite"], [[k, v] for k, v in prov])
    return r, t


def numeri(sett, radice, coda_posts, azioni, soglie):
    giorni = settimane.giorni_di(sett)
    dopo = giorni[-1] + dt.timedelta(days=1)  # il lunedì dopo: data del resoconto
    md = [f"# Numeri della settimana {sett} ({_intervallo(giorni)})", "",
          "File generato dai dati raccolti: solo numeri. Il resoconto ragionato è nel file senza «-numeri».", ""]
    g, g_t, g_giorni = _sezione_google(radice, sett, soglie)
    s, acc, n_post = _sezione_social(radice, sett, soglie)
    w, w_t = _sezione_sito(radice, sett)
    md += g + [""] + s + [""] + w + [""]
    md += [f"## Azioni da verificare (al {_gm(dopo)})", ""]
    dv = az.da_verificare(azioni, dopo)
    md += [f"- {a['id']}: {a.get('cosa', '')}. Atteso: {a.get('atteso', '')}. Misura: {a.get('misura', '')}. Verifica dal {a['verifica']}."
           for a in dv] or ["Nessuna."]
    md += ["", f"## Post da approvare ({_intervallo([dopo, dopo + dt.timedelta(days=6)])})", ""]
    if coda_posts is None:
        md.append("La coda dei post non leggibile oggi: controllare a mano `social/posts.json`.")
    else:
        da = social.da_approvare(coda_posts, dopo)
        md += [f"- {_gm(p['giorno'])} alle {p['ora']}: {p['id']}. Da controllare: {', '.join(p['controlli'])}." for p in da] or ["Nessuno."]
    riga = {"settimana": sett, "google_impressioni": g_t["impressioni"], "google_clic": g_t["clic"], "google_giorni": g_giorni,
            "sito_visite": w_t["visite"], "sito_pagine_viste": w_t["pagine_viste"], "sito_giorni": w_t["giorni"],
            "ig_copertura_somma": acc["copertura_somma"], "ig_visite_profilo": acc["visite_profilo"],
            "ig_tocchi_link": acc["tocchi_link"], "ig_follower": acc["follower"], "ig_giorni": acc["giorni"],
            "post_pubblicati": n_post}
    return "\n".join(md) + "\n", riga


def aggiorna_pubblico(percorso, riga):
    """Una riga per settimana, senza testo delle ricerche. Riscrive il file solo se cambia."""
    righe = {}
    if os.path.exists(percorso):
        with open(percorso, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                righe[r["settimana"]] = r
    righe[riga["settimana"]] = {k: ("" if riga.get(k) is None else str(riga[k])) for k in CAMPI_PUBBLICI}
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=CAMPI_PUBBLICI, lineterminator="\n")
    w.writeheader()
    for k in sorted(righe):
        w.writerow({c: righe[k].get(c, "") for c in CAMPI_PUBBLICI})
    if os.path.exists(percorso):
        with open(percorso, encoding="utf-8") as f:
            if f.read() == buf.getvalue():
                return False
    os.makedirs(os.path.dirname(percorso), exist_ok=True)
    with open(percorso, "w", encoding="utf-8") as f:
        f.write(buf.getvalue())
    return True
