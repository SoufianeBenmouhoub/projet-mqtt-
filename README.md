# projet-mqtt- — Projet MQTT : Broker Mosquitto, émetteur et afficheur

Projet réalisé en binôme : **Soufiane** (émetteur) / **collègue** (afficheur).

## Objectif

Faire circuler des mesures entre deux applications console que nous écrivons nous-mêmes, via un broker **MQTT** (Message Queuing Telemetry Transport) que nous installons nous-mêmes.

- Un **broker Mosquitto** tourne sur l'un des deux postes et accepte les connexions de l'autre.
- Une **application console, l'émetteur**, publie des mesures simulées.
- Une **application console, l'afficheur**, les consomme et les affiche.
- Les deux applications ne se connaissent pas : elles ne connaissent que l'adresse du broker et les topics.

---

## 1. Installer le broker (Mosquitto)

### Windows
1. Télécharger l'installateur depuis <https://mosquitto.org/download/> (fichier `mosquitto-*.msi`).
2. Installer dans `C:\Program Files\mosquitto\`.
3. Copier la configuration : `config/mosquitto/broker.conf` → `C:\Program Files\mosquitto\broker.conf`.
4. Lancer le broker :
   ```
   & "C:\Program Files\mosquitto\mosquitto.exe" -c "C:\Program Files\mosquitto\broker.conf"
   ```
5. Autoriser le port **1883/tcp** dans le pare-feu Windows (Inbound, via `New-NetFirewallRule` en admin) : obligatoire pour que l'autre poste soit joignable.

### Vérification (de la même machine et depuis l'autre poste)
```powershell
# Terminal 2 (abonné) — sur l'autre poste, hôte = IP du broker :
mosquitto_sub -h 10.10.221.46 -t "test/#" -v

# Terminal 3 (émetteur) :
mosquitto_pub -h 10.10.221.46 -t "test/ping" -m "hello"

# Si rien n'arrive : check le port / le broker / le firewall
Get-NetTCPConnection -LocalPort 1883 -State Listen
```

> **Note** : un Mosquitto fraîchement installé n'accepte que `localhost` → il faut bien le listener sur `0.0.0.0`.

---

## 2. Installer l'émetteur (notre côté)

```powershell
cd "C:\Users\HP.COM\Documents\Projet par défaut\emetteur"
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe emetteur.py --host 10.10.221.46 --port 1883
```

---

## 3. Lancer l'émetteur / l'afficheur

| Rôle | Commande |
|---|---|
| **Émetteur** (notre appli) | `.\.venv\Scripts\python.exe emetteur.py --host <BROKER> --port 1883 --prefix salle/<binome>/climat --interval 5` |
| **Afficheur** (collègue) | `afficheur.py --host <BROKER> --port 1883 --prefix salle/<binome>/climat` |

---

## 4. Configuration commune

L'adresse du broker, le port et le préfixe des topics se changent **sans toucher au code** :
- via **arguments CLI** (`--host`, `--port`, `--prefix`)
- ou via **variables d'environnement** : `MQTT_BROKER_HOST`, `MQTT_BROKER_PORT`, `MQTT_TOPIC_PREFIX`, `MQTT_CLIENT_ID_EMETTEUR`, `MQTT_PUBLISH_INTERVAL`
- priorité : argument CLI → env → défaut

---

## 5. Les décisions du binôme (à valider oralement)

1. **Topics** : un topic par mesure (`salle/<binome>/climat/temperature`, `/humidite`, `/pression`).
2. **Format du message** : JSON avec `capteur`, `valeur`, `unite`, `horodatage` (ISO 8601). L'unité et l'heure sont dans le payload.
3. **Dernier message connu** : `retain = true` (l'afficheur affiche immédiatement la dernière mesure).
4. **Accès au broker** : anonyme, ouvert sur le réseau de la salle (risque accepté, noté).
5. **Fréquence / identifiants** : intervalle d'envoi **5 s** ; client IDs uniques : `emetteur-<binome>`, `afficheur-<binome>`.

Détail et justifications : [`docs/decisions.md`](docs/decisions.md).

---

## 6. Dépôts et branches

- `main` : version finale fonctionnelle (intégration des deux branches).
- `feature/broker-emetteur` : branche de travail (émetteur) — créée à partir de `main`.
- Le binôme doit créer sa branche (ex. `feature/broker-afficheur`) **depuis `main`, sans toucher** à `feature/broker-emetteur`.

---

## 7. Debug / FAQ

| Symptôme | Cause probable | Solution |
|---|---|---|
| `Connection refused` | Broker KO / port / firewall | Broker tourne ? port 1883 ? firewall ? |
| `Not authorised` | `allow_anonymous` à false | Mettre `true` dans `broker.conf` |
| Rien ne s'affiche, aucune erreur | Topic différent (casse compte) | Comparer caractère par caractère |
| Déconnexion au démarrage | Client ID en collision | IDs uniques |
| Sous WSL | Broker pas joignable | Installer sous Linux/macOS/Windows, pas dans WSL |
| Aucun log | Journal du broker = allié | Regarder la fenêtre du broker |

---

## TP02 — WebSocket et interface web

### Ce qui a été ajouté
- **Broker** : second listener Mosquitto sur le port **9001** (`protocol websockets`), en plus du listener MQTT 1883 (TP01) — les deux actifs simultanément.
- **Page web** : `web/index.html` (MQTT.js via CDN `unpkg.com/mqtt@4.3.7`, connexion WebSocket `ws://<broker>:9001/mqtt`).
- **Configuration broker** : `config/mosquitto/broker.conf` (listener 9001 + protocol websockets).

### Comment lancer
1. Le broker tourne (avec les deux listeners).
2. Ouvrir `web/index.html` dans un navigateur — ou servir le dossier `web/` via un petit serveur HTTP statique.
3. La page se connecte en WebSocket, s'abonne à `<préfixe>/#`, affiche les mesures, indique l'état de connexion.

### Décisions TP02 (réponses)
1. Bibliothèque : MQTT.js (CDN).
2. Abonnement : joker `<préfixe>/#` + parsing.
3. Premier affichage : retain → affiche la dernière valeur connue.
4. Client ID : `afficheur-web-<random>` par onglet.
5. Exposition : port 9001, anonyme, pare-feu ouvert.

---

## 8. État final attendu

- Broker Mosquitto ✅ (0.0.0.0:1883, anonyme)
- Émetteur ✅ (publie temp/humidité/pression JSON + retain, toutes les 5 s, affiche)
- Afficheur ✅ (à faire par le collègue)
- README ✅ (celui-ci)
- Décisions ✅ (docs/decisions.md)

---

## 9. Commandes de validation rapides (à rendre dans le rendu)

```powershell
mosquitto_sub -h 10.10.221.46 -t "salle/soufiane/climat/#" -v   # doit recevoir les 3 mesures
mosquitto_pub -h 10.10.221.46 -t "test/final" -m "pong"
```

---

## 10. État git

```bash
git status
git branch -a
git log --oneline -5
```

---

*Fin du README — dernier fichier à committer et pousser sur la branche finale.*
