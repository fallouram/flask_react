import os
from datetime import timedelta

from flask import Flask, jsonify, request
from flask_cors import CORS
from flask_jwt_extended import (
    JWTManager,
    create_access_token,
    get_jwt_identity,
    jwt_required,
)
from sqlalchemy import and_, or_

from models import Article, Comment, Friendship, User, db

app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get(
    "DATABASE_URL", "sqlite:///blog.db"
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["JWT_SECRET_KEY"] = os.environ.get("SECRET_KEY", "changez-moi-en-production")
app.config["JWT_ACCESS_TOKEN_EXPIRES"] = timedelta(days=1)

# En production, mets FRONTEND_URL à l'adresse de ton React déployé.
CORS(app, resources={r"/api/*": {"origins": os.environ.get("FRONTEND_URL", "*")}})

db.init_app(app)
jwt = JWTManager(app)

with app.app_context():
    db.create_all()


# ---------------------------------------------------------------- utilitaires


def erreur(message, code):
    return jsonify({"message": message}), code


def corps():
    return request.get_json(silent=True) or {}


def utilisateur_courant_id():
    return int(get_jwt_identity())


def ids_amis(uid):
    """Identifiants des personnes que uid a ajoutées."""
    return {f.friend_id for f in Friendship.query.filter_by(user_id=uid).all()}


def trouver_par_username(username):
    return User.query.filter(
        db.func.lower(User.username) == username.strip().lower()
    ).first()


def peut_voir(article, uid):
    """Un article est visible par son auteur, ou s'il est public et que
    le lecteur a ajouté l'auteur comme ami."""
    if article.author_id == uid:
        return True
    return article.is_public and article.author_id in ids_amis(uid)


# ------------------------------------------------------- erreurs en JSON


@app.errorhandler(404)
def non_trouve(_):
    return erreur("Ressource introuvable.", 404)


@app.errorhandler(405)
def methode_non_autorisee(_):
    return erreur("Méthode non autorisée.", 405)


@jwt.unauthorized_loader
def token_manquant(_raison):
    return erreur("Connexion requise.", 401)


@jwt.invalid_token_loader
def token_invalide(_raison):
    return erreur("Session invalide, reconnecte-toi.", 401)


@jwt.expired_token_loader
def token_expire(_entete, _donnees):
    return erreur("Session expirée, reconnecte-toi.", 401)


# --------------------------------------------------------------------- santé


@app.get("/api/health")
def health():
    return jsonify({"status": "ok"})


# ------------------------------------------------------- authentification


@app.post("/api/auth/register")
def inscription():
    data = corps()
    nom = str(data.get("fullName", "")).strip()
    username = str(data.get("username", "")).strip()
    password = str(data.get("password", ""))

    if not nom or not username or not password:
        return erreur("Tous les champs sont obligatoires.", 400)
    if " " in username:
        return erreur("Le nom d'utilisateur ne doit pas contenir d'espace.", 400)
    if len(password) < 6:
        return erreur("Le mot de passe doit contenir au moins 6 caractères.", 400)
    if trouver_par_username(username):
        return erreur("Ce nom d'utilisateur existe déjà.", 409)

    user = User(full_name=nom, username=username)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    return jsonify(user.to_dict()), 201


@app.post("/api/auth/login")
def connexion():
    data = corps()
    username = str(data.get("username", "")).strip()
    password = str(data.get("password", ""))

    user = trouver_par_username(username) if username else None
    if not user or not user.check_password(password):
        return erreur("Identifiants incorrects.", 401)

    token = create_access_token(identity=str(user.id))
    return jsonify({"token": token, "user": user.to_dict()})


@app.get("/api/auth/me")
@jwt_required()
def moi():
    user = db.session.get(User, utilisateur_courant_id())
    if not user:
        return erreur("Utilisateur introuvable.", 404)
    return jsonify(user.to_dict())


# ---------------------------------------------------------------- articles


@app.get("/api/articles/dashboard")
@jwt_required()
def tableau_de_bord():
    """Mes articles (privés et publics) + les articles publics de mes amis."""
    uid = utilisateur_courant_id()
    amis = ids_amis(uid)
    articles = (
        Article.query.filter(
            or_(
                Article.author_id == uid,
                and_(Article.author_id.in_(amis), Article.is_public.is_(True)),
            )
        )
        .order_by(Article.created_at.desc())
        .all()
    )
    return jsonify([a.to_dict() for a in articles])


@app.get("/api/articles/mine")
@jwt_required()
def mes_articles():
    uid = utilisateur_courant_id()
    articles = (
        Article.query.filter_by(author_id=uid)
        .order_by(Article.created_at.desc())
        .all()
    )
    return jsonify([a.to_dict() for a in articles])


@app.post("/api/articles")
@jwt_required()
def creer_article():
    data = corps()
    titre = str(data.get("title", "")).strip()
    contenu = str(data.get("content", "")).strip()
    if not titre or not contenu:
        return erreur("Le titre et le contenu sont obligatoires.", 400)

    article = Article(
        title=titre,
        content=contenu,
        is_public=bool(data.get("isPublic", False)),
        author_id=utilisateur_courant_id(),
    )
    db.session.add(article)
    db.session.commit()
    return jsonify(article.to_dict()), 201


@app.get("/api/articles/<int:article_id>")
@jwt_required()
def detail_article(article_id):
    article = db.session.get(Article, article_id)
    if not article or not peut_voir(article, utilisateur_courant_id()):
        return erreur("Article introuvable.", 404)
    return jsonify(article.to_dict())


@app.put("/api/articles/<int:article_id>")
@jwt_required()
def modifier_article(article_id):
    uid = utilisateur_courant_id()
    article = db.session.get(Article, article_id)
    if not article or not peut_voir(article, uid):
        return erreur("Article introuvable.", 404)
    if article.author_id != uid:
        return erreur("Seul l'auteur peut modifier cet article.", 403)

    data = corps()
    if "title" in data:
        titre = str(data["title"]).strip()
        if not titre:
            return erreur("Le titre ne peut pas être vide.", 400)
        article.title = titre
    if "content" in data:
        contenu = str(data["content"]).strip()
        if not contenu:
            return erreur("Le contenu ne peut pas être vide.", 400)
        article.content = contenu
    if "isPublic" in data:
        article.is_public = bool(data["isPublic"])

    db.session.commit()
    return jsonify(article.to_dict())


@app.delete("/api/articles/<int:article_id>")
@jwt_required()
def supprimer_article(article_id):
    uid = utilisateur_courant_id()
    article = db.session.get(Article, article_id)
    if not article or not peut_voir(article, uid):
        return erreur("Article introuvable.", 404)
    if article.author_id != uid:
        return erreur("Seul l'auteur peut supprimer cet article.", 403)

    db.session.delete(article)
    db.session.commit()
    return jsonify({"message": "Article supprimé."})


# ------------------------------------------------------------------- amis


@app.get("/api/users/search")
@jwt_required()
def rechercher_utilisateurs():
    uid = utilisateur_courant_id()
    q = request.args.get("q", "").strip()
    if not q:
        return jsonify([])

    amis = ids_amis(uid)
    users = (
        User.query.filter(User.id != uid, User.username.ilike(f"%{q}%"))
        .order_by(User.username)
        .limit(20)
        .all()
    )
    return jsonify([{**u.to_dict(), "isFriend": u.id in amis} for u in users])


@app.get("/api/friends")
@jwt_required()
def liste_amis():
    uid = utilisateur_courant_id()
    liens = Friendship.query.filter_by(user_id=uid).all()
    return jsonify([lien.friend.to_dict() for lien in liens])


@app.post("/api/friends")
@jwt_required()
def ajouter_ami():
    uid = utilisateur_courant_id()
    username = str(corps().get("username", "")).strip()
    if not username:
        return erreur("Le nom d'utilisateur est obligatoire.", 400)

    cible = trouver_par_username(username)
    if not cible:
        return erreur("Aucun utilisateur avec ce nom.", 404)
    if cible.id == uid:
        return erreur("Tu ne peux pas t'ajouter toi-même.", 400)
    if cible.id in ids_amis(uid):
        return erreur("Cet utilisateur est déjà dans tes amis.", 409)

    db.session.add(Friendship(user_id=uid, friend_id=cible.id))
    # L'amitié est réciproque : l'ami ajouté voit aussi les articles publics
    # de celui qui l'a ajouté (et inversement).
    if not Friendship.query.filter_by(user_id=cible.id, friend_id=uid).first():
        db.session.add(Friendship(user_id=cible.id, friend_id=uid))
    db.session.commit()
    return jsonify(cible.to_dict()), 201


@app.delete("/api/friends/<int:friend_id>")
@jwt_required()
def retirer_ami(friend_id):
    uid = utilisateur_courant_id()
    lien = Friendship.query.filter_by(user_id=uid, friend_id=friend_id).first()
    if not lien:
        return erreur("Cet utilisateur n'est pas dans tes amis.", 404)
    inverse = Friendship.query.filter_by(user_id=friend_id, friend_id=uid).first()
    db.session.delete(lien)
    if inverse:
        db.session.delete(inverse)
    db.session.commit()
    return jsonify({"message": "Ami retiré."})


# ------------------------------------------------------------ commentaires


@app.get("/api/articles/<int:article_id>/comments")
@jwt_required()
def liste_commentaires(article_id):
    article = db.session.get(Article, article_id)
    if not article or not peut_voir(article, utilisateur_courant_id()):
        return erreur("Article introuvable.", 404)
    commentaires = (
        Comment.query.filter_by(article_id=article_id)
        .order_by(Comment.created_at.asc())
        .all()
    )
    return jsonify([c.to_dict() for c in commentaires])


@app.post("/api/articles/<int:article_id>/comments")
@jwt_required()
def ajouter_commentaire(article_id):
    uid = utilisateur_courant_id()
    article = db.session.get(Article, article_id)
    if not article or not peut_voir(article, uid):
        return erreur("Article introuvable.", 404)

    contenu = str(corps().get("content", "")).strip()
    if not contenu:
        return erreur("Le commentaire ne peut pas être vide.", 400)

    commentaire = Comment(content=contenu, author_id=uid, article_id=article_id)
    db.session.add(commentaire)
    db.session.commit()
    return jsonify(commentaire.to_dict()), 201


@app.delete("/api/comments/<int:comment_id>")
@jwt_required()
def supprimer_commentaire(comment_id):
    uid = utilisateur_courant_id()
    commentaire = db.session.get(Comment, comment_id)
    if not commentaire:
        return erreur("Commentaire introuvable.", 404)
    if commentaire.author_id != uid:
        return erreur("Seul l'auteur peut supprimer ce commentaire.", 403)

    db.session.delete(commentaire)
    db.session.commit()
    return jsonify({"message": "Commentaire supprimé."})


if __name__ == "__main__":
    app.run(debug=True, port=5000)
