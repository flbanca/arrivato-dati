# Metodo del resoconto settimanale

Ogni settimana si fa la stessa analisi. Per migliorarla si modifica questo file, con una PR.

## Ingressi

- `resoconti/AAAA-Sxx-numeri.md`: i numeri della settimana appena finita (lo scrive la raccolta).
- `azioni.json`: le azioni aperte, con effetto atteso e data di verifica.
- `analisi/soglie.json`: le soglie.
- I resoconti delle settimane prima, in `resoconti/`.
- Il sito: `flbanca/arrivato-app` (`schede/`, `come-arrivare/`, `social/posts.json`).

## Passi

1. **Numeri.** Questa settimana contro la settimana prima e contro la media delle 4 settimane prima.
   - Google: impressioni, clic, CTR e posizione per guida.
   - Social: copertura, salvati, condivisioni, visite al profilo e tocchi sul link, per post.
   - Sito: visite e provenienze.
   - Riportare quanti giorni hanno dati. Con meno di 5 giorni su 7, dirlo e non trarre conclusioni.
2. **Azioni passate.** Per ogni azione in «Azioni da verificare»:
   - confrontare il valore di oggi con quello atteso;
   - scrivere l'esito in `azioni.json`: `riuscita`, `non riuscita` oppure, se mancano dati, lasciare `aperta` e spostare la verifica di una settimana, al massimo due volte;
   - un'azione `non riuscita` si annulla, con una PR che la riporta indietro, solo se ha peggiorato qualcosa.
3. **Opportunità.** Partire dai «Candidati sopra soglia» del file dei numeri:
   - guide con molte impressioni e CTR basso: riscrivere titolo e descrizione;
   - guide in posizione 8–20: rafforzare il contenuto (domande frequenti vere, collegamenti tra guide);
   - ricerche frequenti senza guida: proporre una guida nuova;
   - post sopra o sotto la mediana del loro tipo: cercare cosa li distingue (tema, orario, formato). Servono almeno 3 post per tipo prima di parlare di tendenza.
4. **Al massimo 5 azioni.** Ognuna con:
   - la prova (i numeri);
   - l'effetto atteso, misurabile;
   - la data di verifica (di solito 14 giorni dopo, 28 per le posizioni su Google).

## Regola del rumore

Su una guida si agisce solo sopra le soglie di `analisi/soglie.json`:
- almeno 100 impressioni in 28 giorni;
- CTR basso sotto il 2%;
- posizione tra 8 e 20;
- ricerche senza guida da almeno 20 impressioni.

«Nessuna modifica questa settimana» è un risultato valido. Quando i dati sono pochi, il resoconto lo dice.

## Piccole correzioni e grandi cambiamenti

- **Piccole correzioni, come PR pronte su `arrivato-app`:**
  - titolo e descrizione di una scheda;
  - domande frequenti che rispondono a ricerche vere;
  - collegamenti tra guide.

  Una PR per azione, che cita l'azione (`2026-S50-1`). Non si unisce mai da sola.
- **Grandi cambiamenti, solo come proposta nella issue:**
  - guide nuove;
  - cambi al piano editoriale;
  - nuovi formati di post.

  Si fanno dopo il sì della owner. Per le guide nuove, i percorsi si verificano come sempre, solo da GTFS e MaTO.

## Uscite

- `resoconti/AAAA-Sxx.md` (struttura qui sotto).
- Le azioni nuove aggiunte in fondo ad `azioni.json`, con `stato: "aperta"`.
- Una issue «Resoconto settimana xx» su `arrivato-dati` con le azioni come lista di controllo e i link alle PR.

### Struttura di `resoconti/AAAA-Sxx.md`

1. **In breve:** tre righe al massimo.
2. **Numeri:** le tabelle essenziali, prese dal file dei numeri, con il commento.
3. **Azioni passate:** esito di ciascuna.
4. **Azioni di questa settimana:** al massimo 5, con prova, effetto atteso e data di verifica.
5. **Proposte grandi:** per la owner.
6. **Post da approvare** nella settimana che inizia.
7. **Limiti:** giorni senza dati, campioni piccoli.
