# arrivato-dati

I numeri veri di [arrivaTO](https://arriva-to.it), un'app gratuita e non ufficiale per i mezzi GTT di Torino, e il modo in cui li usiamo per decidere.

**La pagina con i grafici:** https://flbanca.github.io/arrivato-dati/. Si aggiorna ogni mattina.

## Perché è aperto

È una case history. Mostra come un progetto piccolo misura quello che fa: quante volte Google lo mostra e per quali ricerche, chi arriva sul sito, come vanno i post. Mostra anche come corregge il tiro dai dati invece che a gusto. Dati, codice e resoconti sono tutti qui, compresi gli errori.

Sono tutti numeri aggregati, nessun dato su singole persone. Le ricerche sono quelle che Search Console mostra a chi gestisce il sito: Google ha già tolto quelle fatte da pochissime persone. Le visite al sito vengono da Cloudflare Web Analytics, che non usa cookie. I download e le visite alla scheda dell'App Store vengono dai report di Apple: nei report «Detailed» (quelli con la campagna, cioè la sezione del sito da cui si arriva) Apple aggiunge un piccolo rumore e toglie le righe con meno di 5 persone. Le installazioni, le visite alla scheda e i crash di Google Play vengono dai report che Play Console deposita ogni giorno nel suo archivio (CSV per mese).

## Come funziona

1. **Ogni mattina alle 7** il workflow `Raccolta` scarica Search Console, Cloudflare Web Analytics, Instagram, la Pagina Facebook i report dell'App Store e quelli di Google Play (cartella `raccolta/`, Python con la sola libreria standard). Poi salva i file in `dati/` e rigenera la pagina in `docs/`. Se una fonte non risponde, apre una issue.
2. **Ogni lunedì** un resoconto legge i numeri della settimana, segue `metodo.md` e propone al massimo 5 azioni. Ognuna ha la prova, l'effetto atteso e la data in cui verificarlo. Le azioni vivono in `azioni.json`, e quelle che non hanno funzionato si dicono.
3. **Niente va online da solo:** ogni modifica al sito o ai social è una pull request che la owner approva.

Come si accede alle fonti è descritto in `docs/accessi.md`. Le decisioni di progetto sono nella specifica `docs/superpowers/specs/2026-12-05-pipeline-dati-contenuti-design.md` del repository `flbanca/arrivato`.

## Giorni e storico

- I giorni di Cloudflare e di Meta (Instagram e Facebook) sono giorni di Torino. I giorni di Search Console invece sono quelli dell'ora del Pacifico (California): è una scelta dell'API di Google e non si può cambiare, quindi un giorno di Google è spostato di circa 9 ore rispetto a un giorno di Torino.
- Alla prima raccolta lo storico si scarica da solo: Search Console dal 22 novembre 2026, Cloudflare dal 4 dicembre 2026 (il giorno in cui il conteggio delle visite è stato attivato sul sito), Instagram e Facebook con tutti i post, App Store con tutto quello che Apple ha già preparato. Dalle raccolte successive si aggiornano solo gli ultimi giorni. Per l'App Store vale l'elaborazione di Apple più recente: un giorno rielaborato sostituisce quello di prima, non si somma. Google Play riscrive i file del mese con qualche giorno di ritardo: ogni mattina si rileggono il mese in corso e quello prima.
- I report dell'App Store partono solo dopo una richiesta fatta una volta con una chiave Admin (workflow «Richiesta report App Store», poi la chiave si revoca). La raccolta di ogni mattina usa una chiave con ruolo «Sales and Reports».

## Resoconto settimanale

Ogni mattina, dopo la raccolta, `python -m analisi` scrive i numeri dell'ultima settimana completa (lunedì-domenica, giorni di Torino):

- `resoconti/AAAA-Sxx-numeri.md`: solo numeri, sempre uguali a parità di dati. Google usa la finestra da sabato a venerdì, perché Search Console arriva con 2-3 giorni di ritardo;
- `pubblico/settimane.csv`: una riga per settimana con i totali, comoda per i grafici di lungo periodo;
- `docs/index.html`: la pagina con i grafici, servita da GitHub Pages;
- `docs/copertina.png`: l'immagine che compare quando si condivide il link della pagina (1200 × 630). Il sorgente è `analisi/copertina.html`: per rifarla si apre quel file in Chrome senza interfaccia con la finestra a 1200 × 630 e si salva la schermata.

Come leggerli:

- `n.d.` (nel CSV una cella vuota) vuol dire che in quella finestra non c'è nessun giorno con dati: non è 0. Le colonne `*_giorni` dicono sempre quanti giorni hanno dati;
- una variazione in percentuale compare solo se entrambe le settimane hanno almeno 5 giorni con dati su 7; altrimenti si legge «n.d. (dati per N giorni)».

Il lunedì una sessione di Claude Code legge i numeri, `metodo.md` e `azioni.json`, e scrive `resoconti/AAAA-Sxx.md` con al massimo 5 azioni. Le istruzioni sono in `resoconti/istruzioni.md`. Le soglie sono in `analisi/soglie.json`.

Per rifare i numeri di una settimana: `python -m analisi --settimana 2026-S49`.

## Eventi in città

`docs/eventi.html` è il pannello degli eventi che l'app mostra come consigli (https://flbanca.github.io/arrivato-dati/eventi.html). La pagina è pubblica ma non è collegata dalla pagina dei numeri e chiede ai motori di ricerca di non indicizzarla: dentro non c'è niente di privato, e chi non è la proprietaria non può cambiare niente. Non viene rigenerato: quando si apre legge `https://arriva-to.it/consigli/pannello.json`, l'elenco che il sito scrive a ogni build. Ogni pulsante apre su `flbanca/arrivato-app` una issue già compilata con l'etichetta `pannello`; il workflow del sito la applica solo se l'ha aperta l'account della proprietaria. La logica (link delle issue, gruppo «Finiti», date di Torino) sta in `docs/eventi.js`, con i test in `docs/eventi.test.mjs` (`node --test docs/eventi.test.mjs`) e un elenco di esempio in `tests/pannello-esempio.json`.

Per provare la pagina in locale con un elenco salvato: si serve `docs/` con un server locale, si copia lì il file e si apre `http://localhost:8000/eventi.html?fonte=pannello.json`. Il parametro `fonte` vale solo su `localhost` o `127.0.0.1` e solo per file dello stesso indirizzo: online la pagina legge sempre il sito.
