"""Afficheur MQTT : s'abonne aux mesures climatiques du binôme et les affiche.

Conventions (cf. docs/decisions.md) :
  - un topic par mesure : <prefixe>/temperature, <prefixe>/humidite, <prefixe>/pression
  - payload JSON : {"capteur", "valeur", "unite", "horodatage"}
  - messages publiés en retain : au démarrage on reçoit la dernière valeur connue

Configuration, par ordre de priorité :
  1. arguments de la ligne de commande (--host, --port, --prefix, --client-id)
  2. variables d'environnement MQTT_*
  3. fichier config/app.env (s'il existe)
  4. valeurs par défaut
"""

from __future__ import annotations

import argparse
import json
import os
import socket
import sys
from datetime import datetime
from pathlib import Path

try:
    import paho.mqtt.client as mqtt
except ImportError:
    sys.exit(
        "Erreur : la bibliothèque paho-mqtt n'est pas installée.\n"
        "        pip install -r afficheur/requirements.txt"
    )

DEFAULT_ENV_FILE = Path(__file__).resolve().parent.parent / "config" / "app.env"

LIBELLES = {
    "temperature": "Température",
    "humidite": "Humidité",
    "pression": "Pression",
}


# --------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------

def charger_fichier_env(chemin: Path) -> None:
    """Charge un fichier KEY=VALUE dans os.environ sans écraser l'existant."""
    if not chemin.is_file():
        return
    for ligne in chemin.read_text(encoding="utf-8").splitlines():
        ligne = ligne.strip()
        if not ligne or ligne.startswith("#") or "=" not in ligne:
            continue
        cle, valeur = ligne.split("=", 1)
        valeur = valeur.strip().strip('"').strip("'")
        os.environ.setdefault(cle.strip(), valeur)


def lire_config(argv: list[str] | None = None) -> argparse.Namespace:
    # Premier passage : seulement --env-file, pour charger le fichier
    # avant de calculer les valeurs par défaut des autres options.
    pre = argparse.ArgumentParser(add_help=False)
    pre.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    pre_args, _ = pre.parse_known_args(argv)
    charger_fichier_env(pre_args.env_file)

    env = os.environ.get
    prefixe_defaut = env("MQTT_TOPIC_PREFIX", "salle/binome/climat")

    parser = argparse.ArgumentParser(
        description="Affiche les mesures climatiques reçues via MQTT.",
        parents=[pre],
    )
    parser.add_argument("--host", default=env("MQTT_BROKER_HOST", "localhost"),
                        help="adresse du broker (env MQTT_BROKER_HOST)")
    parser.add_argument("--port", type=int, default=int(env("MQTT_BROKER_PORT", "1883")),
                        help="port du broker (env MQTT_BROKER_PORT)")
    parser.add_argument("--prefix", default=prefixe_defaut,
                        help="préfixe des topics (env MQTT_TOPIC_PREFIX)")
    parser.add_argument("--client-id", default=env("MQTT_CLIENT_ID_AFFICHEUR"),
                        help="identifiant client MQTT (env MQTT_CLIENT_ID_AFFICHEUR)")
    args = parser.parse_args(argv)

    args.prefix = args.prefix.strip().rstrip("/")
    if not args.client_id:
        # salle/<binome>/climat -> afficheur-<binome>
        morceaux = args.prefix.split("/")
        binome = morceaux[1] if len(morceaux) > 1 else "binome"
        args.client_id = f"afficheur-{binome}"
    return args


# --------------------------------------------------------------------------
# Affichage
# --------------------------------------------------------------------------

def formater_heure(iso: str) -> str:
    try:
        return datetime.fromisoformat(iso).strftime("%H:%M:%S")
    except (TypeError, ValueError):
        return str(iso)


def formater_message(prefixe: str, topic: str, payload: bytes, retenu: bool) -> str:
    reception = datetime.now().strftime("%H:%M:%S")
    mesure = topic[len(prefixe) + 1:] if topic.startswith(prefixe + "/") else topic
    libelle = LIBELLES.get(mesure, mesure)
    marque = "  [dernière valeur connue]" if retenu else ""

    try:
        donnees = json.loads(payload.decode("utf-8"))
        valeur = donnees["valeur"]
        unite = donnees.get("unite", "")
    except (UnicodeDecodeError, json.JSONDecodeError, KeyError, TypeError):
        brut = payload.decode("utf-8", errors="replace")
        return f"[{reception}] {libelle:<12} : format inattendu -> {brut!r}"

    ligne = f"[{reception}] {libelle:<12} : {valeur} {unite}".rstrip()
    if "horodatage" in donnees:
        ligne += f"  (mesurée à {formater_heure(donnees['horodatage'])})"
    capteur = donnees.get("capteur")
    if capteur and capteur != mesure:
        ligne += f"  /!\\ capteur '{capteur}' reçu sur le topic '{mesure}'"
    return ligne + marque


# --------------------------------------------------------------------------
# Callbacks MQTT
# --------------------------------------------------------------------------

def on_connect(client, cfg, flags, reason_code, properties):
    if reason_code.is_failure:
        print(f"Connexion refusée par le broker : {reason_code}", file=sys.stderr)
        if reason_code in ("Not authorized", "Bad user name or password"):
            print("  -> le broker exige une authentification "
                  "(vérifier allow_anonymous dans sa configuration).", file=sys.stderr)
        cfg.code_sortie = 1
        cfg.arret_demande = True
        client.disconnect()
        return
    filtre = f"{cfg.prefix}/#"
    client.subscribe(filtre, qos=1)
    print(f"Connecté à {cfg.host}:{cfg.port} (client '{cfg.client_id}'), "
          f"abonné à '{filtre}'. Ctrl+C pour quitter.")


def on_disconnect(client, cfg, flags, reason_code, properties):
    if reason_code != 0 and not cfg.arret_demande:
        print(f"Connexion perdue ({reason_code}), tentative de reconnexion...",
              file=sys.stderr)


def on_connect_fail(client, cfg):
    print(f"Broker {cfg.host}:{cfg.port} toujours injoignable, nouvel essai...",
          file=sys.stderr)


def on_message(client, cfg, msg):
    print(formater_message(cfg.prefix, msg.topic, msg.payload, msg.retain), flush=True)


# --------------------------------------------------------------------------
# Programme principal
# --------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")

    cfg = lire_config(argv)
    cfg.code_sortie = 0
    cfg.arret_demande = False

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                         client_id=cfg.client_id, userdata=cfg)
    client.on_connect = on_connect
    client.on_disconnect = on_disconnect
    client.on_connect_fail = on_connect_fail
    client.on_message = on_message
    client.connect_timeout = 5
    client.reconnect_delay_set(min_delay=1, max_delay=30)

    print(f"Connexion au broker {cfg.host}:{cfg.port}...", flush=True)
    try:
        client.connect(cfg.host, cfg.port, keepalive=30)
        client.loop_forever()
    except KeyboardInterrupt:
        cfg.arret_demande = True
        client.disconnect()
        print("\nAfficheur arrêté.")
    except socket.gaierror:
        print(f"Erreur : adresse du broker inconnue '{cfg.host}'.", file=sys.stderr)
        return 1
    except ConnectionRefusedError:
        print(f"Erreur : connexion refusée par {cfg.host}:{cfg.port}.\n"
              "  -> Mosquitto est-il démarré ? Écoute-t-il sur le réseau "
              "(listener 1883 0.0.0.0) ? Le pare-feu laisse-t-il passer le port ?",
              file=sys.stderr)
        return 1
    except (TimeoutError, socket.timeout):
        print(f"Erreur : pas de réponse de {cfg.host}:{cfg.port} (délai dépassé).\n"
              "  -> Vérifier l'adresse IP et le pare-feu du poste qui héberge le broker.",
              file=sys.stderr)
        return 1
    except OSError as e:
        print(f"Erreur : broker {cfg.host}:{cfg.port} injoignable ({e}).", file=sys.stderr)
        return 1
    return cfg.code_sortie


if __name__ == "__main__":
    sys.exit(main())
