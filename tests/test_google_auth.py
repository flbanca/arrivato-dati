import base64
import json
import os
import subprocess
import tempfile
import unittest
import urllib.parse

from raccolta import google_auth


def b64d(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


class Jwt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        cls.priv = os.path.join(cls.dir.name, "k.pem")
        cls.pub = os.path.join(cls.dir.name, "p.pem")
        subprocess.run(["openssl", "genpkey", "-algorithm", "RSA", "-pkeyopt", "rsa_keygen_bits:2048", "-out", cls.priv], check=True, capture_output=True)
        subprocess.run(["openssl", "pkey", "-in", cls.priv, "-pubout", "-out", cls.pub], check=True, capture_output=True)
        with open(cls.priv) as f:
            cls.pem = f.read()

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def test_firma_verificabile_e_campi(self):
        jwt = google_auth.jwt_firmato(self.pem, "bot@x.iam.gserviceaccount.com", google_auth.SCOPE, 1_700_000_000)
        testa, corpo, firma = jwt.split(".")
        self.assertEqual(json.loads(b64d(testa)), {"alg": "RS256", "typ": "JWT"})
        c = json.loads(b64d(corpo))
        self.assertEqual(c["iss"], "bot@x.iam.gserviceaccount.com")
        self.assertEqual(c["aud"], "https://oauth2.googleapis.com/token")
        self.assertEqual(c["exp"] - c["iat"], 3600)
        sig = os.path.join(self.dir.name, "s.bin")
        with open(sig, "wb") as f:
            f.write(b64d(firma))
        ok = subprocess.run(["openssl", "dgst", "-sha256", "-verify", self.pub, "-signature", sig],
                            input=f"{testa}.{corpo}".encode(), capture_output=True)
        self.assertEqual(ok.returncode, 0, ok.stderr)

    def test_token_accesso(self):
        visto = {}

        def http(url, **k):
            visto.update(url=url, **k)
            return {"access_token": "ya29.x", "expires_in": 3599}

        cred = {"client_email": "bot@x.iam.gserviceaccount.com", "private_key": self.pem}
        self.assertEqual(google_auth.token_accesso(cred, http=http, ora=1_700_000_000), "ya29.x")
        self.assertEqual(visto["url"], "https://oauth2.googleapis.com/token")
        corpo = urllib.parse.parse_qs(visto["dati"])
        self.assertEqual(corpo["grant_type"], ["urn:ietf:params:oauth:grant-type:jwt-bearer"])
        self.assertEqual(visto["intestazioni"]["Content-Type"], "application/x-www-form-urlencoded")
