# arrivato-dati

Repository privato di arrivaTO per la raccolta dei numeri di sito e social (Search Console, Instagram, Facebook, Cloudflare). Ogni giorno raccoglie dati che restano privati e non vengono mai pubblicati grezzi: solo ciò che sta nella cartella `pubblico/` può essere mostrato, come vetrina. Come si accede alle fonti è descritto in `docs/accessi.md`; le decisioni di progetto sono nella specifica `docs/superpowers/specs/2026-12-05-pipeline-dati-contenuti-design.md` del repository `flbanca/arrivato`.

## Giorni e storico

- I giorni di Cloudflare e di Meta (Instagram e Facebook) sono giorni di Torino. I giorni di Search Console invece sono quelli dell'ora del Pacifico (California): è una scelta dell'API di Google e non si può cambiare, quindi un giorno di Google è spostato di circa 9 ore rispetto a un giorno di Torino.
- Alla prima raccolta lo storico si scarica da solo: Search Console dal 22 novembre 2026, Cloudflare dal 4 dicembre 2026 (il giorno in cui il conteggio delle visite è stato attivato sul sito), Instagram e Facebook con tutti i post. Dalle raccolte successive si aggiornano solo gli ultimi giorni.

## Resoconto settimanale

Ogni mattina, dopo la raccolta, `python -m analisi` scrive i numeri dell'ultima settimana completa (lunedì-domenica, giorni di Torino):

- `resoconti/AAAA-Sxx-numeri.md`: solo numeri, sempre uguali a parità di dati. Google usa la finestra da sabato a venerdì, perché Search Console arriva con 2-3 giorni di ritardo;
- `pubblico/settimane.csv`: una riga per settimana con i totali, senza il testo delle ricerche. È la base per una vetrina pubblica.

Come leggerli:

- `n.d.` (nel CSV una cella vuota) vuol dire che in quella finestra non c'è nessun giorno con dati: non è 0. Le colonne `*_giorni` dicono sempre quanti giorni hanno dati;
- una variazione in percentuale compare solo se entrambe le settimane hanno almeno 5 giorni con dati su 7; altrimenti si legge «n.d. (dati per N giorni)».

Il lunedì una sessione di Claude Code legge i numeri, `metodo.md` e `azioni.json`, e scrive `resoconti/AAAA-Sxx.md` con al massimo 5 azioni. Le istruzioni sono in `resoconti/istruzioni.md`. Le soglie sono in `analisi/soglie.json`.

Per rifare i numeri di una settimana: `python -m analisi --settimana 2026-S49`.
