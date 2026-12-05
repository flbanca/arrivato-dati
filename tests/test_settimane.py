import datetime as dt
import unittest

from analisi import settimane as s

D = dt.date


class Settimane(unittest.TestCase):
    def test_etichetta_iso(self):
        self.assertEqual(s.etichetta(D(2026, 12, 5)), "2026-S49")
        self.assertEqual(s.etichetta(D(2026, 11, 30)), "2026-S49")
        # il 2026 ha 53 settimane: il 1 gennaio 2027 (venerdì) è nella 2026-S53
        self.assertEqual(s.etichetta(D(2027, 1, 1)), "2026-S53")

    def test_lunedi_e_giorni(self):
        self.assertEqual(s.lunedi("2026-S49"), D(2026, 11, 30))
        g = s.giorni_di("2026-S49")
        self.assertEqual((g[0], g[-1], len(g)), (D(2026, 11, 30), D(2026, 12, 6), 7))

    def test_ultima_completa(self):
        self.assertEqual(s.ultima_completa(D(2026, 12, 7)), "2026-S49")   # lunedì
        self.assertEqual(s.ultima_completa(D(2026, 12, 13)), "2026-S49")  # domenica
        self.assertEqual(s.ultima_completa(D(2026, 12, 14)), "2026-S50")

    def test_finestra_google_due_giorni_prima(self):
        # Search Console arriva con 2-3 giorni di ritardo: la settimana Google va da sabato a venerdì
        g = s.finestra_google("2026-S49")
        self.assertEqual((g[0], g[-1], len(g)), (D(2026, 11, 28), D(2026, 12, 4), 7))

    def test_indietro(self):
        g = s.indietro(s.giorni_di("2026-S49"), 1)
        self.assertEqual((g[0], g[-1]), (D(2026, 11, 23), D(2026, 11, 29)))
        g4 = s.indietro(s.giorni_di("2026-S49"), 4)
        self.assertEqual((g4[0], g4[-1], len(g4)), (D(2026, 11, 2), D(2026, 11, 29), 28))
