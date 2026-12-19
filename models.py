from datetime import datetime, timezone

from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()


def maintenant():
    """Date UTC sans fuseau (SQLite ne conserve pas le fuseau horaire)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def en_iso(date):
    """Date au format ISO avec un Z final, facile à lire côté JavaScript."""
    return date.isoformat() + "Z"


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    username = db.Column(db.String(50), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        # Le mot de passe (même chiffré) n'est JAMAIS renvoyé au front.
        return {
            "id": self.id,
            "fullName": self.full_name,
            "username": self.username,
        }


class Article(db.Model):
    __tablename__ = "articles"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    is_public = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=maintenant)
    author_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)

    author = db.relationship("User", backref=db.backref("articles", lazy=True))
    comments = db.relationship(
        "Comment", backref="article", cascade="all, delete-orphan", lazy=True
    )

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "content": self.content,
            "isPublic": self.is_public,
            "createdAt": en_iso(self.created_at),
            "authorId": self.author_id,
            "author": self.author.to_dict(),
        }


class Friendship(db.Model):
    """user_id a ajouté friend_id. À l'ajout, la ligne inverse est aussi créée
    (l'amitié est réciproque)."""

    __tablename__ = "friendships"
    __table_args__ = (db.UniqueConstraint("user_id", "friend_id"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    friend_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)

    user = db.relationship("User", foreign_keys=[user_id])
    friend = db.relationship("User", foreign_keys=[friend_id])


class Comment(db.Model):
    __tablename__ = "comments"

    id = db.Column(db.Integer, primary_key=True)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=maintenant)
    author_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    article_id = db.Column(db.Integer, db.ForeignKey("articles.id"), nullable=False)

    author = db.relationship("User")

    def to_dict(self):
        return {
            "id": self.id,
            "content": self.content,
            "createdAt": en_iso(self.created_at),
            "authorId": self.author_id,
            "articleId": self.article_id,
            "author": self.author.to_dict(),
        }
