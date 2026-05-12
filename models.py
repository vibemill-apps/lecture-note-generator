from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime

db = SQLAlchemy()

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)
    notes = db.relationship('LectureNote', backref='author', lazy='dynamic')

    def __repr__(self):
        return f'<User {self.username}>'

class LectureNote(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    raw_notes = db.Column(db.Text, nullable=False)
    generated_notes = db.Column(db.Text, default='')
    key_concepts = db.Column(db.Text, default='[]')  # JSON list
    definitions = db.Column(db.Text, default='[]')   # JSON list
    practice_questions = db.Column(db.Text, default='[]')  # JSON list
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f'<LectureNote {self.title}>'
