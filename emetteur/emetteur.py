#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Émetteur de mesures climatiques — Projet MQTT (binôme)

Publie régulièrement trois mesures simulées (température, humidité,
pression) sous le préfixe de topics du binôme, au format JSON, avec
le drapeau retain (décision 3).

Configuration (sans toucher au code) — ordre de priorité :
    1. arguments de la ligne de commande  (--host, --port, ...)
    2. variables d'environnement           (MQTT_BROKER_HOST, ...)
    3. valeurs par défaut intégrées

Usage :
    python emetteur.py
    python emetteur.py --host 10.10.221.46 --port 1883
    python emetteur.py --prefix salle/monbinome/climat --interval 5
"""

import argparse
import json
import os
import random
import sys
import time
from datetime import datetime

import paho.mqtt.client as mqtt

# Windows (encodage cp1252) : on force UTF-8 sur la sortie standard pour
# éviter un crash UnicodeEncodeError avec les caractères spéciaux (→, °, é).
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    except Exception:
        pass

# =========================================================================
# Configuration par défaut (surchargeable par env puis par CLI)
# =========================================================================
BINOME = "soufiane"  # nom du binôme -> dans le préfixe des topics

DEFAULTS = {
    "host": "127.0.0.1",
    "port": 1883,
    "prefix": f"salle/{BINOME}/climat",
    "client_id": f"emetteur-{BINOME}",
    "interval": 5.0,
}

# Les trois mesures : unité + bornes plausibles pour la simulation
CAPTEURS = {
    "temperature": {"unite": "°C",    "min": 15.0, "max": 30.0, "pas": 0.8},
    "humidite":    {"unite": "%",     "min": 35.0, "max": 75.0, "pas": 3.0},
    "pression":    {"unite": "hPa",   "min": 995.0, "max": 1030.0, "pas": 1.5},
}


# =========================================================================
# Simulation : marche aléatoire plausible, bornée
# =========================================================================
class SimulateurClimat:
    """Génère des valeurs qui varient d'un envoi à l'autre mais restent plausibles."""

    def __init__(self):
        self.valeurs = {
            "temperature": random.uniform(19.0, 24.0),
            "humidite": random.uniform(45.0, 65.0),
            "pression": random.uniform(1008.0, 1018.0),
        }

    def mesurer(self, capteur: str) -> float:
        conf = CAPTEURS[capteur]
        # marche aléatoire : valeur précédente + un petit pas dans un sens
        nouvelle = self.valeurs[capteur] + random.uniform(-conf["pas"], conf["pas"])
        # on reste dans les bornes plausibles
        nouvelle = max(conf["min"], min(conf["max"], nouvelle))
        self.valeurs[capteur] = nouvelle
        return round(nouvelle, 1)


# =========================================================================
# Configuration : CLI > environnement > défaut
# =========================================================================
def parse_config() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Émetteur de mesures climatiques MQTT (projet binôme)",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--host", default=None,
                        help=f"adresse du broker (env MQTT_BROKER_HOST, défaut {DEFAULTS['host']})")
    parser.add_argument("--port", type=int, default=None,
                        help=f"port du broker (env MQTT_BROKER_PORT, défaut {DEFAULTS['port']})")
    parser.add_argument("--prefix", default=None,
                        help=f"préfixe des topics (env MQTT_TOPIC_PREFIX, défaut {DEFAULTS['prefix']})")
    parser.add_argument("--client-id", default=None,
                        help=f"identifiant MQTT unique (env MQTT_CLIENT_ID_EMETTEUR, défaut {DEFAULTS['client_id']})")
    parser.add_argument("--interval", type=float, default=None,
                        help=f"intervalle d'envoi en secondes (env MQTT_PUBLISH_INTERVAL, défaut {DEFAULTS['interval']})")
    args = parser.parse_args()

    # priorité : argument CLI, puis variable d'environnement, puis défaut
    def resolver(arg_value, env_name, default):
        if arg_value is not None:
            return arg_value
        env_value = os.environ.get(env_name)
        if env_value is not None and env_value != "":
            return env_value
        return default

    args.host = resolver(args.host, "MQTT_BROKER_HOST", DEFAULTS["host"])
    args.port = int(resolver(args.port, "MQTT_BROKER_PORT", DEFAULTS["port"]))
    args.prefix = str(resolver(args.prefix, "MQTT_TOPIC_PREFIX", DEFAULTS["prefix"])).rstrip("/")
    args.client_id = resolver(args.client_id, "MQTT_CLIENT_ID_EMETTEUR", DEFAULTS["client_id"])
    args.interval = float(resolver(args.interval, "MQTT_PUBLISH_INTERVAL", DEFAULTS["interval"]))
    return args


# =========================================================================
# Callbacks MQTT
# =========================================================================
def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code.is_failure:
        print(f"[ERREUR] Connexion refusée par le broker : {reason_code}", file=sys.stderr)
        userdata["connecte"] = False
    else:
        userdata["connecte"] = True
        print(f"[OK] Connecté au broker {userdata['host']}:{userdata['port']} "
              f"en tant que '{userdata['client_id']}' (MQTT v{reason_code})")


def on_disconnect(client, userdata, flags, reason_code, properties):
    userdata["connecte"] = False
    if reason_code.is_failure:
        print(f"[ALERTE] Déconnexion inattendue du broker ({reason_code}). "
              f"Tentative de reconnexion automatique...", file=sys.stderr)
    else:
        print("[OK] Déconnecté proprement du broker")


# =========================================================================
# Programme principal
# =========================================================================
def main() -> int:
    cfg = parse_config()

    print("=" * 62)
    print("  ÉMETTEUR de mesures climatiques — projet MQTT")
    print("=" * 62)
    print(f"  Broker      : {cfg.host}:{cfg.port}")
    print(f"  Client ID   : {cfg.client_id}")
    print(f"  Préfixe     : {cfg.prefix}/{{temperature,humidite,pression}}")
    print(f"  Intervalle  : {cfg.interval} s")
    print("  Format      : JSON (capteur, valeur, unite, horodatage), retain=true")
    print("=" * 62)

    # --- Client MQTT ---------------------------------------------------
    # callback_api_version VERSION2 : API de paho-mqtt 2.x
    client = mqtt.Client(
        callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
        client_id=cfg.client_id,
        protocol=mqtt.MQTTv311,
    )
    userdata = {
        "host": cfg.host,
        "port": cfg.port,
        "client_id": cfg.client_id,
        "connecte": False,
    }
    client.user_data_set(userdata)
    client.on_connect = on_connect
    client.on_disconnect = on_disconnect

    # --- Connexion avec message d'erreur clair (pas de traceback) -------
    try:
        client.connect(cfg.host, cfg.port, keepalive=60)
    except (ConnectionRefusedError, OSError) as exc:
        print()
        print("[ERREUR] Impossible de joindre le broker MQTT.", file=sys.stderr)
        print(f"         Adresse testée : {cfg.host}:{cfg.port}", file=sys.stderr)
        print(f"         Détail        : {exc}", file=sys.stderr)
        print("         Vérifiez que :", file=sys.stderr)
        print("           1. le broker tourne (mosquitto -c broker.conf)", file=sys.stderr)
        print("           2. l'adresse et le port sont corrects", file=sys.stderr)
        print("           3. le pare-feu autorise le port 1883/tcp", file=sys.stderr)
        return 1
    except ValueError as exc:  # host ou port invalide
        print(f"[ERREUR] Configuration invalide : {exc}", file=sys.stderr)
        return 1

    client.loop_start()

    # --- Boucle de publication ----------------------------------------
    simulateur = SimulateurClimat()
    compteur = 0

    try:
        # petite attente pour laisser la connexion s'établir
        time.sleep(0.5)
        if not userdata["connecte"]:
            print("[ERREUR] Connexion non établie, arrêt.", file=sys.stderr)
            return 1

        while True:
            heure = datetime.now().strftime("%H:%M:%S")

            for capteur, conf in CAPTEURS.items():
                valeur = simulateur.mesurer(capteur)
                topic = f"{cfg.prefix}/{capteur}"
                payload = {
                    "capteur": capteur,
                    "valeur": valeur,
                    "unite": conf["unite"],
                    "horodatage": datetime.now().isoformat(timespec="seconds"),
                }
                info = client.publish(
                    topic,
                    payload=json.dumps(payload, ensure_ascii=False),
                    qos=0,
                    retain=True,  # décision 3 : dernier message connu conservé
                )
                if info.rc != mqtt.MQTT_ERR_SUCCESS:
                    print(f"[ALERTE] Envoi impossible sur {topic} (code {info.rc})",
                          file=sys.stderr)
                else:
                    # affichage de ce qui est envoyé (exigence de l'énoncé)
                    print(f"[{heure}] → {topic:<42} {valeur:>6.1f} {conf['unite']}")

            compteur += 1
            print(f"[{heure}] --- lot n°{compteur} envoyé ({len(CAPTEURS)} messages) ---")
            time.sleep(cfg.interval)

    except KeyboardInterrupt:
        # Ctrl+C : arrêt propre, jamais de trace illisible
        print("\n\n[STOP] Ctrl+C détecté — arrêt propre de l'émetteur...")
        return 0
    finally:
        try:
            client.disconnect()
        except Exception:
            pass
        client.loop_stop()

    return 0


if __name__ == "__main__":
    sys.exit(main())
