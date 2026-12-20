# Riepilogo giornaliero in CSV, ricalcolato da zero dai file di dati/ a ogni raccolta.
import csv
import glob
import io
import os

from . import vendite
from .comune import leggi_json, stessa_voce

CAMPI = ["data", "google_impressioni", "google_clic", "ig_copertura", "ig_visite_profilo", "ig_tocchi_link",
         "ig_follower", "sito_visite", "sito_pagine_viste", "app_primi_download", "app_viste_scheda",
         "play_installazioni", "play_visite_scheda"]


def _date(radice, sotto):
    return {os.path.basename(p)[:-5] for p in glob.glob(f"{radice}/{sotto}/????-??-??.json")}


def riga(radice, data):
    r = {c: "" for c in CAMPI}
    r["data"] = data
    sc = leggi_json(f"{radice}/search-console/{data}.json")
    pagine = [x for s in sc["siti"].values() for x in s["pagine"]] if sc else []
    if pagine:  # file senza righe = Google non ha ancora dati per quel giorno, non zero
        r["google_impressioni"] = sum(x["impressioni"] for x in pagine)
        r["google_clic"] = sum(x["clic"] for x in pagine)
    ig = leggi_json(f"{radice}/instagram/account/{data}.json")
    if ig:
        r["ig_copertura"] = ig.get("reach", "")
        r["ig_visite_profilo"] = ig.get("profile_views", "")
        r["ig_tocchi_link"] = ig.get("website_clicks", "")
        r["ig_follower"] = ig.get("follower_alla_raccolta", "")
    cf = leggi_json(f"{radice}/cloudflare/{data}.json")
    if cf:
        r["sito_visite"] = sum(x["visite"] for x in cf["righe"])
        r["sito_pagine_viste"] = sum(x["pagine_viste"] for x in cf["righe"])
    # App Store: download nuovi (non aggiornamenti né reinstallazioni) e visite alla scheda dello Store.
    dl = leggi_json(f"{radice}/app-store/download/{data}.json")
    if dl:
        r["app_primi_download"] = sum(x["conteggi"] for x in dl["righe"] if stessa_voce(x.get("Download Type"), "First-time Download"))
    # I report di vendita, quando ci sono, vincono: sono i numeri esatti che mostra App Store Connect.
    ven = leggi_json(f"{radice}/app-store/vendite/{data}.json")
    if ven:
        r["app_primi_download"] = vendite.nuovi(ven)
    sch = leggi_json(f"{radice}/app-store/scheda/{data}.json")
    if sch:
        r["app_viste_scheda"] = sum(x["conteggi"] for x in sch["righe"] if stessa_voce(x.get("Event"), "Page view"))
    # Google Play: persone che installano per la prima volta (non i dispositivi) e visite alla scheda di Play.
    pi = leggi_json(f"{radice}/google-play/installazioni/{data}.json")
    if pi:
        r["play_installazioni"] = pi["installazioni_utente"]
    ps = leggi_json(f"{radice}/google-play/scheda/{data}.json")
    if ps:
        r["play_visite_scheda"] = sum(x["visitatori"] for x in ps["righe"])
    return r


def scrivi(radice):
    date = sorted(_date(radice, "search-console") | _date(radice, "instagram/account") | _date(radice, "cloudflare")
                  | _date(radice, "app-store/download") | _date(radice, "app-store/scheda") | _date(radice, "app-store/vendite")
                  | _date(radice, "google-play/installazioni") | _date(radice, "google-play/scheda"))
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=CAMPI, lineterminator="\n")
    w.writeheader()
    for d in date:
        w.writerow(riga(radice, d))
    percorso = f"{radice}/conteggi.csv"
    try:
        with open(percorso, encoding="utf-8") as f:
            if f.read() == buf.getvalue():
                return False
    except FileNotFoundError:
        pass
    os.makedirs(radice, exist_ok=True)
    with open(percorso, "w", encoding="utf-8") as f:
        f.write(buf.getvalue())
    return True
