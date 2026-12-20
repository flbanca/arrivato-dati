# Accessi da configurare

La raccolta giornaliera ha bisogno di quattro segreti, da inserire una volta sola su GitHub. Questa guida dice dove cliccare. Qui non ci sono valori veri: non incollarli mai in un file del repo.

## 1. Google (Search Console)

Serve il segreto `GSC_SERVICE_ACCOUNT`.

1. Vai su console.cloud.google.com e crea un progetto (per esempio «arrivato-dati»).
2. Menu → API e servizi → Libreria → cerca «Google Search Console API» → Abilita.
3. Menu → IAM e amministrazione → Account di servizio → Crea account di servizio. Dagli un nome (per esempio «raccolta»); i ruoli si possono saltare.
4. Apri l'account di servizio creato → scheda Chiavi → Aggiungi chiave → Crea nuova chiave → JSON. Il file si scarica sul Mac.
5. Apri il file JSON, copia tutto il contenuto e incollalo nel segreto `GSC_SERVICE_ACCOUNT` (vedi sezione 4).
6. Copia l'email dell'account di servizio (finisce con `iam.gserviceaccount.com`).
7. Vai su search.google.com/search-console → Impostazioni → Utenti e autorizzazioni → Aggiungi utente: incolla l'email, permesso «Limitato». Ripeti per tutte e due le proprietà del sito.
8. Cancella il file JSON dal Mac (anche dal Cestino).

### Google Play

Non serve un segreto nuovo: la raccolta usa lo stesso account di servizio di `GSC_SERVICE_ACCOUNT`.

1. Vai su play.google.com/console → Utenti e autorizzazioni → Invita nuovi utenti.
2. Incolla l'email dell'account di servizio. Nella scheda Autorizzazioni account spunta «Visualizza informazioni sull'app e scarica report collettivi» e nient'altro.
3. L'accesso all'archivio dei report può arrivare fino a 24 ore dopo l'invito.

## 2. Meta (Instagram e Facebook)

Serve il segreto `META_INSIGHTS_TOKEN`.

1. Vai su business.facebook.com → Impostazioni business → Utenti → Utenti di sistema → «arrivato-bot».
2. Clicca Genera token e scegli l'app «arrivaTO Publisher».
3. Spunta i permessi `instagram_basic`, `instagram_manage_insights`, `pages_read_engagement`, `read_insights`.
4. Copia il token e incollalo nel segreto `META_INSIGHTS_TOKEN` (vedi sezione 4).
5. Il segreto `META_SYSTEM_TOKEN` resta com'è: non toccarlo.

## 3. Cloudflare (visite al sito)

Servono i segreti `CF_API_TOKEN` e `CF_ACCOUNT_ID`.

1. Vai su dash.cloudflare.com → My Profile → API Tokens → Create Token → Custom token.
2. Permessi, tutti e due in sola lettura: «Account · Account Analytics · Read» (i numeri delle visite) e «Account · Account Settings · Read» (serve per trovare il sito di Web Analytics). Risorse: solo il tuo account.
3. Crea il token, copialo e incollalo nel segreto `CF_API_TOKEN` (vedi sezione 4).
4. Ora serve l'Account ID, per il segreto `CF_ACCOUNT_ID`:
   1. Apri dash.cloudflare.com e scegli il tuo account.
   2. L'Account ID è la stringa di 32 caratteri (lettere e numeri) nell'indirizzo della pagina, subito dopo `dash.cloudflare.com/`. In alternativa: nella Home, apri il menu con i tre puntini accanto al nome dell'account e scegli «Copia ID account».
   3. Attenzione a non usare lo «Zone ID»: è un'altra cosa.
   4. Su GitHub: repo arrivato-dati → Settings → Secrets and variables → Actions → New repository secret. Nome `CF_ACCOUNT_ID`, valore la stringa copiata.

## 4. Dove mettere i segreti

1. Vai su github.com/flbanca/arrivato-dati → Settings → Secrets and variables → Actions.
2. Clicca New repository secret.
3. Scrivi il nome esatto (per esempio `CF_API_TOKEN`), incolla il valore, clicca Add secret.
4. Ripeti per ogni segreto: `GSC_SERVICE_ACCOUNT`, `META_INSIGHTS_TOKEN`, `CF_API_TOKEN`, `CF_ACCOUNT_ID`.

Finché un segreto manca, quella fonte viene saltata e le altre continuano. Se una fonte smette di rispondere, la raccolta apre da sola una issue «raccolta: <fonte> non risponde» e la chiude quando torna a posto.

## 5. Dopo aver inserito i segreti

Non serve fare altro. La prima raccolta si accorge che mancano i dati e scarica da sola lo storico (Search Console dal 22 novembre, Cloudflare dal 4 dicembre, tutti i post di Instagram e Facebook); da lì in poi ogni mattina aggiunge solo i giorni nuovi.

Se non vuoi aspettare la mattina dopo, puoi avviarla subito: su github.com/flbanca/arrivato-dati apri Actions → Raccolta → Run workflow, lascia vuoto il campo della data e clicca il pulsante verde Run workflow.
