import datetime as dt
import unittest

from analisi import periodi

G = dt.date(2026, 12, 1)


def serie(valori, inizio=G):
    return [(inizio + dt.timedelta(days=i), v) for i, v in enumerate(valori)]


class Periodo(unittest.TestCase):
    def test_due_periodi_pieni(self):
        p = periodi.periodo(serie([10] * 7 + [20] * 7), 7)
        self.assertEqual(p, {"dal": "2026-12-08", "al": "2026-12-14", "valore": 140, "giorni": 7,
                             "prima": 70, "giorni_prima": 7, "delta": 1.0})

    def test_finisce_all_ultimo_giorno_con_dati(self):
        # Gli ultimi due giorni non hanno ancora dati: il periodo non li aspetta.
        p = periodi.periodo(serie([1] * 14 + [None, None]), 7)
        self.assertEqual((p["al"], p["valore"], p["delta"]), ("2026-12-14", 7, 0.0))

    def test_pochi_giorni_prima_niente_percentuale(self):
        p = periodi.periodo(serie([None, None, None, 5, 5, 5, 5] + [10] * 7), 7)
        self.assertEqual((p["prima"], p["giorni_prima"], p["delta"]), (20, 4, None))
        # 5 giorni su 7 bastano.
        self.assertEqual(periodi.periodo(serie([None, None, 5, 5, 5, 5, 5] + [10] * 7), 7)["delta"], 1.8)

    def test_pochi_giorni_ora_niente_percentuale(self):
        p = periodi.periodo(serie([5] * 7 + [None, None, None, 10, 10, 10, 10]), 7)
        self.assertEqual((p["giorni"], p["delta"]), (4, None))

    def test_periodo_prima_a_zero_o_assente(self):
        self.assertIsNone(periodi.periodo(serie([0] * 7 + [3] * 7), 7)["delta"])
        p = periodi.periodo(serie([3] * 7), 7)
        self.assertEqual((p["prima"], p["giorni_prima"], p["delta"]), (None, 0, None))
        self.assertIsNone(periodi.periodo(serie([None, None]), 7))
        self.assertIsNone(periodi.periodo([], 7))

    def test_ventotto_giorni_ne_vogliono_venti(self):
        self.assertIsNone(periodi.periodo(serie([1] * 28 + [2] * 19), 28)["delta"])
        self.assertEqual(periodi.periodo(serie([1] * 28 + [2] * 28), 28)["delta"], 1.0)

    def test_fine_imposta(self):
        # Le inserzioni di un giorno senza spesa non hanno file: la fine la dà chi chiama.
        p = periodi.periodo(serie([2.5, 2.5]), 7, fine=G + dt.timedelta(days=4))
        self.assertEqual((p["dal"], p["al"], p["valore"], p["giorni"]), ("2026-11-29", "2026-12-05", 5.0, 2))


class Livello(unittest.TestCase):
    def test_follower(self):
        self.assertEqual(periodi.livello(serie([30, None, 36, 40, 41, 42, 44, 46, None]), 7),
                         {"al": "2026-12-08", "valore": 46, "prima": 30, "delta": 16})

    def test_senza_il_giorno_di_confronto(self):
        self.assertEqual(periodi.livello(serie([36, 46]), 7), {"al": "2026-12-02", "valore": 46, "prima": None, "delta": None})
        self.assertIsNone(periodi.livello(serie([None]), 7))


class Rapporto(unittest.TestCase):
    def test_costo_per_clic(self):
        spesa = periodi.periodo(serie([1.0] * 7 + [2.0] * 7), 7)
        clic = periodi.periodo(serie([10] * 7 + [10] * 7), 7)
        r = periodi.rapporto(spesa, clic)
        self.assertEqual((r["valore"], r["prima"], r["delta"]), (0.2, 0.1, 1.0))

    def test_zero_clic_o_primo_periodo(self):
        r = periodi.rapporto(periodi.periodo(serie([1.0] * 5), 7), periodi.periodo(serie([0] * 5), 7))
        self.assertEqual((r["valore"], r["prima"], r["delta"]), (None, None, None))
        r = periodi.rapporto(periodi.periodo(serie([1.0] * 5), 7), periodi.periodo(serie([4] * 5), 7))
        self.assertEqual((r["valore"], r["prima"], r["delta"]), (0.25, None, None))
        self.assertIsNone(periodi.rapporto(None, None))


if __name__ == "__main__":
    unittest.main()
