// Test della logica pura di docs/eventi.js: node --test docs/eventi.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const E = require("./eventi.js");
const esempio = JSON.parse(readFileSync(new URL("../tests/pannello-esempio.json", import.meta.url), "utf8"));
const ID = "apertura-biblioteca-centrale-11-dicembre-2026";
const NOME = "Apertura della nuova Biblioteca Centrale, 11-13 dicembre 2026";

// Rilegge titolo e corpo dal link, per confrontarli con il testo atteso.
function leggi(url) {
  const u = new URL(url);
  assert.equal(u.origin + u.pathname, "https://github.com/flbanca/arrivato-app/issues/new");
  assert.equal(u.searchParams.get("labels"), "pannello");
  return { titolo: u.searchParams.get("title"), corpo: u.searchParams.get("body") };
}

test("togli", () => {
  assert.deepEqual(leggi(E.urlIssue("togli", { id: ID, nome: NOME })), {
    titolo: "Pannello: togli " + NOME,
    corpo: `pannello: togli\nid: ${ID}\n\nTogli dall'app: ${NOME}.`,
  });
});

test("fai entrare", () => {
  assert.deepEqual(leggi(E.urlIssue("fai-entrare", { id: ID, nome: NOME })), {
    titolo: "Pannello: fai entrare " + NOME,
    corpo: `pannello: fai-entrare\nid: ${ID}\n\nFai entrare nell'app: ${NOME}.`,
  });
});

test("città sì e no", () => {
  assert.deepEqual(leggi(E.urlIssue("citta-si", { id: ID, nome: NOME })), {
    titolo: `Pannello: ${NOME} per tutta la città`,
    corpo: `pannello: citta-si\nid: ${ID}\n\nMostra a tutta la città: ${NOME}.`,
  });
  assert.deepEqual(leggi(E.urlIssue("citta-no", { id: ID, nome: NOME })), {
    titolo: `Pannello: ${NOME} solo sulle fermate`,
    corpo: `pannello: citta-no\nid: ${ID}\n\nMostra solo sulle fermate: ${NOME}.`,
  });
});

test("consigli per tutta la città accesi e spenti, senza id", () => {
  assert.deepEqual(leggi(E.urlIssue("citta-accesi")), {
    titolo: "Pannello: accendi i consigli per tutta la città",
    corpo: "pannello: citta-accesi\n\nAccendi i consigli per tutta la città.",
  });
  const spenti = leggi(E.urlIssue("citta-spenti"));
  assert.equal(spenti.titolo, "Pannello: spegni i consigli per tutta la città");
  assert.match(spenti.corpo, /^pannello: citta-spenti\n\nSpegni /);
  assert.doesNotMatch(spenti.corpo, /id:/);
});

test("quanti in Home", () => {
  assert.deepEqual(leggi(E.urlIssue("in-home", { numero: 5 })), {
    titolo: "Pannello: 5 consigli in Home",
    corpo: "pannello: in-home\nnumero: 5\n\nMostra 5 consigli in Home.",
  });
  assert.equal(leggi(E.urlIssue("in-home", { numero: 1 })).titolo, "Pannello: 1 consiglio in Home");
  assert.throws(() => E.urlIssue("in-home", { numero: 6 }));
  assert.throws(() => E.urlIssue("in-home", { numero: 0 }));
});

test("il link è codificato: niente & o # che spezzano la query", () => {
  const url = E.urlIssue("togli", { id: "concerto-palazzetto-20-dicembre-2026", nome: "Rock & #1 <dal vivo>" });
  assert.doesNotMatch(url.split("?")[1], /[ <>#]/);
  assert.equal(leggi(url).titolo, "Pannello: togli Rock & #1 <dal vivo>");
});

test("un nome su più righe resta su una riga; un id strano non diventa una issue", () => {
  assert.equal(leggi(E.urlIssue("togli", { id: ID, nome: "a\nid: altro" })).titolo, "Pannello: togli a id: altro");
  assert.throws(() => E.urlIssue("togli", { id: "x\npannello: citta-spenti", nome: "x" }));
  assert.throws(() => E.urlIssue("togli", { nome: "x" }));
  assert.throws(() => E.urlIssue("cancella", { id: ID }));
});

test("i finiti vanno nel loro gruppo", () => {
  const { inCorso, finiti } = E.raggruppa(esempio.eventi, new Date("2026-12-09T18:00:00+01:00"));
  assert.deepEqual(inCorso.map((e) => e.id),
    ["villaggio-di-natale-2026", ID, "concerto-palazzetto-20-dicembre-2026"]);
  assert.deepEqual(finiti.map((e) => e.id), ["mercatino-sant-ambrogio-2026"]);
  // Al minuto della fine non è ancora finito; un minuto dopo sì.
  const ev = [{ id: "a", inizio: "2026-12-07T00:00:00+01:00", fine: "2026-12-13T17:00:00+01:00" }, { id: "b", fine: null }];
  assert.equal(E.raggruppa(ev, Date.parse("2026-12-13T17:00:00+01:00")).finiti.length, 0);
  assert.deepEqual(E.raggruppa(ev, Date.parse("2026-12-13T17:01:00+01:00")).finiti.map((e) => e.id), ["a"]);
});

test("date in ora di Torino", () => {
  assert.equal(E.date("2026-12-07T00:00:00+01:00", "2026-12-13T17:00:00+01:00"), "7 dic – 13 dic");
  // Le 23:30 UTC del 6 sono già il 7 a Torino.
  assert.equal(E.date("2026-12-06T23:30:00Z", "2026-12-07T10:00:00Z"), "7 dic");
  assert.equal(E.date(null, "2026-12-13T17:00:00+01:00"), "fino al 13 dic");
  assert.equal(E.aggiornato("2026-12-09T17:00:00Z"), "alle 18:00 del 9 dicembre");
  assert.equal(E.aggiornato("2026-12-08T08:05:00+01:00"), "alle 08:05 dell'8 dicembre");
  assert.equal(E.aggiornato("2026-12-01T10:00:00+01:00"), "alle 10:00 del 1° dicembre");
  assert.equal(E.aggiornato("boh"), null);
  assert.equal(E.giorno("2026-12-07"), "7 dic");
  assert.equal(E.giorno(null), null);
});

test("solo link https; il sito della fonte senza www", () => {
  assert.equal(E.sito("https://www.comune.torino.it/eventi/x"), "comune.torino.it");
  assert.equal(E.sito(null), null);
  assert.equal(E.https("javascript:alert(1)"), null);
  assert.equal(E.https("http://esempio.it/"), null);
});
