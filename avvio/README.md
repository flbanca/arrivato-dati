# Avvio della raccolta da Cloudflare

Le partenze programmate di GitHub arrivano con ore di ritardo o non arrivano (issue #38). Questo Worker di Cloudflare, nel piano gratuito, avvia la raccolta ogni mattina chiamando `workflow_dispatch`.

Parte tre volte al giorno, alle 05:05, 06:05 e 08:05 UTC. Il workflow salta da solo la raccolta se è prima delle 7 di Torino o se quella del giorno è già stata fatta, quindi ne passa una sola. Le righe `schedule` di `raccolta.yml` restano come riserva.

## Prima installazione

Si fa una volta sola, dal Mac della owner. Il token non si scrive in nessun file e in nessuna chat.

1. **Il token di GitHub.** Su GitHub: *Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token*.
   - Nome: `arrivato-dati-avvio`.
   - Scadenza: un anno.
   - *Repository access*: *Only select repositories* → `flbanca/arrivato-dati`.
   - *Permissions → Repository → Actions*: *Read and write*. Nient'altro.
2. **L'accesso a Cloudflare.** Nella cartella `avvio/`:
   ```sh
   npx wrangler login
   ```
   Si apre il browser: si conferma con l'account di Cloudflare.
3. **La pubblicazione.**
   ```sh
   npx wrangler deploy
   ```
4. **Il segreto.**
   ```sh
   npx wrangler secret put GITHUB_TOKEN
   ```
   Il terminale chiede il valore: si incolla il token e si preme Invio.

## Controllare che funzioni

- Nel pannello di Cloudflare: *Workers & Pages → arrivato-dati-avvio → Settings → Trigger Events* mostra i tre orari, e *Logs* mostra le partenze.
- Su GitHub: *Actions → Raccolta* mostra una partenza `workflow_dispatch` poco dopo le 7 di Torino.
- Se il token scade o viene revocato, il Worker registra l'errore «GitHub ha risposto 401»: si crea un token nuovo e si ripete il passo 4.

## Prove

```sh
node --test avvio/worker.test.mjs
```
