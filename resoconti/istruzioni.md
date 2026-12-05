# Istruzioni per la sessione del lunedì

Questo è il testo che riceve la sessione settimanale di Claude Code, che sia lanciata a mano («fai il resoconto») o programmata ogni lunedì alle 8 di Torino.

## Repository

- `flbanca/arrivato-dati` (privato): lettura e scrittura, solo con rami e PR.
- `flbanca/arrivato-app`: lettura; PR solo per le piccole correzioni.
- `flbanca/arrivato`: solo lettura, per `docs/roadmap.md`.

Un'attività programmata deve avere accesso a tutti e tre.

Se `gh` non funziona (non installato, non autenticato, senza accesso a uno dei tre repository): fermati, non fare push di niente e descrivi il problema nel messaggio finale della sessione.

## Prima di cominciare

1. **I dati di oggi.** In `flbanca/arrivato-dati`, `git fetch origin` e poi `git log origin/main --oneline -30`. Deve esserci il commit `dati: raccolta del <oggi>`, con la data di oggi a Torino (`TZ=Europe/Rome date +%F`).
   - Se non c'è, aspetta: `git fetch origin` ogni 10 minuti, per al massimo 60 minuti.
   - Se la sessione non può aspettare (niente attese possibili), non aspettare: fermati subito e scrivi nella issue «Resoconto settimana xx» che i dati di oggi non c'erano ancora.
   - Se dopo 60 minuti manca ancora, apri la issue «Resoconto settimana xx» (o aggiorna quella aperta) scrivendo che mancano i dati di oggi, e fermati.
   - Non rigenerare mai i numeri da dati vecchi.
2. **Il file dei numeri.** È `resoconti/<ultima settimana completa>-numeri.md` (per esempio `2026-S49-numeri.md` il lunedì 7 dicembre 2026), preso da `origin/main` dopo quel commit. Non modificarlo.
3. **Il resoconto precedente non ancora unito.** Esegui `gh pr list --repo flbanca/arrivato-dati --state open --search "head:dati/resoconto-"`.
   - Se c'è una PR aperta, il nuovo ramo parte da quel ramo, non da `main`. Il resoconto precedente e `azioni.json` si prendono da quel ramo.
   - Il file dei numeri invece si prende sempre da `origin/main` (su quel ramo è vecchio): `git checkout origin/main -- resoconti/<settimana>-numeri.md`.
   - In cima alla descrizione della nuova PR scrivi «Dipende dalla #N, ancora da unire», con il numero della PR precedente.
   - Se non ce n'è, il ramo parte da `origin/main`.

## Cosa fare

1. Leggi `metodo.md` e seguilo passo per passo. Leggi anche `azioni.json` e l'ultimo resoconto (dal ramo giusto, vedi sopra).
2. Per le guide, leggi le schede in `flbanca/arrivato-app` (`schede/luoghi`, `schede/eventi`). Le pagine generate non sono nel repository: si ottengono con `python3 -m motore build --out _site` (in `_site/come-arrivare/`). Le pagine pubblicate sono su https://arriva-to.it/come-arrivare/.
3. Scrivi `resoconti/AAAA-Sxx.md` e aggiorna `azioni.json` secondo il formato di `metodo.md`.
   - Fai un ramo `dati/resoconto-AAAA-Sxx` e una PR su `arrivato-dati` con questi due file. Il titolo è `docs(dati): resoconto settimana xx`.
   - Non unirla.
4. Per ogni piccola correzione decisa, al massimo 5 in tutto:
   - fai un ramo `site/fix-<argomento>` su `flbanca/arrivato-app`;
   - modifica solo la scheda;
   - esegui, in quest'ordine: `python3 -m motore check`, poi `python3 -m motore build --out _site`, poi `python3 -m unittest discover -s tests`. Se uno fallisce, niente PR: scrivilo nella issue;
   - apri una PR che cita l'azione. Non unirla.
5. Apri la issue «Resoconto settimana xx» su `arrivato-dati`. Il corpo contiene:
   - le tre righe «In breve»;
   - le azioni come lista di controllo, con i link alle PR;
   - le proposte grandi;
   - i post da approvare.

## Regole

- Non unire mai niente. Non pubblicare niente. Non toccare `social/posts.json` né `social-publish`.
- Testo in italiano, senza emoji.
- L'editore è Francesca La Banca. Mai nominare altre società.
- Percorsi solo da GTFS e MaTO. Fatti sugli eventi solo da fonti ufficiali citate. Se un dato non c'è, scrivi che non c'è.
- Numeri onesti: niente stime inventate, campioni piccoli detti come piccoli. «n.d.» non è 0. «Nessuna modifica questa settimana» va bene.
- Commit con scope `dati` (`arrivato-dati`) o `site` (`arrivato-app`). Ogni commit finisce con la riga Co-Authored-By del modello in uso, per esempio `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Le PR finiscono con `🤖 Generated with [Claude Code](https://claude.com/claude-code)`. È l'unica emoji ammessa: è un'attribuzione, non testo.
- In `pubblico/` mai testo delle ricerche.
