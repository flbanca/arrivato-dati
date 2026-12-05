# python -m raccolta.segnala dati/esito.json
# Una issue per fonte che non risponde; si chiude da sola quando la fonte torna a posto.
import json
import subprocess
import sys


def titolo(fonte):
    return f"raccolta: {fonte} non risponde"


def riquadro(testo):
    # Recinto a tilde: i backtick nel messaggio non rompono la formattazione.
    return "~~~~\n" + testo.replace("~~~~", "~ ~ ~ ~") + "\n~~~~"


def azioni(esito, aperte):
    out = []
    for fonte, testo in esito.items():
        if testo.startswith("errore"):
            if fonte in aperte:
                out.append(("commenta", aperte[fonte], "Ancora in errore:\n\n" + riquadro(testo)))
            else:
                out.append(("apri", fonte, f"La raccolta da {fonte} non è riuscita:\n\n" + riquadro(testo)))
        elif testo.startswith("ok") and fonte in aperte:
            out.append(("chiudi", aperte[fonte], f"Di nuovo a posto: {testo}"))
    return out


def _gh(*args, entrata=None):
    return subprocess.run(["gh", *args], input=entrata, capture_output=True, text=True, check=True).stdout


def leggi(percorso):
    try:
        with open(percorso, encoding="utf-8") as f:
            # "raccolta: ok" chiude la issue aperta il giorno in cui l'esito mancava.
            return {**json.load(f)["fonti"], "raccolta": "ok"}
    except (OSError, ValueError, KeyError):
        return {"raccolta": "errore: la raccolta si è fermata prima di scrivere l'esito (vedi il log del workflow)"}


def main():
    esito = leggi(sys.argv[1])
    elenco = json.loads(_gh("issue", "list", "--state", "open", "--limit", "100", "--json", "number,title"))
    aperte = {f: i["number"] for i in elenco for f in esito if i["title"] == titolo(f)}
    for azione, chi, testo in azioni(esito, aperte):
        print(azione, chi)
        if azione == "apri":
            _gh("issue", "create", "--title", titolo(chi), "--body-file", "-", entrata=testo)
        elif azione == "commenta":
            _gh("issue", "comment", str(chi), "--body-file", "-", entrata=testo)
        else:
            _gh("issue", "close", str(chi), "--comment", testo)


if __name__ == "__main__":
    main()
