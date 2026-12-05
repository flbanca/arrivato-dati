# arrivato-dati

Repository privato di arrivaTO per la raccolta dei numeri di sito e social (Search Console, Instagram, Facebook, Cloudflare). Ogni giorno raccoglie dati che restano privati e non vengono mai pubblicati grezzi: solo ciò che sta nella cartella `pubblico/` può essere mostrato, come vetrina. Come si accede alle fonti è descritto in `docs/accessi.md`; le decisioni di progetto sono nella specifica `docs/superpowers/specs/2026-12-05-pipeline-dati-contenuti-design.md` del repository `flbanca/arrivato`.

## Giorni e storico

- I giorni di Cloudflare e di Meta (Instagram e Facebook) sono giorni di Torino. I giorni di Search Console invece sono quelli dell'ora del Pacifico (California): è una scelta dell'API di Google e non si può cambiare, quindi un giorno di Google è spostato di circa 9 ore rispetto a un giorno di Torino.
- Alla prima raccolta lo storico si scarica da solo: Search Console dal 22 novembre 2026, Cloudflare dal 4 dicembre 2026 (il giorno in cui il conteggio delle visite è stato attivato sul sito), Instagram e Facebook con tutti i post. Dalle raccolte successive si aggiornano solo gli ultimi giorni.
