// Logica pura della pagina «Eventi in città» (docs/eventi.html): niente DOM, niente rete.
// Nel browser è uno script classico e mette le funzioni in window.Eventi; con node si importa
// (docs/eventi.test.mjs). La specifica è docs/superpowers/specs/2026-12-09-pannello-eventi-design.md
// nel repo flbanca/arrivato.
(function (radice) {
  "use strict";

  const ISSUE = "https://github.com/flbanca/arrivato-app/issues/new";
  const ZONA = "Europe/Rome";
  const AZIONI_CON_ID = ["togli", "fai-entrare", "citta-si", "citta-no"];
  const NUMERI_HOME = [1, 3, 5];
  // Gli id delle schede sono nomi di file: lettere minuscole, cifre e trattini. Un id diverso
  // non finisce in una issue, perché potrebbe aggiungere righe al blocco che il workflow legge.
  const ID_VALIDO = /^[a-z0-9][a-z0-9-]*$/;

  // Il nome è un dato: in una riga sola, senza a capo.
  const riga = (s) => String(s == null ? "" : s).replace(/\s+/g, " ").trim();

  // Titolo, blocco per la macchina e frase per le persone di ogni azione.
  function richiesta(azione, opz) {
    const o = opz || {};
    const nome = riga(o.nome);
    if (AZIONI_CON_ID.includes(azione)) {
      if (!ID_VALIDO.test(String(o.id || ""))) throw new Error("id non valido");
      const testi = {
        "togli": ["Pannello: togli " + nome, "Togli dall'app: " + nome + "."],
        "fai-entrare": ["Pannello: fai entrare " + nome, "Fai entrare nell'app: " + nome + "."],
        "citta-si": ["Pannello: " + nome + " per tutta la città", "Mostra a tutta la città: " + nome + "."],
        "citta-no": ["Pannello: " + nome + " solo sulle fermate", "Mostra solo sulle fermate: " + nome + "."],
      }[azione];
      return { titolo: testi[0], corpo: "pannello: " + azione + "\nid: " + o.id + "\n\n" + testi[1] };
    }
    if (azione === "citta-accesi") {
      return { titolo: "Pannello: accendi i consigli per tutta la città",
        corpo: "pannello: citta-accesi\n\nAccendi i consigli per tutta la città." };
    }
    if (azione === "citta-spenti") {
      return { titolo: "Pannello: spegni i consigli per tutta la città",
        corpo: "pannello: citta-spenti\n\nSpegni i consigli per tutta la città: l'app mostra solo quelli delle fermate." };
    }
    if (azione === "in-home") {
      const n = Number(o.numero);
      if (!Number.isInteger(n) || n < 1 || n > 5) throw new Error("numero fuori dai limiti");
      const quanti = n === 1 ? "1 consiglio" : n + " consigli";
      return { titolo: "Pannello: " + quanti + " in Home",
        corpo: "pannello: in-home\nnumero: " + n + "\n\nMostra " + quanti + " in Home." };
    }
    throw new Error("azione sconosciuta: " + azione);
  }

  // Il link che apre la issue già compilata su arrivato-app, con l'etichetta «pannello».
  function urlIssue(azione, opz) {
    const r = richiesta(azione, opz);
    return ISSUE + "?labels=pannello&title=" + encodeURIComponent(r.titolo) + "&body=" + encodeURIComponent(r.corpo);
  }

  const tempo = (s) => { const t = Date.parse(s); return Number.isNaN(t) ? null : t; };

  // Gli eventi in corso o futuri (ordinati per inizio) e quelli finiti (prima i più recenti).
  // Un evento senza «fine» leggibile non è finito.
  function raggruppa(eventi, adesso) {
    const ora = adesso instanceof Date ? adesso.getTime() : Number(adesso);
    const inCorso = [], finiti = [];
    for (const e of eventi || []) {
      const fine = tempo(e && e.fine);
      (fine != null && fine < ora ? finiti : inCorso).push(e);
    }
    const ini = (e) => tempo(e.inizio) ?? Infinity;
    inCorso.sort((a, b) => ini(a) - ini(b));
    finiti.sort((a, b) => tempo(b.fine) - tempo(a.fine));
    return { inCorso, finiti };
  }

  const parti = (t, opz) => {
    const o = {};
    for (const p of new Intl.DateTimeFormat("it-IT", Object.assign({ timeZone: ZONA }, opz)).formatToParts(new Date(t))) o[p.type] = p.value;
    return o;
  };

  // «7 dic – 13 dic», giorni di Torino. Un giorno solo si scrive una volta.
  function date(inizio, fine) {
    const a = tempo(inizio), b = tempo(fine);
    const g = (t) => { const p = parti(t, { day: "numeric", month: "short" }); return p.day + " " + p.month.replace(".", ""); };
    if (a == null && b == null) return "date non indicate";
    if (a == null) return "fino al " + g(b);
    if (b == null) return "dal " + g(a);
    return g(a) === g(b) ? g(a) : g(a) + " – " + g(b);
  }

  // «alle 18:00 del 9 dicembre», ora di Torino.
  function aggiornato(quando) {
    const t = tempo(quando);
    if (t == null) return null;
    const p = parti(t, { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit", hourCycle: "h23" });
    const d = Number(p.day);
    const giorno = d === 1 ? "del 1°" : (d === 8 || d === 11 ? "dell'" : "del ") + d;
    return "alle " + p.hour + ":" + p.minute + " " + giorno + " " + p.month;
  }

  // «7 dic» da una data di calendario «2026-12-07» (è già un giorno di Torino: niente fusi).
  const MESI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"];
  function giorno(s) {
    const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(s || ""));
    return m && +m[2] >= 1 && +m[2] <= 12 ? Number(m[3]) + " " + MESI[+m[2] - 1] : null;
  }

  // Solo link https: tutto il resto si mostra come testo.
  function https(u) {
    try { const x = new URL(String(u)); return x.protocol === "https:" ? x.href : null; } catch (e) { return null; }
  }

  // Il nome del sito della fonte, senza «www.».
  function sito(u) {
    const h = https(u);
    return h ? new URL(h).hostname.replace(/^www\./, "") : null;
  }

  const api = { urlIssue, richiesta, raggruppa, date, aggiornato, giorno, https, sito, NUMERI_HOME };
  if (typeof module === "object" && module.exports) module.exports = api;
  else radice.Eventi = api;
})(typeof globalThis !== "undefined" ? globalThis : this);
