import datetime as dt
import json
import os
import tempfile
import unittest

from analisi import cruscotto
from raccolta.comune import scrivi_json


class Cruscotto(unittest.TestCase):
    def setUp(self):
        self.r = tempfile.mkdtemp()
        d = f"{self.r}/dati"
        os.makedirs(d)
        with open(f"{d}/conteggi.csv", "w") as f:
            f.write("data,google_impressioni,google_clic,ig_copertura,ig_visite_profilo,ig_tocchi_link,ig_follower,sito_visite,sito_pagine_viste\n"
                    "2026-12-03,84,2,,,,,,\n2026-12-04,64,2,580,18,1,35,54,60\n")
        scrivi_json(f"{d}/search-console/2026-12-04.json", {"data": "2026-12-04", "siti": {
            "https://arriva-to.it/": {
                "pagine": [{"page": "https://arriva-to.it/come-arrivare/", "clic": 2, "impressioni": 40, "ctr": 0.05, "posizione": 2.5}],
                "dettaglio": [{"query": "gtt tempo reale", "page": "https://arriva-to.it/", "country": "ita", "device": "MOBILE",
                               "clic": 1, "impressioni": 30, "ctr": 0.03, "posizione": 6.0}]}}})
        scrivi_json(f"{d}/cloudflare/2026-12-04.json", {"data": "2026-12-04", "righe": [
            {"percorso": "/", "provenienza": "", "dispositivo": "mobile", "paese": "IT", "pagine_viste": 5, "visite": 4},
            {"percorso": "/", "provenienza": "l.instagram.com", "dispositivo": "mobile", "paese": "IT", "pagine_viste": 2, "visite": 2}]})
        scrivi_json(f"{d}/instagram/1.json", {"media_id": "1", "coda": "2026-12-01-gita", "tipo": "FEED", "permalink": "https://www.instagram.com/p/AAA/",
                                              "pubblicato": "2026-12-01T09:00:00+0000",
                                              "misure": {"2026-12-03": {"reach": 50}, "2026-12-05": {"reach": 90, "views": 150, "saved": 2, "shares": 1}}})
        scrivi_json(f"{d}/instagram/2.json", {"media_id": "2", "coda": None, "tipo": "STORY", "permalink": "https://www.instagram.com/s/x",
                                              "pubblicato": "2026-12-04T09:00:00+0000", "misure": {"2026-12-05": {"reach": 9}}})

    def test_dati(self):
        D = cruscotto.dati(f"{self.r}/dati", dt.date(2026, 12, 5))
        self.assertEqual([g["data"] for g in D["giorni"]], ["2026-12-03", "2026-12-04"])
        # Le storie non entrano: spariscono dopo 24 ore e non hanno un link stabile.
        self.assertEqual(D["post"], [{"post": "2026-12-01-gita", "pubblicato": "2026-12-01", "tipo": "post", "copertura": 90,
                                      "visualizzazioni": 150, "salvati": 2, "condivisioni": 1, "misurato_il": "2026-12-05",
                                      "link": "https://www.instagram.com/p/AAA/", "immagine": None, "titolo": None,
                                      "tema": "Altri post", "sponsorizzato": False}])
        self.assertEqual(D["prov"], [{"provenienza": "(diretto)", "visite": 4}, {"provenienza": "l.instagram.com", "visite": 2}])
        self.assertEqual(D["ai"], [])
        self.assertEqual(D["pag"], [{"pagina": "/come-arrivare/", "impressioni": 40, "clic": 2, "posizione_media": 2.5}])
        self.assertEqual(D["ricerche"], [{"ricerca": "gtt tempo reale", "impressioni": 30, "clic": 1, "posizione_media": 6.0, "pagina": "/", "vicina": True}])
        self.assertEqual(D["aggiornato"], "2026-12-05")

    def test_ricerche_per_nome(self):
        d = f"{self.r}/dati"
        scrivi_json(f"{d}/search-console/2026-12-03.json", {"data": "2026-12-03", "siti": {"https://arriva-to.it/": {"pagine": [], "dettaglio": [
            {"query": "arrivaTO app", "page": "https://arriva-to.it/", "clic": 1, "impressioni": 3, "ctr": 0.3, "posizione": 1.0},
            {"query": "arriva to torino orari", "page": "https://arriva-to.it/", "clic": 0, "impressioni": 2, "ctr": 0.0, "posizione": 2.0},
            # «arriva torino» è l'azienda di autobus Arriva, non il nostro nome.
            {"query": "bus arriva torino", "page": "https://arriva-to.it/", "clic": 0, "impressioni": 5, "ctr": 0.0, "posizione": 9.0}]}}})
        scrivi_json(f"{d}/app-store/download/2026-12-04.json", {"data": "2026-12-04", "righe": [
            {"Device": "iPhone", "Download Type": "First-time download", "Source Type": "App Store search", "conteggi": 2},
            {"Device": "iPhone", "Download Type": "Auto-update", "Source Type": "App Store search", "conteggi": 9},
            {"Device": "iPhone", "Download Type": "First-time download", "Source Type": "App referrer", "conteggi": 4}]})
        D = cruscotto.dati(d, dt.date(2026, 12, 5))
        self.assertEqual(D["nome"], [
            {"data": "2026-12-04", "google": 0, "google_clic": 0, "app_ricerca": 2, "follower": 35},
            {"data": "2026-12-03", "google": 5, "google_clic": 1, "app_ricerca": None, "follower": None}])

    def test_download_dal_lancio(self):
        d = f"{self.r}/dati"
        for giorno, righe in (("2026-11-15", []), ("2026-11-17", [{"tipo": "nuovo", "dispositivo": "iPhone", "unita": 11}]),
                              ("2026-11-19", [{"tipo": "nuovo", "dispositivo": "iPad", "unita": 2},
                                              {"tipo": "aggiornamento", "dispositivo": "iPhone", "unita": 30}])):
            scrivi_json(f"{d}/app-store/vendite/{giorno}.json", {"data": giorno, "righe": righe})
        app = cruscotto.dati(d, dt.date(2026, 12, 5))["app"]
        self.assertEqual(app["totale"], 13)
        # Parte dal primo giorno con un download; il giorno senza file in mezzo vale zero.
        self.assertEqual(app["storia"], [{"data": "2026-11-17", "download": 11}, {"data": "2026-11-18", "download": 0},
                                         {"data": "2026-11-19", "download": 2}])

    def test_app_store(self):
        d = f"{self.r}/dati"
        self.assertEqual(cruscotto.dati(d, dt.date(2026, 12, 5))["app"], {"fonti": [], "campagne": [], "totale": None, "storia": []})
        scrivi_json(f"{d}/app-store/download/2026-12-04.json", {"data": "2026-12-04", "elaborato": "2026-12-06", "righe": [
            {"Download Type": "First-time Download", "Source Type": "Web referrer", "Device": "iPhone", "conteggi": 4},
            {"Download Type": "First-time download", "Source Type": "App Store search", "Device": "iPad", "conteggi": 6},
            {"Download Type": "Auto-update", "Source Type": "Unavailable", "Device": "iPhone", "conteggi": 40}]})
        scrivi_json(f"{d}/app-store/download-campagne/2026-12-04.json", {"data": "2026-12-04", "elaborato": "2026-12-06", "righe": [
            {"Campaign": "sito-home", "Download Type": "First-time download", "conteggi": 5},
            {"Campaign": "", "Download Type": "First-time Download", "conteggi": 9}]})
        scrivi_json(f"{d}/app-store/scheda-campagne/2026-12-04.json", {"data": "2026-12-04", "elaborato": "2026-12-06", "righe": [
            {"Campaign": "sito-home", "Event": "Page view", "conteggi": 12, "unici": 10},
            {"Campaign": "locali", "Event": "Page view", "conteggi": 6, "unici": 5}]})
        app = cruscotto.dati(d, dt.date(2026, 12, 5))["app"]
        self.assertEqual(app["fonti"], [{"fonte": "App Store search", "download": 6}, {"fonte": "Web referrer", "download": 4}])
        # Senza campagna = non arriva da un nostro link: non è una sezione del sito.
        self.assertEqual(app["campagne"], [{"campagna": "sito-home", "download": 5, "viste": 12},
                                           {"campagna": "locali", "download": 0, "viste": 6}])

    def test_inserzioni(self):
        d = f"{self.r}/dati"
        self.assertEqual(cruscotto.dati(d, dt.date(2026, 12, 5))["ads"], {"valuta": "", "sette": None, "media_cpc": None, "giorni": [], "campagne": []})
        riga = lambda c, sp, cl, im, li: {"annuncio": "A", "campagna": c, "id": "1", "spesa": sp, "impressioni": im,
                                          "copertura": im, "clic": cl, "clic_link": li, "azioni": {}}
        scrivi_json(f"{d}/inserzioni/2026-11-25.json", {"data": "2026-11-25", "valuta": "EUR", "righe": [riga("Gita", 2.0, 4, 500, 1)]})
        scrivi_json(f"{d}/inserzioni/2026-12-03.json", {"data": "2026-12-03", "valuta": "EUR", "righe": [riga("Gita", 1.5, 6, 400, 2)]})
        scrivi_json(f"{d}/inserzioni/2026-12-04.json", {"data": "2026-12-04", "valuta": "EUR", "righe": [
            riga("Natale", 3.0, 0, 300, 0),
            {**riga("Weekend", 0.9, 0, 100, 0), "azioni": {"post_reaction": 11, "post": 1, "post_engagement": 12, "page_engagement": 12}}]})
        ads = cruscotto.dati(d, dt.date(2026, 12, 5))["ads"]
        # 7 giorni fino all'ultimo con dati (28/11-4/12): solo 3/12 e 4/12. Costo per clic = spesa / clic, come lo calcola Meta.
        self.assertEqual(ads["sette"], {"dal": "2026-12-03", "al": "2026-12-04", "spesa": 5.4, "clic": 6, "impressioni": 800, "cpc": 0.9})
        self.assertEqual(ads["campagne"], [
            {"campagna": "Gita", "spesa": 3.5, "impressioni": 900, "clic": 10, "clic_link": 3, "interazioni": 0, "cpc": 0.35, "dal": "2026-11-25", "al": "2026-12-03",
             "verso_pagina": False, "risultato": {"tipo": "sito", "n": 3, "costo": 1.17}, "verdetto": "troppo pochi clic"},  # 10 clic: sotto i 20
            {"campagna": "Natale", "spesa": 3.0, "impressioni": 300, "clic": 0, "clic_link": 0, "interazioni": 0, "cpc": None, "dal": "2026-12-04", "al": "2026-12-04",
             "verso_pagina": False, "risultato": {"tipo": None, "n": 0, "costo": None}, "verdetto": "nessun clic"},
            # 11 reazioni e 1 condivisione: non si giudica dai clic. I totali di Meta (post_engagement) non si sommano.
            {"campagna": "Weekend", "spesa": 0.9, "impressioni": 100, "clic": 0, "clic_link": 0, "interazioni": 12, "cpc": None,
             "dal": "2026-12-04", "al": "2026-12-04", "verso_pagina": False, "risultato": {"tipo": "interazioni", "n": 12, "costo": 0.07}, "verdetto": "cercava interazioni, non clic"}])
        self.assertEqual(ads["media_cpc"], 0.74)  # 7,40 € / 10 clic
        self.assertEqual(ads["giorni"], [{"data": "2026-11-25", "spesa": 2.0}, {"data": "2026-12-03", "spesa": 1.5}, {"data": "2026-12-04", "spesa": 3.9}])
        s = {"ads_spesa_min": 3.0, "ads_clic_min": 20}
        v = lambda spesa, clic: cruscotto._verdetto({"spesa": spesa, "clic": clic, "cpc": cruscotto._cpc(spesa, clic)}, 0.10, s)
        self.assertEqual([v(2.0, 20), v(2.2, 20), v(2.0, 0), v(1.0, 19)], ["costa meno della media", "costa più della media", "ha speso troppo poco", "troppo pochi clic"])
        self.assertEqual(ads["valuta"], "EUR")
        self.assertEqual(cruscotto._nome_campagna("[01/12/2026] Promozione di www.fb.com/61596681000996"), "Promozione della Pagina Facebook")
        self.assertEqual(cruscotto._nome_campagna("Post di Instagram: Gita in tram"), "Post di Instagram: Gita in tram")

    def test_periodi(self):
        d = f"{self.r}/dati"
        P = cruscotto.dati(d, dt.date(2026, 12, 5))["periodi"]
        self.assertEqual(sorted(P), ["28", "7"])
        # Due giorni di Google su 7: il totale c'è, la percentuale no.
        self.assertEqual(P["7"]["google_impressioni"], {"dal": "2026-11-28", "al": "2026-12-04", "valore": 148, "giorni": 2,
                                                        "prima": None, "giorni_prima": 0, "delta": None})
        self.assertEqual(P["7"]["sito_visite"]["valore"], 54)
        # I follower sono un livello: l'ultimo valore, non una somma.
        self.assertEqual(P["7"]["ig_follower"], {"al": "2026-12-04", "valore": 35, "prima": None, "delta": None})
        # Fonti senza dati: niente numero, la pagina scrive «n.d.».
        self.assertIsNone(P["7"]["app_download"])
        self.assertIsNone(P["7"]["ads_cpc"])
        riga = lambda sp, cl: {"annuncio": "A", "campagna": "C", "id": "1", "spesa": sp, "impressioni": 100, "copertura": 90,
                               "clic": cl, "clic_link": 0, "azioni": {}}
        for g, sp, cl in (("2026-11-25", 2.0, 4), ("2026-12-03", 1.5, 6), ("2026-12-04", 3.0, 0)):
            scrivi_json(f"{d}/inserzioni/{g}.json", {"data": g, "valuta": "EUR", "righe": [riga(sp, cl)]})
        P = cruscotto.dati(d, dt.date(2026, 12, 5))["periodi"]
        # Costo per clic del periodo = spesa del periodo / clic del periodo; il 25/11 è nel periodo prima.
        self.assertEqual((P["7"]["ads_spesa"]["valore"], P["7"]["ads_clic"]["valore"], P["7"]["ads_cpc"]["valore"]), (4.5, 6, 0.75))
        self.assertEqual((P["7"]["ads_cpc"]["prima"], P["7"]["ads_cpc"]["delta"]), (0.5, None))
        self.assertEqual(P["28"]["ads_cpc"]["valore"], 0.65)

    def test_imbuto(self):
        d = f"{self.r}/dati"
        scrivi_json(f"{d}/inserzioni/2026-12-04.json", {"data": "2026-12-04", "valuta": "EUR", "righe": [
            {"annuncio": "A", "campagna": "C", "id": "1", "spesa": 1.0, "impressioni": 300, "copertura": 200, "clic": 9, "clic_link": 5, "azioni": {}}]})
        i = cruscotto.dati(d, dt.date(2026, 12, 5))["imbuto"]["7"]
        self.assertEqual((i["dal"], i["al"]), ("2026-11-28", "2026-12-04"))
        self.assertEqual(i["passi"][0], {"passo": "Ci hanno visto", "totale": 148 + 580 + 300, "parti": [
            {"fonte": "google", "valore": 148}, {"fonte": "instagram", "valore": 580}, {"fonte": "inserzioni", "valore": 300}]})
        # Le visite al sito sono divise per provenienza e non si confrontano con i clic: non sono le stesse persone.
        self.assertEqual([p["totale"] for p in i["passi"]], [1028, 4 + 18 + 5, 6, None, None])  # App Store senza dati: non zero
        self.assertEqual(i["passi"][2], {"passo": "Visite al sito", "totale": 6, "senza_confronto": True, "parti": [
            {"fonte": "google", "valore": 0, "nome": "da Google"}, {"fonte": "instagram", "valore": 2, "nome": "da Facebook e Instagram"},
            {"fonte": "sito", "valore": 4, "nome": "dirette e altre"}]})
        self.assertEqual([x.get("nome") for x in i["passi"][1]["parti"]], [None, "visite al profilo Instagram", "clic delle inserzioni verso il sito"])

    def test_google_play(self):
        d = f"{self.r}/dati"
        scrivi_json(f"{d}/google-play/scheda/2026-12-03.json", {"data": "2026-12-03", "righe": [
            {"fonte": "Other", "ricerca": "Other", "utm_source": "meta", "utm_campaign": "meta-android-dic26", "acquisizioni": 1, "visitatori": 4},
            {"fonte": "Google Play search", "ricerca": "arrivato", "utm_source": "Other", "utm_campaign": "Other", "acquisizioni": 2, "visitatori": 3}]})
        scrivi_json(f"{d}/google-play/scheda/2026-12-04.json", {"data": "2026-12-04", "righe": [
            {"fonte": "Other", "ricerca": "Other", "utm_source": "meta", "utm_campaign": "meta-android-dic26", "acquisizioni": 0, "visitatori": 2}]})
        for g, n, a in (("2026-12-03", 3, 13), ("2026-12-04", 1, 14)):
            scrivi_json(f"{d}/google-play/installazioni/{g}.json", {"data": g, "installazioni_utente": n, "disinstallazioni_utente": 0,
                                                                     "installazioni_dispositivo": n, "aggiornamenti": 0, "dispositivi_attivi": a})
        scrivi_json(f"{d}/google-play/crash/2026-12-04.json", {"data": "2026-12-04", "crash": 1, "anr": 0})
        p = cruscotto.dati(d, dt.date(2026, 12, 5))["play"]
        self.assertEqual(p["campagne"], [{"campagna": "meta-android-dic26", "visitatori": 6, "installazioni": 1}])
        self.assertEqual(p["fonti"], [{"fonte": "Other", "visitatori": 6, "installazioni": 1},
                                      {"fonte": "Google Play search", "visitatori": 3, "installazioni": 2}])
        self.assertEqual((p["installazioni"], p["crash"], p["ultimo"], p["attivi"]), (4, 1, "2026-12-04", 14))

    def test_google_play_senza_dati(self):
        p = cruscotto.dati(f"{self.r}/dati", dt.date(2026, 12, 5))["play"]
        self.assertEqual(p, {"fonti": [], "campagne": [], "installazioni": None, "crash": None, "ultimo": None, "attivi": None})

    def test_imbuto_con_google_play(self):
        d = f"{self.r}/dati"
        with open(f"{d}/conteggi.csv", "w") as f:
            f.write("data,app_primi_download,app_viste_scheda,play_installazioni,play_visite_scheda\n2026-12-04,2,10,1,6\n")
        i = cruscotto.dati(d, dt.date(2026, 12, 5))["imbuto"]["7"]["passi"]
        self.assertEqual(i[3], {"passo": "Scheda negli store", "totale": 16, "parti": [{"fonte": "app", "valore": 10}, {"fonte": "play", "valore": 6}]})
        self.assertEqual(i[4], {"passo": "Download nuovi", "totale": 3, "parti": [{"fonte": "app", "valore": 2}, {"fonte": "play", "valore": 1}]})

    def test_imbuto_senza_le_promozioni_della_pagina(self):
        # «Promozione di www.fb.com/…» porta alla Pagina Facebook: i suoi clic non sono clic verso il sito.
        d = f"{self.r}/dati"
        riga = lambda c, li: {"annuncio": "A", "campagna": c, "id": "1", "spesa": 1.0, "impressioni": 100, "copertura": 90, "clic": li, "clic_link": li, "azioni": {}}
        scrivi_json(f"{d}/inserzioni/2026-12-04.json", {"data": "2026-12-04", "valuta": "EUR", "righe": [
            riga("[01/12/2026] Promozione di www.fb.com/61596681000996", 62), riga("[01/12/2026] Promozione di Arrivato.app", 3),
            riga("Download iOS dicembre", 13)]})
        self.assertEqual(cruscotto._ads_giorno(f"{d}/inserzioni", dt.date(2026, 12, 4)), {"impressioni": 300, "clic_link": 13})

    def test_post_sponsorizzati_e_temi(self):
        d = f"{self.r}/dati"
        for n, giorno in (("3", "2026-11-22"), ("4", "2026-11-29")):
            scrivi_json(f"{d}/instagram/{n}.json", {"media_id": n, "coda": f"gita-{n}", "tipo": "FEED", "permalink": "https://www.instagram.com/p/B/",
                                                    "pubblicato": f"{giorno}T09:00:00+0000", "misure": {"2026-12-04": {"reach": 40}}})
        coda = [{"id": "gita-3", "caption": "Gita in tram della domenica: il 13"}, {"id": "gita-4", "caption": "Gita in tram della domenica: il 15"}]
        scrivi_json(f"{d}/inserzioni/2026-11-30.json", {"data": "2026-11-30", "valuta": "EUR", "righe": [
            {"annuncio": "A", "campagna": "Post di Instagram: Gita in tram della domen...", "id": "1", "spesa": 1.0, "impressioni": 300,
             "copertura": 200, "clic": 9, "clic_link": 5, "azioni": {}}]})
        post = {p["post"]: p for p in cruscotto.dati(d, dt.date(2026, 12, 5), coda)["post"]}
        # Il nome della campagna è tagliato e vale per tutte e due le gite: è sponsorizzata l'ultima uscita prima dell'inserzione.
        self.assertEqual((post["gita-3"]["sponsorizzato"], post["gita-4"]["sponsorizzato"]), (False, True))
        self.assertEqual((post["gita-3"]["tema"], post["2026-12-01-gita"]["tema"]), ("Gita in tram", "Altri post"))

    def test_temi_per_il_grafico(self):
        d = f"{self.r}/dati"
        for n, giorno, cop in (("3", "2026-11-22", 40), ("4", "2026-11-23", 60), ("5", "2026-12-03", 999)):
            scrivi_json(f"{d}/instagram/{n}.json", {"media_id": n, "coda": f"gita-{n}", "tipo": "FEED", "permalink": "https://www.instagram.com/p/B/",
                                                    "pubblicato": f"{giorno}T09:00:00+0000", "misure": {"2026-12-04": {"reach": cop}}})
        coda = [{"id": f"gita-{n}", "caption": "Gita in tram della domenica"} for n in "345"]
        t = cruscotto.dati(d, dt.date(2026, 12, 5), coda)["temi"]
        # Il post del 3/12 ha meno di 7 giorni e quello del setUp (1/12) pure: restano le due gite.
        self.assertEqual(t, {"temi": [{"tema": "Gita in tram", "post": 2, "mediana": 50, "pochi": True}], "tutti": 50, "post": 2,
                             "dal": "2026-11-07", "al": "2026-11-28"})
        from analisi import consigli
        pp = [{"tema": x, "copertura": c, "pubblicato": "2026-11-20", "sponsorizzato": False}
              for x, c in (("Uno", 900), ("Tre", 10), ("Tre", 20), ("Tre", 30))]
        s = {"post_finestra_giorni": 28, "post_eta_giorni": 7, "tema_post_min": 3}
        # Un tema con un post solo va in fondo anche se ha il numero più alto.
        self.assertEqual([r["tema"] for r in consigli.temi_tabella({"post": pp}, s, dt.date(2026, 12, 5))["temi"]], ["Tre", "Uno"])

    def test_consigli_nella_pagina_ed_errori_fuori(self):
        errori = []
        cruscotto.scrivi(f"{self.r}/dati", f"{self.r}/c.html", dt.date(2026, 12, 5), None, errori)
        self.assertEqual(errori, [])
        D = cruscotto.dati(f"{self.r}/dati", dt.date(2026, 12, 5))
        # Con due giorni di dati parla una sola regola: la ricerca del setUp, 30 volte in posizione 6.
        self.assertEqual([c["id"] for c in D["consigli"]["consigli"]], ["google-vicina"])
        self.assertIn({"id": "coda-da-approvare", "motivo": "Oggi il calendario dei post non si è caricato."}, D["consigli"]["in_attesa"])

    def test_miniatura_e_titolo_dalla_coda(self):
        coda = [{"id": "2026-12-01-gita", "type": "carousel", "images": ["img/gita-01.jpg", "img/gita-02.jpg"],
                 "caption": "Gita in tram della domenica: il 13 da piazza Castello alla Gran Madre, poi su ai Cappuccini.\n\n1. Sali..."},
                {"id": "altro", "image": "../segreto.jpg", "caption": "x"}]
        p = cruscotto.dati(f"{self.r}/dati", dt.date(2026, 12, 5), coda)["post"][0]
        # L'immagine viene dal nostro sito: i link alle immagini di Instagram scadono.
        self.assertEqual(p["immagine"], "https://arriva-to.it/social/img/gita-01.jpg")
        self.assertEqual(p["tipo"], "carosello")  # per Instagram era FEED
        self.assertEqual(p["titolo"], "Gita in tram della domenica: il 13 da piazza Castello alla Gran…")
        self.assertEqual(cruscotto._dalla_coda(coda)["altro"]["immagine"], None)  # percorso strano: niente miniatura
        self.assertEqual(cruscotto._dalla_coda([{"id": "r", "cover": "img/c.jpg", "video": "video/v.mp4"}])["r"]["immagine"],
                         "https://arriva-to.it/social/img/c.jpg")
        lungo = "Weekend a Torino tra mercatini mostre concerti e passeggiate lungo il fiume con tutta la famiglia e gli amici"
        self.assertEqual(cruscotto._titolo(lungo), "Weekend a Torino tra mercatini mostre concerti e passeggiate lungo il…")

    def test_pagina(self):
        out = f"{self.r}/docs/index.html"
        self.assertTrue(cruscotto.scrivi(f"{self.r}/dati", out, dt.date(2026, 12, 5)))
        with open(out, encoding="utf-8") as f:
            html = f.read()
        self.assertIn("const D = {", html)
        self.assertNotIn("/*DATI*/", html)
        # Chi condivide il link vede la copertina: indirizzo intero, perché i social non seguono quelli relativi.
        self.assertIn('<meta property="og:image" content="https://flbanca.github.io/arrivato-dati/copertina.png">', html)
        self.assertIn('<meta name="twitter:card" content="summary_large_image">', html)
        self.assertFalse(cruscotto.scrivi(f"{self.r}/dati", out, dt.date(2026, 12, 5)))  # niente di nuovo, file intatto

    def test_testo_che_chiude_lo_script_non_rompe_la_pagina(self):
        scrivi_json(f"{self.r}/dati/cloudflare/2026-12-03.json", {"data": "2026-12-03", "righe": [
            {"percorso": "/", "provenienza": "</script><b>", "dispositivo": "mobile", "paese": "IT", "pagine_viste": 1, "visite": 1}]})
        out = f"{self.r}/i.html"
        cruscotto.scrivi(f"{self.r}/dati", out, dt.date(2026, 12, 5))
        with open(out, encoding="utf-8") as f:
            html = f.read()
        # Il testo raccolto non aggiunge chiusure: tante chiusure quante aperture del modello.
        self.assertEqual(html.count("</script>"), html.count("<script>"))
        self.assertIn("<\\/script><b>", html)
