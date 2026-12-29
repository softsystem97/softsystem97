"""Read fresh MeshCtrl listdevices --json from stdin. Never upload inventory."""
import json
import os
import re
import sys
import time
from urllib.parse import parse_qs, urlsplit


def pilot_node(env):
    """Parse only the SS97 local pilot's root-domain device page, without fetching it."""
    page = env.get("SS97_DEVICE_URL")
    if not page:
        return env["SS97_NODE"]
    url = urlsplit(page)
    if (url.scheme != "https" or url.netloc != "ss97.test:8443"
            or url.path != "/" or url.fragment):
        raise ValueError("Adresse du pilote incorrecte")
    fields = parse_qs(url.query, keep_blank_values=True, strict_parsing=True, max_num_fields=2)
    ids = fields.get("gotonode", [])
    if (set(fields) - {"viewmode", "gotonode"} or len(ids) != 1
            or not re.fullmatch(r"[a-zA-Z0-9@$]{64}", ids[0])):
        raise ValueError("Identifiant de poste invalide")
    node = "node//" + ids[0]
    if env.get("SS97_NODE", node) != node:
        raise ValueError("Poste différent de la configuration")
    return node


def agent_status(data, node):
    if not node.startswith("node/") or len(node.split("/")) != 3 or not node.split("/")[-1]:
        raise ValueError("Identifiant MeshCentral complet requis")
    if isinstance(data, dict):
        data = data.get("nodes", data)
    if isinstance(data, dict) and all(isinstance(v, list) for v in data.values()):
        data = [item for group in data.values() for item in group]
    if not isinstance(data, list) or not all(isinstance(d, dict) for d in data):
        raise ValueError("Format MeshCtrl inconnu")
    found = [d for d in data if d.get("_id") == node]
    if len(found) != 1:
        return "unknown"
    conn = found[0].get("conn")
    if type(conn) is not int or conn < 0:
        return "unknown"
    return "online" if conn & 1 else "offline"


def main():
    env = os.environ
    stamp = int(time.time())
    node = pilot_node(env)
    status = agent_status(json.load(sys.stdin), node)
    if env.get("SS97_DEVICE_URL") and status == "unknown":
        raise ValueError("Poste non confirmé dans MeshCtrl")
    if sys.argv[1:] == ["--check"]:
        print("Agent MeshCentral", status)
        return
    if sys.argv[1:] != ["--publish"]:
        raise ValueError("Indiquer --check ou --publish")
    if env.get("SS97_DEVICE_URL") and env.get("SS97_NODE") != node:
        raise ValueError("Liaison fixe requise avant publication")
    import requests
    origin = urlsplit(env["SS97_ORIGIN"])
    if (origin.scheme != "https" or not origin.hostname or origin.username is not None
            or origin.path not in ("", "/") or origin.query or origin.fragment):
        raise ValueError("Origine HTTPS requise")
    payload = dict(session_id=env["SS97_SESSION"], binding=env["SS97_BINDING"],
                   status=status, observed_at=stamp)
    with requests.Session() as client:
        client.trust_env = False
        response = client.post("https://" + origin.netloc +
            "/api/method/softsystem97.remote.mesh_presence.report",
            headers={"Authorization": "token " + env["SS97_TOKEN"]},
            json=payload, timeout=10, allow_redirects=False)
        if response.status_code != 200 or response.json().get("message") != {"received": True}:
            raise RuntimeError("Rapport refusé")
    print("Présence transmise", status)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        sys.exit("Mesure impossible (" + type(error).__name__ + ")")
