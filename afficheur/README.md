# Afficheur

Application console Python qui s'abonne aux mesures du binôme (`<préfixe>/#`)
et affiche chaque message reçu : heure de réception, mesure, valeur et unité.
Elle tourne sur le poste qui **n'héberge pas** le broker.

## Installation

```bash
python -m venv .venv
# Windows : .venv\Scripts\activate    Linux/macOS : source .venv/bin/activate
pip install -r afficheur/requirements.txt
```

## Lancement

```bash
python afficheur/afficheur.py --host 10.10.221.46
```

| Option | Variable d'environnement | Défaut |
|---|---|---|
| `--host` | `MQTT_BROKER_HOST` | `localhost` |
| `--port` | `MQTT_BROKER_PORT` | `1883` |
| `--prefix` | `MQTT_TOPIC_PREFIX` | `salle/binome/climat` |
| `--client-id` | `MQTT_CLIENT_ID_AFFICHEUR` | `afficheur-<binome>` (tiré du préfixe) |
| `--env-file` | — | `config/app.env` |

Priorité : argument CLI > variable d'environnement > `config/app.env` > défaut.
Le plus simple : `cp config/app.env.example config/app.env`, puis remplir l'IP
du broker et le nom du binôme. Aucune modification du code n'est nécessaire.

## Exemple de sortie

```
Connexion au broker 10.10.221.46:1883...
Connecté à 10.10.221.46:1883 (client 'afficheur-binome'), abonné à 'salle/binome/climat/#'. Ctrl+C pour quitter.
[12:26:35] Température  : 21.4 °C  (mesurée à 12:00:00)  [dernière valeur connue]
[12:26:36] Humidité     : 48.2 %  (mesurée à 12:00:05)
[12:26:36] Pression     : 1013.6 hPa  (mesurée à 12:00:05)
^C
Afficheur arrêté.
```

- `[dernière valeur connue]` : message `retain` renvoyé par le broker au
  démarrage (décision 3).
- L'heure entre crochets est l'heure de **réception** ; « mesurée à » reprend
  le champ `horodatage` du payload (décision 2).
- Un payload qui n'est pas au format convenu est affiché brut avec la mention
  « format inattendu » au lieu de faire planter l'application.

## Gestion des erreurs

| Situation | Comportement |
|---|---|
| Broker éteint / port fermé | `Erreur : connexion refusée par …` + pistes, code de sortie 1 |
| Adresse inconnue | `Erreur : adresse du broker inconnue …`, code 1 |
| Pas de réponse (pare-feu) | `Erreur : pas de réponse … (délai dépassé)` après 5 s, code 1 |
| Broker refuse (anonyme interdit) | `Connexion refusée par le broker : Not authorized` + piste, code 1 |
| Connexion perdue en cours de route | message, puis reconnexion automatique (1 à 30 s) |
| Ctrl+C | déconnexion propre du broker, `Afficheur arrêté.`, code 0 |
