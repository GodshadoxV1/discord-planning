# discord-planning

Bot Discord de gestion de planning partagé dans un salon privé.

## Fonctions

- Ajouter, liste, terminer et annuler des rendez-vous ou des tâches.
- Utiliser les commandes slash `/planning` ou des phrases françaises.
- Convertir les dates d’`Europe/Paris` en UTC, avec vérification des heures d’été et d’hiver.
- Envoyer un rappel dans le salon avant chaque échéance.
- Stocker les données localement dans SQLite.

## Configuration Discord

1. Crée une application sur [Discord Developer Portal](https://discord.com/developers/applications).
2. Crée un bot et copie son token dans `DISCORD_BOT_TOKEN`.
3. Active **Message Content Intent** dans la section Bot de l’application pour les phrases en langage naturel.
4. Invite le bot sur un serveur privé avec les scopes `bot` et `applications.commands`.
5. Donne-lui les permissions de lecture et d’envoi de messages dans le salon choisi.
6. Récupère les IDs du serveur et du salon, puis renseigne-les dans `.env`.

## Installation locale

```bash
uv sync
cp .env.example .env
```

Renseigne `.env` :

```text
DISCORD_BOT_TOKEN=
DISCORD_GUILD_ID=
DISCORD_CHANNEL_ID=
DATABASE_PATH=planning.db
TIMEZONE=Europe/Paris
REMINDER_LEAD_MINUTES=15
```

Ne committe jamais `.env` ni le fichier `planning.db`.

## Lancement

```bash
uv run python -m discord_planning
```

Le bot doit rester lancé pour recevoir les messages et envoyer les rappels.

## Commandes slash

```text
/planning add title:"Dentiste" date:"2027-01-05" time:"18:00" kind:"Rendez-vous"
/planning add title:"Courses" date:"2027-01-08" time:"09:30" kind:"Tâche"
/planning list
/planning done entry_id:1
/planning cancel entry_id:1
```

Les réponses slash sont éphémères. Le planning est partagé entre les membres du salon configuré.

## Phrases acceptées

```text
ajoute rendez-vous dentiste demain à 18h
ajoute tâche courses vendredi à 09h30
ajoute rdv reunion 2027-02-03 à 14:15
montre mon planning
annule 1
termine 1
```

Formats de date acceptés :

- `YYYY-MM-DD`
- `DD/MM/YYYY`
- `aujourd'hui`
- `demain`
- `lundi`, `mardi`, etc., avec éventuellement `prochain`

Formats d’heure acceptés : `18h`, `18h30`, `9h`, `09:30`.

Le parseur est déterministe : il couvre ces formats, pas toutes les formulations possibles.

## Rappels

Le bot vérifie les échéances toutes les 30 secondes. Un rappel est envoyé dans le salon lorsque l’échéance est dans la fenêtre `REMINDER_LEAD_MINUTES`, puis marqué comme envoyé pour éviter les doublons.

## Tests

```bash
uv run pytest
```

## Limites

- Version locale sans déploiement Mistral Studio.
- Le plan Free ne permet pas les deployments managés, apps, triggers ou evaluations Studio.
- Le parseur de phrases est volontairement limité aux formats documentés.
- Le dépôt étant public, garde `.env`, les tokens et la base de données hors Git.
