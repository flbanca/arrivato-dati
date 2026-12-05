# Registro delle azioni: ognuna nasce con un effetto atteso e una data di verifica.
# Le voci scritte male non fermano mai i numeri: si saltano e si elencano a parte.
import datetime as dt


def _voci(azioni):
    """Il file deve essere una lista; se non lo è, è una sola voce non valida."""
    return azioni if isinstance(azioni, list) else [azioni]


def _valida(a):
    if not isinstance(a, dict) or not isinstance(a.get("id"), str) or not a["id"]:
        return False
    try:
        dt.date.fromisoformat(a.get("verifica"))
    except (TypeError, ValueError):
        return False
    return True


def _doppi(azioni):
    ids = [a["id"] for a in _voci(azioni) if _valida(a)]
    return {i for i in ids if ids.count(i) > 1}


def aperte(azioni):
    doppi = _doppi(azioni)
    return [a for a in _voci(azioni) if _valida(a) and a["id"] not in doppi and a.get("stato") == "aperta"]


def da_verificare(azioni, oggi):
    return [a for a in aperte(azioni) if dt.date.fromisoformat(a["verifica"]) <= oggi]


def malformate(azioni):
    """Le voci senza `id`, senza `verifica`, con una data storta o con un id doppio, come (id oppure «posizione n», voce)."""
    if not isinstance(azioni, list):
        return [("il file non è una lista", azioni)]
    out, doppi = [], _doppi(azioni)
    for n, a in enumerate(_voci(azioni), start=1):
        if _valida(a):
            if a["id"] in doppi:
                out.append((f"{a['id']} (id doppio)", a))
            continue
        ident = a.get("id") if isinstance(a, dict) else None
        out.append((ident if isinstance(ident, str) and ident else f"posizione {n}", a))
    return out
