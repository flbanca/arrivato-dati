# Confronti tra un periodo e quello subito prima: solo aritmetica, sempre uguale a parità di dati.
# Ogni fonte finisce al suo ultimo giorno con dati (Search Console arriva 2-3 giorni dopo, le altre il giorno dopo).
import datetime as dt

MIN_GIORNI = {7: 5, 28: 20}  # sotto questi giorni con dati una percentuale inganna


def _fine(serie):
    con = [d for d, v in serie if v is not None]
    return max(con) if con else None


def _finestra(serie, fine, n):
    dal = fine - dt.timedelta(days=n - 1)
    return [v for d, v in serie if dal <= d <= fine and v is not None]


def periodo(serie, n, fine=None):
    """Somma degli ultimi n giorni e degli n prima. `serie`: coppie (giorno, valore o None se quel giorno non ha dati).

    `delta` è la variazione relativa; None se uno dei due periodi ha troppi pochi giorni con dati o quello prima è zero.
    """
    fine = fine or _fine(serie)
    if fine is None:
        return None
    ora = _finestra(serie, fine, n)
    prima = _finestra(serie, fine - dt.timedelta(days=n), n)
    minimo = MIN_GIORNI.get(n, n)
    valore, somma_prima = round(sum(ora), 2), round(sum(prima), 2)
    confrontabile = len(ora) >= minimo and len(prima) >= minimo
    return {"dal": (fine - dt.timedelta(days=n - 1)).isoformat(), "al": fine.isoformat(), "valore": valore, "giorni": len(ora),
            "prima": somma_prima if prima else None, "giorni_prima": len(prima),
            "delta": round((valore - somma_prima) / somma_prima, 4) if confrontabile and somma_prima > 0 else None}


def livello(serie, n):
    """Per i numeri che sono un livello e non una somma (i follower): l'ultimo valore e quanto è cambiato in n giorni."""
    fine = _fine(serie)
    if fine is None:
        return None
    valori = dict(serie)
    prima = valori.get(fine - dt.timedelta(days=n))
    return {"al": fine.isoformat(), "valore": valori[fine], "prima": prima,
            "delta": valori[fine] - prima if prima is not None else None}


def rapporto(sopra, sotto):
    """Rapporto tra due periodi con le stesse date (spesa / clic = costo per clic), ora e prima."""
    if not sopra or not sotto:
        return None
    ora = round(sopra["valore"] / sotto["valore"], 2) if sotto["valore"] else None
    prima = round(sopra["prima"] / sotto["prima"], 2) if sopra["prima"] is not None and sotto["prima"] else None
    confrontabile = sopra["delta"] is not None  # la spesa ha giorni a sufficienza in tutti e due i periodi
    return {"dal": sopra["dal"], "al": sopra["al"], "valore": ora, "giorni": sopra["giorni"], "prima": prima,
            "delta": round((ora - prima) / prima, 4) if confrontabile and ora is not None and prima else None}
