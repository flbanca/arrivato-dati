import test from "node:test";
import assert from "node:assert/strict";
import worker, { avvia } from "./worker.js";

test("chiama workflow_dispatch su main con il token", async () => {
  const chiamate = [];
  await avvia({ GITHUB_TOKEN: "finto" }, async (url, opzioni) => {
    chiamate.push([url, opzioni]);
    return { status: 204 };
  });
  assert.equal(chiamate.length, 1);
  const [url, opzioni] = chiamate[0];
  assert.match(url, /flbanca\/arrivato-dati\/actions\/workflows\/raccolta\.yml\/dispatches$/);
  assert.equal(opzioni.method, "POST");
  assert.equal(opzioni.headers.Authorization, "Bearer finto");
  assert.match(opzioni.headers["User-Agent"], /^arrivaTO-dati\/1\.0 \(unofficial;/);
  assert.deepEqual(JSON.parse(opzioni.body), { ref: "main" });
});

test("una risposta diversa da 204 è un errore, senza il token nel messaggio", async () => {
  await assert.rejects(
    avvia({ GITHUB_TOKEN: "segretissimo" }, async () => ({ status: 401 })),
    (e) => /401/.test(e.message) && !/segretissimo/.test(e.message),
  );
});

test("senza il segreto non chiama nessuno", async () => {
  let chiamato = false;
  await assert.rejects(avvia({}, async () => ((chiamato = true), { status: 204 })), /GITHUB_TOKEN/);
  assert.equal(chiamato, false);
});

test("non espone pagine", async () => {
  assert.equal((await worker.fetch()).status, 404);
});
