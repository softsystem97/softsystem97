"""Read fresh MeshCtrl listdevices --json from stdin. Never upload inventory."""
import json
import os
import sys
import time
from urllib.parse import urlsplit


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
    status = agent_status(json.load(sys.stdin), env["SS97_NODE"])
    if sys.argv[1:] == ["--check"]:
        print("Agent MeshCentral", status)
        return
    if sys.argv[1:] != ["--publish"]:
        raise ValueError("Indiquer --check ou --publish")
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
