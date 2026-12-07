import datetime as dt
import gzip
import json
import os
import tempfile
import unittest

from raccolta import vendite
from raccolta.comune import ErroreFonte

APP = "6833643923"
TESTA = "Provider\tSKU\tTitle\tProduct Type Identifier\tUnits\tBegin Date\tApple Identifier\tDevice\n"


def report(*righe):
    return gzip.compress((TESTA + "".join("\t".join(r) + "\n" for r in righe)).encode())


def riga(tipo, unita, dispositivo="iPhone", app=APP):
    return ("APPLE", "sku", "arrivaTO", tipo, str(unita), "12/05/2026", app, dispositivo)


class Vendite(unittest.TestCase):
    def test_tipo(self):
        self.assertEqual([vendite.tipo(x) for x in ("1", "1F", "1T", "F1", "7", "7F", "F7", "3", "3F", "IA1", "", None)],
                         ["nuovo", "nuovo", "nuovo", "nuovo", "aggiornamento", "aggiornamento", "aggiornamento",
                          "reinstallazione", "reinstallazione", "nuovo", "altro", "altro"])

    def test_aggrega_somma_per_tipo_e_dispositivo_solo_questa_app(self):
        righe = vendite.leggi_segmento(report(riga("1F", 3), riga("1F", 2), riga("1F", 1, "iPad"), riga("7F", 9),
                                              riga("1F", 50, app="999")))
        self.assertEqual(vendite.aggrega(righe, APP), [
            {"tipo": "aggiornamento", "dispositivo": "iPhone", "unita": 9},
            {"tipo": "nuovo", "dispositivo": "iPad", "unita": 1},
            {"tipo": "nuovo", "dispositivo": "iPhone", "unita": 5}])

    def test_prima_volta_dal_lancio_poi_ultimi_giorni(self):
        oggi = dt.date(2026, 11, 12)
        chiesti = []

        def scarica(url, tok):
            chiesti.append(url)
            self.assertEqual(tok, "T")
            return report(riga("1F", 2)) if "reportDate%5D=2026-11-10" in url else None

        with tempfile.TemporaryDirectory() as d:
            scritti = vendite.raccogli(APP, "85000000", "T", d, oggi, scarica)
            # dal 7 all'11: il 10 ha numeri; 7, 8 e 9 sono abbastanza vecchi per valere zero; l'11 è troppo recente
            self.assertEqual(sorted(os.path.basename(p) for p in scritti),
                             ["2026-11-07.json", "2026-11-08.json", "2026-11-09.json", "2026-11-10.json"])
            self.assertEqual(len(chiesti), 5)
            self.assertIn("filter%5BvendorNumber%5D=85000000", chiesti[0])
            with open(os.path.join(d, "vendite", "2026-11-10.json")) as f:
                salvato = json.load(f)
            self.assertEqual(vendite.nuovi(salvato), 2)
            chiesti.clear()
            vendite.raccogli(APP, "85000000", "T", d, dt.date(2026, 11, 20), scarica)
            self.assertEqual(len(chiesti), 5)  # solo gli ultimi cinque giorni

    def test_un_404_non_azzera_un_giorno_con_numeri(self):
        with tempfile.TemporaryDirectory() as d:
            vendite.raccogli(APP, "8", "T", d, dt.date(2026, 11, 9), lambda u, t: report(riga("1", 4)))
            vendite.raccogli(APP, "8", "T", d, dt.date(2026, 11, 12), lambda u, t: None)
            with open(os.path.join(d, "vendite", "2026-11-08.json")) as f:
                self.assertEqual(vendite.nuovi(json.load(f)), 4)

    def test_versione_rifiutata_prova_la_precedente(self):
        viste = []

        def scarica(url, tok):
            viste.append(url)
            if "version%5D=1_1" in url:
                raise ErroreFonte("GET x: HTTP 400 versione non valida")
            return report(riga("1", 1))

        with tempfile.TemporaryDirectory() as d:
            scritti = vendite.raccogli(APP, "8", "T", d, dt.date(2026, 11, 8), scarica)
        self.assertEqual(len(scritti), 1)
        self.assertEqual(len(viste), 2)

    def test_altri_errori_fermano_la_fonte(self):
        def scarica(url, tok):
            raise ErroreFonte("GET x: HTTP 403 vietato")

        with tempfile.TemporaryDirectory() as d, self.assertRaises(ErroreFonte):
            vendite.raccogli(APP, "8", "T", d, dt.date(2026, 11, 8), scarica)


if __name__ == "__main__":
    unittest.main()
