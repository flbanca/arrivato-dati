# Istruzioni per la sessione del lunedì

Questo è il testo che riceve la sessione settimanale di Claude Code, che sia lanciata a mano («fai il resoconto») o programmata ogni lunedì alle 8 di Torino.

## Cosa fare

1. Lavora su `flbanca/arrivato-dati`, ramo `main` aggiornato. La settimana da trattare è l'ultima completa: in `resoconti/` c'è il suo `AAAA-Sxx-numeri.md`.
   - Se il file manca o è vecchio, generalo con `python3 -m analisi`. Se non riesci, scrivi nella issue che i numeri mancano e fermati.
2. Leggi `metodo.md` e seguilo passo per passo. Leggi anche `azioni.json` e l'ultimo resoconto.
3. Per le guide, leggi le schede in `flbanca/arrivato-app` (`schede/luoghi`, `schede/eventi`) e le pagine generate in `come-arrivare/`.
4. Scrivi `resoconti/AAAA-Sxx.md` e aggiorna `azioni.json`.
   - Fai un ramo `dati/resoconto-AAAA-Sxx` e una PR su `arrivato-dati` con questi due file. Il titolo è `docs(dati): resoconto settimana xx`.
   - Non unirla.
5. Per ogni piccola correzione decisa, al massimo 5 in tutto:
   - fai un ramo `site/fix-<argomento>` su `flbanca/arrivato-app`;
   - modifica solo la scheda;
   - esegui `python3 -m motore` e i test del sito (`python3 -m unittest discover -s tests`);
   - apri una PR che cita l'azione. Non unirla.
6. Apri la issue «Resoconto settimana xx» su `arrivato-dati`. Il corpo contiene:
   - le tre righe «In breve»;
   - le azioni come lista di controllo, con i link alle PR;
   - le proposte grandi;
   - i post da approvare.

## Regole

- Non unire mai niente. Non pubblicare niente. Non toccare `social/posts.json` né `social-publish`.
- Testo in italiano, senza emoji. Mai il nome di una società diversa da «Francesca La Banca» come editore.
- Percorsi solo da GTFS e MaTO. Fatti sugli eventi solo da fonti ufficiali citate. Se un dato non c'è, scrivi che non c'è.
- Numeri onesti: niente stime inventate, campioni piccoli detti come piccoli. «Nessuna modifica questa settimana» va bene.
- Commit con scope `dati` (`arrivato-dati`) o `site` (`arrivato-app`), e la riga `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Le PR finiscono con `🤖 Generated with [Claude Code](https://claude.com/claude-code)`.
- In `pubblico/` mai testo delle ricerche.
