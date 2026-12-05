# Registro delle azioni: ognuna nasce con un effetto atteso e una data di verifica.
import datetime as dt


def aperte(azioni):
    return [a for a in azioni if a.get("stato") == "aperta"]


def da_verificare(azioni, oggi):
    return [a for a in aperte(azioni) if dt.date.fromisoformat(a["verifica"]) <= oggi]
