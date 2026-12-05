# Token di un account di servizio Google senza librerie: JWT RS256 firmato con openssl.
import base64
import json
import os
import subprocess
import tempfile
import time
import urllib.parse

from .comune import ErroreFonte, http_json

TOKEN_URL = "https://oauth2.googleapis.com/token"
SCOPE = "https://www.googleapis.com/auth/webmasters.readonly"


def _b64(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def jwt_firmato(chiave_pem, email, scope, ora):
    testa = _b64(json.dumps({"alg": "RS256", "typ": "JWT"}).encode())
    corpo = _b64(json.dumps({"iss": email, "scope": scope, "aud": TOKEN_URL, "iat": ora, "exp": ora + 3600}).encode())
    fd, nome = tempfile.mkstemp(suffix=".pem")  # 0600: solo questo processo
    try:
        with os.fdopen(fd, "w") as f:
            f.write(chiave_pem)
        firma = subprocess.run(["openssl", "dgst", "-sha256", "-sign", nome],
                               input=f"{testa}.{corpo}".encode(), capture_output=True, check=True).stdout
    except subprocess.CalledProcessError as e:
        raise ErroreFonte(f"firma del token Google non riuscita: {e.stderr.decode(errors='replace')[:200]}") from None
    finally:
        os.unlink(nome)
    return f"{testa}.{corpo}.{_b64(firma)}"


def token_accesso(credenziali, scope=SCOPE, http=http_json, ora=None):
    jwt = jwt_firmato(credenziali["private_key"], credenziali["client_email"], scope, int(ora or time.time()))
    dati = urllib.parse.urlencode({"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": jwt})
    r = http(TOKEN_URL, metodo="POST", dati=dati, intestazioni={"Content-Type": "application/x-www-form-urlencoded"})
    if "access_token" not in r:
        raise ErroreFonte("token Google: risposta senza access_token")
    return r["access_token"]
