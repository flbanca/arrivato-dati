# Post di Instagram e Facebook: misura a 7 giorni, mediane per tipo, settimana dell'account, post da approvare.
import datetime as dt
import glob
import os
import statistics

from raccolta.comune import ROMA, leggi_json


def _ora(ts):
    return dt.datetime.fromisoformat(ts.replace("+0000", "+00:00"))


def carica(cartella):
    posts = []
    for f in sorted(glob.glob(os.path.join(cartella, "*.json"))):
        p = leggi_json(f)
        if not p or "pubblicato" not in p:
            continue
        p["ora"] = _ora(p["pubblicato"])
        p["giorno"] = p["ora"].astimezone(ROMA).date()
        posts.append(p)
    return posts


def misura_a(post, eta_giorni):
    """La prima misura presa almeno `eta_giorni` dopo la pubblicazione; se il post è più giovane, l'ultima."""
    date = sorted(post.get("misure", {}))
    if not date:
        return None, None
    scelta = next((d for d in date if (dt.date.fromisoformat(d) - post["giorno"]).days >= eta_giorni), date[-1])
    return post["misure"][scelta], (dt.date.fromisoformat(scelta) - post["giorno"]).days


def della_settimana(posts, giorni):
    dentro = set(giorni)
    return sorted((p for p in posts if p["giorno"] in dentro), key=lambda p: p["ora"])


def mediane(posts, fino_a, finestra_giorni, eta_giorni, metriche):
    da = fino_a - dt.timedelta(days=finestra_giorni - 1)
    valori = {}
    for p in posts:
        if not da <= p["giorno"] <= fino_a:
            continue
        m, _ = misura_a(p, eta_giorni)
        if m is None:
            continue
        per_tipo = valori.setdefault(p.get("tipo", "?"), {})
        for k in metriche:
            if k in m:
                per_tipo.setdefault(k, []).append(m[k])
    return {t: {k: statistics.median(v) for k, v in ms.items()} for t, ms in valori.items()}


def account(cartella, giorni):
    out = {"giorni": 0, "copertura_somma": 0, "visite_profilo": 0, "tocchi_link": 0, "follower": None}
    for g in giorni:
        a = leggi_json(os.path.join(cartella, f"{g.isoformat()}.json"))
        if not a:
            continue
        out["giorni"] += 1
        out["copertura_somma"] += a.get("reach") or 0
        out["visite_profilo"] += a.get("profile_views") or 0
        out["tocchi_link"] += a.get("website_clicks") or 0
        out["follower"] = a.get("follower_alla_raccolta", out["follower"])
    return out


def da_approvare(coda_posts, da, giorni=7):
    """Post con controlli da fare e non ancora approvati, in uscita nei `giorni` da `da` (date di Torino)."""
    a = da + dt.timedelta(days=giorni)
    out = []
    for p in coda_posts:
        if not p.get("check_before") or p.get("approved") is True or p.get("status") not in (None, "scheduled"):
            continue
        quando = dt.datetime.fromisoformat(p["publish_at"]).astimezone(ROMA)
        if da <= quando.date() < a:
            out.append({"id": p["id"], "giorno": quando.date(), "ora": quando.strftime("%H:%M"),
                        "controlli": list(p["check_before"]), "_q": quando})
    out.sort(key=lambda x: x["_q"])
    for x in out:
        del x["_q"]
    return out
