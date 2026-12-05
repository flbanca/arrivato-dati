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


def aperte(azioni):
    return [a for a in _voci(azioni) if _valida(a) and a.get("stato") == "aperta"]


def da_verificare(azioni, oggi):
    return [a for a in aperte(azioni) if dt.date.fromisoformat(a["verifica"]) <= oggi]


def malformate(azioni):
    """Le voci senza `id`, senza `verifica` o con una data storta, come (id oppure «posizione n», voce)."""
    if not isinstance(azioni, list):
        return [("il file non è una lista", azioni)]
    out = []
    for n, a in enumerate(_voci(azioni), start=1):
        if _valida(a):
            continue
        ident = a.get("id") if isinstance(a, dict) else None
        out.append((ident if isinstance(ident, str) and ident else f"posizione {n}", a))
    return out
