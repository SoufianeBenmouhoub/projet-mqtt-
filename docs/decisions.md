# Décisions binôme (à valider avant code)

Projet MQTT – Broker Mosquitto, émetteur et afficheur de mesures climatiques.
Binôme : **Soufiane** (émetteur) / **collègue** (afficheur).

Ces décisions sont prises **avant la première ligne de code** et devront être
justifiées oralement. Elles seront reprises telles quelles dans le `README.md`
final sur `main`.

---

## Décision 1 — Les topics

**Choix : un topic par mesure.**

```
salle/<nom-du-binome>/climat/temperature
salle/<nom-du-binome>/climat/humidite
salle/<nom-du-binome>/climat/pression
```

**Justification :**
- L'afficheur s'abonne avec un seul filtre `salle/<nom-du-binome>/climat/#`
  et reçoit quand même les trois mesures ;
- on peut n'écouter qu'une seule mesure plus tard (`.../climat/temperature`)
  sans changer le format des messages ;
- c'est l'usage naturel de MQTT : le topic porte *quel* est le sujet,
  le payload porte *la valeur* ;
- si une mesure est reçue en retard ou manque, elle n'entraîne pas l'erreur
  des deux autres (pas de couplage).

**Pourquoi pas un seul topic :** il faudrait parser les trois valeurs d'un
coup, on ne peut pas s'abonner à une seule mesure, et un message partiel
corromprait tout.

Le découpage sous `salle/<nom-du-binome>/climat/` nous appartient : chaque
mesure reçoit son propre niveau de topic.

---

## Décision 2 — Le format du message

**Choix : JSON, autoporteur (unité ET heure dans le payload).**

Exemple de payload publié sur `salle/<nom-du-binome>/climat/temperature` :

```json
{
  "capteur": "temperature",
  "valeur": 21.4,
  "unite": "°C",
  "horodatage": "2026-12-08T12:00:05"
}
```

**Justification :**
- **Unité dans le payload** : le topic ne doit contenir que la sémantique
  (`temperature`), pas des caractères comme `°C` ou `%` qui compliquent les
  filtres d'abonnement ; l'afficheur affiche `21.4 °C` sans deviner l'unité ;
- **heure de la mesure dans le payload** : c'est l'heure à laquelle la valeur
  a été produite par l'émetteur ; l'afficheur affiche en plus l'heure de
  *réception* (exigence de l'énoncé) — les deux peuvent différer si
  l'afficheur redémarre ;
- **JSON** : format structuré, parseable nativement en Python
  (`json.loads`), évite les split/regex fragiles du texte brut ;
- le champ `capteur` permet de vérifier à la réception sur quel topic le
  message aurait dû arriver (détection de faute de topic).

---

## Décision 3 — Le dernier message connu

**Choix : messages publiés en `retain = true`.**

**Justification :**
- quand l'afficheur démarre **après** l'émetteur, il affiche **tout de suite
  la dernière mesure connue** (conservée par le broker), puis enchaîne sur les
  suivantes : pas d'écran vide au démarrage ;
- le broker MQTT est fait pour ça : `retain` stocke le dernier message par
  topic, c'est la réponse standard à « dernier état connu » ;
- si l'afficheur redémarre, il retrouve l'état sans dépendre de l'émetteur
  (l'émetteur peut même être éteint) ;
- risque assumé : la mesure affichée à l'écran peut avoir quelques secondes
  d'ancienneté — l'horodatage du payload le montre clairement.

**Pourquoi pas attendre la suivante :** un écran vide au démarrage donne
l'impression que « rien ne marche » alors que le broker et l'émetteur
fonctionnent (cas « rien ne s'affiche » de l'énoncé).

---

## Décision 4 — L'accès au broker

**Choix : ouvert au réseau de la salle, connexions anonymes acceptées.**

Configuration Mosquitto :

```
listener 1883 0.0.0.0
allow_anonymous true
```

**Justification :**
- l'énoncé demande qu'un des deux postes héberge le broker **joignable depuis
  l'autre poste** : un Mosquitto fraîchement installé n'accepte que
  `localhost`, il faut donc ouvrir un listener sur `0.0.0.0` ;
- pas de mot de passe : sur un réseau de salle (LAN de TP), le risque est
  limité et l'exercice reste simple à déboguer avec `mosquitto_sub` /
  `mosquitto_pub` depuis les deux postes ;
- **risques acceptés et documentés** : n'importe qui sur le même réseau peut
  publier ou lire nos mesures (pas de confidentialité, pas d'intégrité) ; un
  collègue malveillant pourrait publier un faux topic `salle/<notre-binome>/...`.
  On l'accepte car ce sont des mesures **simulées** sans valeur réelle ;
- **contenu du risque** : aucun mot de passe, aucun TLS. En production il
  faudrait `allow_anonymous false` + `mosquitto_passwd` + port 8883 (TLS) ;
- pare-feu : ouvrir le port **1883/tcp** uniquement sur le poste hôte et
  vérifier depuis l'autre poste avec `mosquitto_sub -h <ip-du-broker>`.

---

## Décision 5 — Fréquence d'envoi et identifiants de client

**Choix : un envoi toutes les 5 secondes, identifiant de client unique par
application (`emetteur-<binome>` et `afficheur-<binome>`).**

**Justification :**
- l'énoncé exige un **intervalle régulier** et des valeurs qui **varient
  d'un envoi à l'autre** : 5 s est suffisamment fréquent pour voir le flux
  tourner en TP sans saturer la console ;
- MQTT impose un `client_id` unique : deux clients avec le même id se
  déconnectent mutuellement (cas « une application se déconnecte quand
  l'autre démarre » de l'énoncé) — nos deux ids sont donc distincts, et
  suffixés par le nom du binôme pour éviter les collisions avec les autres
  binômes ;
- l'identifiant est visible dans le journal du broker : on peut vérifier
  qui s'est connecté et quand.

---

## Résumé de la convention de topics et de configuration

| Élément | Valeur |
|---|---|
| Préfixe des topics | `salle/<nom-du-binome>/climat` |
| Topics publiés | `<préfixe>/temperature`, `<préfixe>/humidite`, `<préfixe>/pression` |
| Abonnement afficheur | `<préfixe>/#` |
| Format payload | JSON : `capteur`, `valeur`, `unite`, `horodatage` (ISO 8601) |
| Retain | `true` |
| Intervalle | 5 s |
| Port broker | 1883/tcp, listener `0.0.0.0`, anonyme |
| Client ID | `emetteur-<binome>`, `afficheur-<binome>` |
| Configuration | variables d'environnement `MQTT_*` + arguments CLI (défaut = env) |

---

## Décision 6 — TP02 : interface web (MQTT over WebSocket)

**Choix : bibliothèque MQTT.js (CDN unpkg/jsdelivr), abonnement unique avec joker, client ID unique par onglet, affichage immédiat via retain.**

**Justification :**
- Le broker accepte désormais **deux points d'écoute** : MQTT classique sur **1883** et **WebSocket sur 9001** ;
- le listener 1883 (MQTT classique) reste actif : les applications console du TP01 continuent de fonctionner sans changement ;
- la page web se connecte via WebSocket (`ws://<broker>:9001/mqtt`), sans serveur intermédiaire écrit par nous ;
- le broker tourne sur `0.0.0.0:9001` et le port **9001** est ouvert dans le pare-feu (règle `MQTT Projet - Port 9001`).

## Décision 6 — TP02 : réponses aux cinq décisions

1. **La bibliothèque.** MQTT.js, chargée depuis un CDN (`https://unpkg.com/mqtt@4.3.7/dist/mqtt.min.js`). Risque accepté : si la salle n'a plus Internet, la page ne se chargera pas. Alternative envisagée : Paho JS en local.
2. **L'abonnement.** Un seul abonnement avec joker : `<préfixe>/#`, et déduction de la mesure à partir du suffixe du topic (ex. `.../climat/temperature` → temperature).
3. **Le premier affichage.** La page affiche la **dernière valeur connue** grâce au `retain=true` du TP01 : à la connexion, le message retenu arrive immédiatement et l'afficheur web affiche l'état connu sans attendre.
4. **L'identifiant de client.** Un client MQTT par onglet : `afficheur-web-<random>` (généré côté navigateur), pour que les deux onglets soient deux clients indépendants.
5. **L'exposition.** Même broker, deuxième listener WebSocket sur le port **9001**, même niveau d'accès (anonyme) que TP01 ; le port 9001 est ouvert dans le pare-feu.

## Résumé TP02

| Élément | Valeur |
|---|---|
| Listener WebSocket | 9001, `0.0.0.0`, protocole `websockets` |
| Listener MQTT (TP01) | 1883, `0.0.0.0` (actif) |
| URL WebSocket page | `ws://10.10.221.46:9001/mqtt` (param `broker` possible) |
| Bibliothèque navigateur | MQTT.js via CDN (unpkg) |
| Abonnement | `<préfixe>/#` + parsing du suffixe |
| Client ID | `afficheur-web-<random>` |
| Accès | anonyme, port 9001 ouvert, pare-feu ouvert |
