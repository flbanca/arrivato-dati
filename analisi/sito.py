# Visite al sito da Cloudflare Web Analytics, per pagina e per provenienza. Giorni di Torino.
import os

from raccolta.comune import leggi_json


def _righe(cartella, giorni):
    for g in giorni:
        d = leggi_json(os.path.join(cartella, f"{g.isoformat()}.json"))
        if d is not None:
            yield d.get("righe", [])


def totali(cartella, giorni):
    out = {"giorni": 0, "visite": 0, "pagine_viste": 0}
    for righe in _righe(cartella, giorni):
        out["giorni"] += 1
        for r in righe:
            out["visite"] += r["visite"]
            out["pagine_viste"] += r["pagine_viste"]
    return out


def per_percorso(cartella, giorni):
    out = {}
    for righe in _righe(cartella, giorni):
        for r in righe:
            t = out.setdefault(r["percorso"], {"visite": 0, "pagine_viste": 0})
            t["visite"] += r["visite"]
            t["pagine_viste"] += r["pagine_viste"]
    return out


def per_provenienza(cartella, giorni):
    out = {}
    for righe in _righe(cartella, giorni):
        for r in righe:
            k = r["provenienza"] or "(diretto)"
            out[k] = out.get(k, 0) + r["visite"]
    return out


# Domini da cui arrivano i clic sui link citati dagli assistenti AI. Si confronta il dominio intero o un suo
# sottodominio (www.perplexity.ai sì, notchatgpt.com no).
ASSISTENTI = {
    "chatgpt.com": "ChatGPT", "chat.openai.com": "ChatGPT",
    "perplexity.ai": "Perplexity",
    "copilot.microsoft.com": "Copilot",
    "gemini.google.com": "Gemini", "bard.google.com": "Gemini",
    "claude.ai": "Claude",
    "chat.mistral.ai": "Le Chat",
    "meta.ai": "Meta AI",
    "chat.deepseek.com": "DeepSeek",
    "grok.com": "Grok",
}


def assistente(provenienza):
    for dominio, nome in ASSISTENTI.items():
        if provenienza == dominio or provenienza.endswith("." + dominio):
            return nome
    return None


def per_assistente(cartella, giorni):
    out = {}
    for righe in _righe(cartella, giorni):
        for r in righe:
            nome = assistente(r["provenienza"] or "")
            if nome:
                out[nome] = out.get(nome, 0) + r["visite"]
    return out
