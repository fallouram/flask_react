# Backend du Blog Personnel (Flask)

## Lancer le projet

```bash
python -m venv venv
venv\Scripts\activate          # Windows  (Linux/Mac : source venv/bin/activate)
pip install -r requirements.txt
python app.py
```

L'API tourne sur `http://127.0.0.1:5000`. Teste `http://127.0.0.1:5000/api/health` dans le navigateur : tu dois voir `{"status":"ok"}`.
La base SQLite est créée toute seule (dossier `instance/`).

## Variables d'environnement (production)

| Variable | Rôle |
|---|---|
| `SECRET_KEY` | clé qui signe les tokens (mets une longue valeur secrète) |
| `FRONTEND_URL` | adresse du React déployé (pour CORS), ex. `https://monblog.vercel.app` |
| `DATABASE_URL` | base de données (par défaut : SQLite) |

## Format des échanges

- Tout est en JSON.
- Les routes marquées 🔒 demandent l'en-tête `Authorization: Bearer <token>`.
- Une erreur renvoie toujours `{"message": "..."}` avec un code HTTP (400, 401, 403, 404, 409).

## Routes

| Méthode | Adresse | Envoie | Renvoie |
|---|---|---|---|
| POST | `/api/auth/register` | `fullName`, `username`, `password` | l'utilisateur (201) |
| POST | `/api/auth/login` | `username`, `password` | `{ token, user }` |
| GET 🔒 | `/api/auth/me` | | l'utilisateur connecté |
| GET 🔒 | `/api/articles/dashboard` | | mes articles + articles publics de mes amis |
| GET 🔒 | `/api/articles/mine` | | mes articles |
| POST 🔒 | `/api/articles` | `title`, `content`, `isPublic` | l'article (201) |
| GET 🔒 | `/api/articles/<id>` | | l'article |
| PUT 🔒 | `/api/articles/<id>` | `title`, `content`, `isPublic` (au choix) | l'article modifié |
| DELETE 🔒 | `/api/articles/<id>` | | `{ message }` |
| GET 🔒 | `/api/users/search?q=...` | | liste d'utilisateurs avec `isFriend` |
| GET 🔒 | `/api/friends` | | mes amis |
| POST 🔒 | `/api/friends` | `username` | l'ami ajouté (201) |
| DELETE 🔒 | `/api/friends/<friendId>` | | `{ message }` |
| GET 🔒 | `/api/articles/<id>/comments` | | commentaires de l'article |
| POST 🔒 | `/api/articles/<id>/comments` | `content` | le commentaire (201) |
| DELETE 🔒 | `/api/comments/<id>` | | `{ message }` |

## Règles appliquées par le serveur

- Mot de passe : 6 caractères minimum, stocké chiffré, jamais renvoyé.
- Nom d'utilisateur : unique, sans espace.
- Un article privé n'est visible que par son auteur.
- Un article public est visible par les amis de l'auteur. L'amitié est réciproque : quand A ajoute B, A et B se voient mutuellement leurs articles publics.
- Seul l'auteur peut modifier ou supprimer son article ; seul l'auteur d'un commentaire peut le supprimer.

## Forme des objets

```
Utilisateur : { id, fullName, username }
Article     : { id, title, content, isPublic, createdAt, authorId, author: { id, fullName, username } }
Commentaire : { id, content, createdAt, authorId, articleId, author: { ... } }
```
