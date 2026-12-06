# python -m raccolta.richiesta_app_store: crea la richiesta ONGOING dei report App Store (chiave Admin, una volta).
import os
import sys

from . import app_store
from .comune import ErroreFonte


def main(ambiente=os.environ, http=None):
    mancano = [s for s in ("ASC_KEY_ID", "ASC_ISSUER_ID", "ASC_PRIVATE_KEY") if not ambiente.get(s)]
    if mancano:
        print(f"mancano i segreti: {', '.join(mancano)}")
        return 1
    try:
        token = app_store.token(ambiente)
        id_richiesta = app_store.richiedi(app_store.APP, token, **({"http": http} if http else {}))
    except ErroreFonte as e:
        msg = str(e)
        for segreto in (ambiente["ASC_PRIVATE_KEY"], ambiente["ASC_KEY_ID"]):
            msg = msg.replace(segreto, "***")
        print(f"errore: {msg[:400]}")
        return 1
    print(f"richiesta ONGOING attiva: {id_richiesta}. I primi report arrivano in 1-2 giorni.")
    print("Ora revoca la chiave Admin in App Store Connect e cancella ASC_ADMIN_KEY_ID e ASC_ADMIN_PRIVATE_KEY.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
