# python -m analisi [--settimana AAAA-Sxx]: scrive i numeri dell'ultima settimana completa e la riga pubblica.
import argparse
import json
import os
import sys

from analisi import cruscotto, resoconto, settimane
from raccolta.comune import ErroreFonte, http_json, leggi_json, oggi_roma, scrivi_json

CODA = "https://raw.githubusercontent.com/flbanca/arrivato-app/main/social/posts.json"
QUI = os.path.dirname(__file__)


def settimana_di_default(oggi):
    return settimane.ultima_completa(oggi)


def _scrivi_se_cambia(percorso, testo):
    if os.path.exists(percorso):
        with open(percorso, encoding="utf-8") as f:
            if f.read() == testo:
                return False
    os.makedirs(os.path.dirname(percorso), exist_ok=True)
    with open(percorso, "w", encoding="utf-8") as f:
        f.write(testo)
    return True


def main(argv=None, http=http_json, oggi=None):
    ap = argparse.ArgumentParser(prog="python -m analisi")
    ap.add_argument("--settimana")
    ap.add_argument("--radice", default=".")
    a = ap.parse_args(argv)
    sett = a.settimana or settimana_di_default(oggi or oggi_roma())
    try:
        risposta = http(CODA)
        if not isinstance(risposta, dict) or not isinstance(risposta.get("posts"), list):
            raise ValueError("la risposta non è un oggetto con la lista «posts»")
        coda = risposta["posts"]
    except (ErroreFonte, OSError, ValueError) as e:
        print(f"coda dei post: {e}", file=sys.stderr)
        coda = None
    with open(os.path.join(QUI, "soglie.json"), encoding="utf-8") as f:
        soglie = json.load(f)
    azioni = leggi_json(os.path.join(a.radice, "azioni.json")) or []
    md, riga = resoconto.numeri(sett, os.path.join(a.radice, "dati"), coda, azioni, soglie)
    cambiato = _scrivi_se_cambia(os.path.join(a.radice, "resoconti", f"{sett}-numeri.md"), md)
    pubblico = resoconto.aggiorna_pubblico(os.path.join(a.radice, "pubblico", "settimane.csv"), riga)
    rotte = []
    pagina = cruscotto.scrivi(os.path.join(a.radice, "dati"), os.path.join(a.radice, "docs", "index.html"), oggi or oggi_roma(), coda, rotte)
    # Una regola dei consigli che si rompe non ferma la pagina: finisce nell'esito, e da lì in una issue.
    esito = leggi_json(os.path.join(a.radice, "dati", "esito.json"))
    if esito and isinstance(esito.get("fonti"), dict):
        esito["fonti"]["consigli"] = f"errore: regole {', '.join(rotte)}" if rotte else "ok"
        scrivi_json(os.path.join(a.radice, "dati", "esito.json"), esito)
    print(f"{sett}: numeri {'aggiornati' if cambiato else 'invariati'}, pubblico {'aggiornato' if pubblico else 'invariato'}, "
          f"pagina {'aggiornata' if pagina else 'invariata'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
