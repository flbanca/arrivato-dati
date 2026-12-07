// Avvia ogni mattina la raccolta di flbanca/arrivato-dati.
// Le partenze programmate di GitHub arrivano con ore di ritardo o saltano (issue #38):
// questo Worker chiama «workflow_dispatch» a orari fissi. Il workflow salta da solo
// la raccolta se è troppo presto o se quella del giorno è già stata fatta.

const INDIRIZZO =
  "https://api.github.com/repos/flbanca/arrivato-dati/actions/workflows/raccolta.yml/dispatches";

export async function avvia(env, chiama = fetch) {
  if (!env.GITHUB_TOKEN) throw new Error("manca il segreto GITHUB_TOKEN");
  const risposta = await chiama(INDIRIZZO, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${env.GITHUB_TOKEN}`,
      Accept: "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28",
      "User-Agent": "arrivaTO-dati/1.0 (unofficial; +https://arriva-to.it/)",
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ ref: "main" }),
  });
  if (risposta.status !== 204) {
    // Solo il codice: il corpo della risposta non finisce nei log.
    throw new Error(`GitHub ha risposto ${risposta.status}`);
  }
}

export default {
  async scheduled(evento, env, ctx) {
    ctx.waitUntil(avvia(env));
  },
  // Nessuna pagina pubblica: il Worker serve solo a orario.
  async fetch() {
    return new Response("Non trovato", { status: 404 });
  },
};
