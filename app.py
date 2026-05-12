import os
import json
import re
from flask import Flask, render_template, redirect, url_for, flash, request
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField, PasswordField, SubmitField, BooleanField
from wtforms.validators import DataRequired, Email, EqualTo, Length
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, User, LectureNote

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-production')
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'sqlite:///lecture_notes.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

# ---------- Forms ----------
class LoginForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired()])
    password = PasswordField('Password', validators=[DataRequired()])
    remember = BooleanField('Remember Me')
    submit = SubmitField('Log In')

class RegisterForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired(), Length(min=2, max=20)])
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired(), Length(min=6)])
    confirm = PasswordField('Confirm Password', validators=[DataRequired(), EqualTo('password')])
    submit = SubmitField('Register')

class NoteForm(FlaskForm):
    title = StringField('Lecture Title', validators=[DataRequired(), Length(max=200)])
    raw_notes = TextAreaField('Paste your messy lecture notes here', validators=[DataRequired()])
    submit = SubmitField('Add Lecture & Generate Study Guide')

# ---------- User Loader ----------
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# ---------- AI Simulation ----------
def extract_study_material(raw_notes):
    """Simulates AI extraction of key concepts, definitions, and questions from raw notes."""
    # Simple heuristics
    sentences = re.split(r'(?<=[.!?])\s+', raw_notes)
    concepts = set()
    definitions = []
    questions = []

    # Extract capitalized multi-word phrases (potential key concepts)
    # Find all capitalized words that are not at start of sentence
    for sentence in sentences:
        # Find words that start with uppercase and length > 2, excluding first word of sentence
        # Use regex to find all capitalized words
        words = re.findall(r'\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\b', sentence)
        for w in words:
            # Avoid single-letter or very short
            if len(w) > 2:
                concepts.add(w.strip())

        # Definitions: sentences containing "is" or "are" with a subject and predicate
        if re.search(r'\b(is|are)\b', sentence, re.IGNORECASE) and len(sentence) > 20:
            definitions.append(sentence.strip())

        # Questions: sentences ending with ?
        if sentence.strip().endswith('?'):
            questions.append(sentence.strip())

    # Remove empty strings
    concepts = [c for c in concepts if c]
    definitions = [d for d in definitions if d]
    questions = [q for q in questions if q]

    # Generate a structured study guide markdown
    study_guide = "# Study Guide\n\n"
    study_guide += "## Key Concepts\n"
    if concepts:
        for c in concepts[:10]:
            study_guide += f"- **{c}**\n"
    else:
        study_guide += "*No key concepts automatically extracted.*\n"
    study_guide += "\n## Definitions\n"
    if definitions:
        for d in definitions[:5]:
            study_guide += f"- {d}\n"
    else:
        study_guide += "*No definitions automatically extracted.*\n"
    study_guide += "\n## Practice Questions\n"
    if questions:
        for q in questions[:5]:
            study_guide += f"- {q}\n"
    else:
        study_guide += "*No questions automatically extracted.*\n"

    return {
        'generated_notes': study_guide,
        'key_concepts': json.dumps(concepts),
        'definitions': json.dumps(definitions),
        'practice_questions': json.dumps(questions)
    }

# ---------- Routes ----------
@app.route('/')
@login_required
def index():
    notes = LectureNote.query.filter_by(user_id=current_user.id).order_by(LectureNote.updated_at.desc()).all()
    form = NoteForm()
    return render_template('index.html', notes=notes, form=form)

@app.route('/notes/new', methods=['POST'])
@login_required
def new_note():
    form = NoteForm()
    if form.validate_on_submit():
        title = form.title.data
        raw_notes = form.raw_notes.data
        extracted = extract_study_material(raw_notes)
        note = LectureNote(
            title=title,
            raw_notes=raw_notes,
            generated_notes=extracted['generated_notes'],
            key_concepts=extracted['key_concepts'],
            definitions=extracted['definitions'],
            practice_questions=extracted['practice_questions'],
            author=current_user
        )
        db.session.add(note)
        db.session.commit()
        flash('Lecture added and study guide generated!', 'success')
    else:
        for field, errors in form.errors.items():
            for error in errors:
                flash(f'{field}: {error}', 'danger')
    return redirect(url_for('index'))

@app.route('/notes/<int:note_id>/delete', methods=['POST'])
@login_required
def delete_note(note_id):
    note = LectureNote.query.get_or_404(note_id)
    if note.author != current_user:
        flash('You do not have permission to delete this note.', 'danger')
        return redirect(url_for('index'))
    db.session.delete(note)
    db.session.commit()
    flash('Lecture note deleted.', 'info')
    return redirect(url_for('index'))

@app.route('/notes/<int:note_id>/regenerate', methods=['POST'])
@login_required
def regenerate_study_guide(note_id):
    note = LectureNote.query.get_or_404(note_id)
    if note.author != current_user:
        flash('Permission denied.', 'danger')
        return redirect(url_for('index'))
    extracted = extract_study_material(note.raw_notes)
    note.generated_notes = extracted['generated_notes']
    note.key_concepts = extracted['key_concepts']
    note.definitions = extracted['definitions']
    note.practice_questions = extracted['practice_questions']
    db.session.commit()
    flash('Study guide regenerated!', 'success')
    return redirect(url_for('index'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data).first()
        if user and check_password_hash(user.password_hash, form.password.data):
            login_user(user, remember=form.remember.data)
            next_page = request.args.get('next')
            flash('Logged in successfully.', 'success')
            return redirect(next_page or url_for('index'))
        else:
            flash('Invalid username or password.', 'danger')
    return render_template('login.html', form=form)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    form = RegisterForm()
    if form.validate_on_submit():
        existing = User.query.filter((User.username == form.username.data) | (User.email == form.email.data)).first()
        if existing:
            flash('Username or email already taken.', 'danger')
            return render_template('login.html', form=form, register_mode=True)
        hashed = generate_password_hash(form.password.data)
        user = User(username=form.username.data, email=form.email.data, password_hash=hashed)
        db.session.add(user)
        db.session.commit()
        flash('Account created! You can now log in.', 'success')
        return redirect(url_for('login'))
    return render_template('login.html', form=form, register_mode=True)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Logged out.', 'info')
    return redirect(url_for('login'))

# ---------- Init DB ----------
with app.app_context():
    db.create_all()

if __name__ == '__main__':
    app.run(debug=True)
