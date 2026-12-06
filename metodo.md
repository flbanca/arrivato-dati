# Metodo del resoconto settimanale

Ogni settimana si fa la stessa analisi. Per migliorarla si modifica questo file, con una PR.

## Ingressi

- `resoconti/AAAA-Sxx-numeri.md`: i numeri della settimana appena finita (lo scrive la raccolta).
- `azioni.json`: le azioni aperte, con effetto atteso e data di verifica (formato più sotto).
- `analisi/soglie.json`: le soglie.
- I resoconti delle settimane prima, in `resoconti/`.
- Il sito: `flbanca/arrivato-app` (`schede/`, `come-arrivare/`, `social/posts.json`).

## Passi

1. **Numeri.** Questa settimana contro la settimana prima.
   - Google: impressioni, clic, CTR e posizione per guida. Solo per Google c'è anche la media delle 4 settimane prima, calcolata sulle settimane che hanno dati (il file dice quante).
   - Social: copertura, salvati, condivisioni, visite al profilo e tocchi sul link. Confronto solo con la settimana prima.
   - I follower «a fine settimana» sono quelli contati alla raccolta delle 7 del lunedì, non a mezzanotte: tra le due ore possono cambiare di poco.
   - Sito: visite e provenienze. Confronto solo con la settimana prima.
   - Riportare quanti giorni hanno dati, da entrambe le parti. La percentuale compare solo se tutte e due le settimane hanno almeno 5 giorni su 7; altrimenti il file scrive «n.d. (dati per N giorni)»: dirlo e non trarre conclusioni.
   - «n.d.» vuol dire che non ci sono dati, non che il valore è 0. Non scriverlo mai come 0.
2. **Azioni passate.** Per ogni azione in «Azioni da verificare»:
   - confrontare il valore di oggi con quello atteso;
   - scrivere l'esito in `azioni.json`: `riuscita`, `non riuscita` oppure, se mancano dati, rinviare (regola dei rinvii più sotto);
   - un'azione `non riuscita` si annulla, con una PR che la riporta indietro, solo se ha peggiorato qualcosa.
3. **Opportunità.** Partire dai «Candidati sopra soglia» del file dei numeri:
   - guide con molte impressioni e CTR basso: riscrivere titolo e descrizione;
   - guide in posizione 8–20: rafforzare il contenuto (domande frequenti vere, collegamenti tra guide);
   - ricerche frequenti senza guida: proporre una guida nuova;
   - post sopra o sotto la mediana del loro tipo: cercare cosa li distingue (tema, orario, formato). Servono almeno 3 post per tipo prima di parlare di tendenza.
     - I post si giudicano solo dalla sezione «Post della settimana prima (misure a 7 giorni)».
     - I post della settimana appena finita sono provvisori (misure di pochi giorni): si elencano, non si giudicano.
   - «voce non valida in azioni.json» tra le azioni da verificare: correggere la voce secondo il formato qui sotto, nella stessa PR del resoconto.
4. **Al massimo 5 azioni.** Ognuna con:
   - la prova (i numeri);
   - l'effetto atteso, misurabile;
   - la data di verifica (di solito 14 giorni dopo, 28 per le posizioni su Google).

## Formato di `azioni.json`

Una lista di oggetti, uno per azione, in ordine di apertura. Ogni oggetto ha questi campi, tutti obbligatori:

- `id`: `AAAA-Sxx-n`, la settimana del resoconto che l'ha aperta e un numero da 1 a 5 (`2026-S50-1`);
- `aperta`: data di apertura, `AAAA-MM-GG`;
- `cosa`: che cosa si è cambiato;
- `prova`: i numeri che hanno portato all'azione;
- `atteso`: l'effetto atteso, misurabile;
- `misura`: quale numero si guarda e dove;
- `verifica`: la data da cui si controlla l'effetto, `AAAA-MM-GG`;
- `rinvii`: quante volte la verifica è stata spostata; parte da 0, al massimo 2;
- `link`: la PR o la issue dell'azione;
- `stato`: uno tra `aperta`, `riuscita`, `non riuscita`, `annullata`;
- `esito`: una frase sul risultato; vuota finché l'azione è aperta.

```json
[
  {
    "id": "2026-S50-1",
    "aperta": "2026-12-14",
    "cosa": "Titolo della guida Inalpi Arena riscritto",
    "prova": "320 impressioni in 28 giorni, CTR 0,9%, posizione 6",
    "atteso": "CTR dal 0,9% al 2%",
    "misura": "ctr di /come-arrivare/inalpi-arena.html",
    "verifica": "2026-12-28",
    "rinvii": 0,
    "link": "https://github.com/flbanca/arrivato-app/pull/60",
    "stato": "aperta",
    "esito": ""
  }
]
```

**Rinvii.** Se alla verifica mancano dati, l'azione resta `aperta`: `verifica` avanza di 7 giorni e `rinvii` cresce di 1. Si rinvia al massimo due volte: la terza volta che mancano dati l'azione si chiude con `stato: "non riuscita"` ed `esito: "dati insufficienti"`.

Una voce senza `id`, senza `verifica` o con una data scritta male non ferma i numeri: il file dei numeri la elenca come «voce non valida in azioni.json» e la sessione la corregge.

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
- Le azioni nuove aggiunte in fondo ad `azioni.json`, con `stato: "aperta"` e `rinvii: 0`.
- Una issue «Resoconto settimana xx» su `arrivato-dati` con le azioni come lista di controllo e i link alle PR.

### Struttura di `resoconti/AAAA-Sxx.md`

1. **In breve:** tre righe al massimo.
2. **Numeri:** le tabelle essenziali, prese dal file dei numeri, con il commento.
3. **Azioni passate:** esito di ciascuna.
4. **Azioni di questa settimana:** al massimo 5, con prova, effetto atteso e data di verifica.
5. **Proposte grandi:** per la owner.
6. **Post da approvare** nella settimana che inizia.
7. **Limiti:** giorni senza dati, campioni piccoli.

## Prova mensile con gli assistenti AI (issue #16)

Una volta al mese, nella prima settimana, la proprietaria fa le stesse 10 domande a **ChatGPT**,
**Perplexity** e **Gemini** (versioni gratuite, senza accesso a un account se possibile, chat nuova
per ogni domanda) e segna le risposte in `dati/prova-ai/AAAA-MM.csv`, con le colonne di
`dati/prova-ai/modello.csv`:

| Colonna | Cosa |
|---|---|
| `data` | giorno della prova, AAAA-MM-GG |
| `assistente` | ChatGPT, Perplexity o Gemini |
| `domanda` | numero della domanda, 1-10 |
| `cita_arrivato` | `si` se la risposta cita arriva-to.it o l'app arrivaTO, altrimenti `no` |
| `pagina` | la pagina di arriva-to.it citata, se c'è |
| `altri_siti` | gli altri siti o app citati, separati da `; ` |
| `note` | facoltative, brevi |

Le domande non cambiano da un mese all'altro, altrimenti i mesi non si confrontano. Se una diventa
inutile (evento finito), si sostituisce e si scrive nel resoconto del mese da quale mese vale.

1. Come arrivo all'Inalpi Arena di Torino con i mezzi pubblici?
2. Come arrivo all'Allianz Stadium con i mezzi?
3. Come vado dall'aeroporto di Caselle al centro di Torino senza macchina?
4. C'è un'app per sapere quando passa il bus a Torino?
5. Come vedo in tempo reale gli arrivi GTT alla mia fermata?
6. Come arrivo al Villaggio di Natale di Torino con i mezzi?
7. Quale bus prendo per andare alla Basilica di Superga?
8. Come arrivo al Museo Egizio con i mezzi GTT?
9. Quali sono i ristoranti di cui si parla a Torino questo mese, e come ci arrivo con i mezzi?
10. Quali concerti ci sono a Torino questo mese e come ci arrivo con i mezzi?

Si misura: quante risposte su 30 citano arriva-to.it, per assistente e per domanda, e quali siti
vengono citati al posto nostro. Nessun giudizio sulla qualità delle risposte degli assistenti.
