import json
import os
import random
import string
from datetime import datetime, timedelta
from functools import wraps

from flask import (
    Flask,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)
from flask_login import (
    LoginManager,
    UserMixin,
    current_user,
    login_required,
    login_user,
    logout_user,
)
from flask_mail import Mail, Message
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import inspect, text
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

from api_keys.config import *

app = Flask(__name__)
app.config["SECRET_KEY"] = SECRET_KEY
app.config["SQLALCHEMY_DATABASE_URI"] = SQLALCHEMY_DATABASE_URI
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = SQLALCHEMY_TRACK_MODIFICATIONS
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = MAX_CONTENT_LENGTH

# Flask-Mail configuration (for OTP verification emails)
app.config["MAIL_SERVER"] = MAIL_SERVER
app.config["MAIL_PORT"] = MAIL_PORT
app.config["MAIL_USE_TLS"] = MAIL_USE_TLS
app.config["MAIL_USE_SSL"] = MAIL_USE_SSL
app.config["MAIL_USERNAME"] = MAIL_USERNAME
app.config["MAIL_PASSWORD"] = MAIL_PASSWORD
app.config["MAIL_DEFAULT_SENDER"] = MAIL_DEFAULT_SENDER

# <<< Add this line here to see which DB is active >>>
print("ACTIVE DATABASE:", app.config["SQLALCHEMY_DATABASE_URI"])

db = SQLAlchemy(app)
mail = Mail(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"

# Ensure upload directories exist
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(os.path.join(UPLOAD_FOLDER, "recordings"), exist_ok=True)
os.makedirs(os.path.join(UPLOAD_FOLDER, "lessons"), exist_ok=True)
os.makedirs(os.path.join(UPLOAD_FOLDER, "avatars"), exist_ok=True)


# Database Models
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    is_admin = db.Column(db.Boolean, default=False, nullable=False)
    is_verified = db.Column(db.Boolean, default=False, nullable=False)
    display_name = db.Column(db.String(120))
    bio = db.Column(db.Text)
    location = db.Column(db.String(120))
    website = db.Column(db.String(255))
    avatar_url = db.Column(db.String(255))
    role = db.Column(
        db.String(20), default="user", nullable=False
    )  # user, teacher, admin
    proficiency_level = db.Column(
        db.String(20), default="Beginner", nullable=False
    )  # Beginner, Intermediate, Advanced
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def get_stats(self):
        """Calculate user progress statistics."""
        active_recordings = [r for r in self.recordings if not r.is_deleted]
        total_recordings = len(active_recordings)
        
        avg_wpm = 0
        if total_recordings > 0:
            avg_wpm = sum(r.words_per_minute for r in active_recordings) / total_recordings
            
        avg_score = 0
        if total_recordings > 0:
            scores = [r.score for r in active_recordings if r.score is not None]
            if scores:
                avg_score = sum(scores) / len(scores)
                
        total_minutes = sum(r.duration_seconds for r in active_recordings) / 60
        
        return {
            "total_recordings": total_recordings,
            "avg_wpm": round(avg_wpm, 1),
            "avg_score": round(avg_score, 1),
            "total_minutes": round(total_minutes, 1),
            "proficiency": self.proficiency_level
        }

    def get_detailed_history(self, start_date=None, end_date=None):
        """Get detailed progress history for charting and reporting."""
        query = Recording.query.filter_by(user_id=self.id, is_deleted=False)
        
        if start_date:
            query = query.filter(Recording.created_at >= start_date)
        if end_date:
            query = query.filter(Recording.created_at <= end_date)
            
        recordings = query.order_by(Recording.created_at.asc()).all()
        
        history = []
        for rec in recordings:
            history.append({
                "id": rec.id,
                "date": rec.created_at.strftime("%Y-%m-%d %H:%M:%S"),
                "short_date": rec.created_at.strftime("%Y-%m-%d"),
                "wpm": round(rec.words_per_minute, 1),
                "duration": round(rec.duration_seconds, 1),
                "score": rec.score or 0,
                "lesson_title": rec.lesson.title if rec.lesson else "General Practice"
            })
        return history


class Recording(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    filename = db.Column(db.String(255), nullable=False)
    transcript = db.Column(db.Text)
    lesson_id = db.Column(db.Integer, db.ForeignKey("lesson.id"), nullable=True)
    ai_feedback = db.Column(db.Text)  # OpenAI-generated feedback on what user said
    words_per_minute = db.Column(db.Float)
    duration_seconds = db.Column(db.Float)
    score = db.Column(db.Integer)  # Simple 1–5 score for this recording
    pronunciation_data = db.Column(db.Text)  # JSON: structured pronunciation analytics
    is_deleted = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user = db.relationship("User", backref=db.backref("recordings", lazy=True))
    lesson = db.relationship("Lesson", backref=db.backref("recordings", lazy=True))


class Lesson(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(100), nullable=False, default="General")
    difficulty = db.Column(db.String(20), nullable=False)  # Easy, Medium, Hard
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Progress(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    recording_id = db.Column(db.Integer, db.ForeignKey("recording.id"), nullable=True)
    words_per_minute = db.Column(db.Float, nullable=False)
    date = db.Column(db.DateTime, default=datetime.utcnow)
    user = db.relationship("User", backref=db.backref("progress", lazy=True))


class Review(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    recording_id = db.Column(db.Integer, db.ForeignKey("recording.id"), nullable=False)
    reviewer_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    feedback_text = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    recording = db.relationship("Recording", backref=db.backref("reviews", lazy=True))
    reviewer = db.relationship("User", backref=db.backref("reviews_given", lazy=True))


class Vocabulary(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    word = db.Column(db.String(100), nullable=False)
    phonetic = db.Column(db.String(200))
    definition = db.Column(db.Text)
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user = db.relationship("User", backref=db.backref("vocabulary", lazy=True))


class Goal(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    daily_minutes = db.Column(db.Integer, nullable=False, default=15)
    current_streak = db.Column(db.Integer, default=0)
    last_activity_date = db.Column(db.Date)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user = db.relationship("User", backref=db.backref("goals", lazy=True))


class OTPVerification(db.Model):
    """Stores one-time password codes for email verification and login 2FA."""

    __tablename__ = "otp_verification"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    otp_code = db.Column(db.String(6), nullable=False)
    # 'registration' → verify new account  |  'login' → 2FA on sign-in
    purpose = db.Column(db.String(20), nullable=False, default="registration")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    expires_at = db.Column(db.DateTime, nullable=False)
    is_used = db.Column(db.Boolean, default=False, nullable=False)
    attempts = db.Column(db.Integer, default=0, nullable=False)
    user = db.relationship("User", backref=db.backref("otp_records", lazy=True))


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


# Speech-to-Text using Google API (simplified for free tier)
def transcribe_audio(file_path, fast_mode=False):
    """
    Transcribe audio using Google Speech API with maximum speed/accuracy balance.
    """
    try:
        import os
        import io
        import speech_recognition as sr
        from pydub import AudioSegment

        # ── 1. Load audio ───────────────────────────────────────────────
        audio = AudioSegment.from_file(file_path)

        if not fast_mode:
            # High-quality processing for final results
            audio = audio.set_channels(1).set_frame_rate(16000).set_sample_width(2).normalize()
        else:
            # Fast mode: minimal processing to reduce latency
            if audio.channels > 1 or audio.frame_rate != 16000:
                audio = audio.set_channels(1).set_frame_rate(16000)

        # ── 2. Export to memory instead of disk to save I/O time ──────────
        wav_io = io.BytesIO()
        audio.export(wav_io, format="wav")
        wav_io.seek(0)

        r = sr.Recognizer()
        # Fast mode threshold for speed; dynamic for final accuracy
        if fast_mode:
            r.energy_threshold = 400
            r.dynamic_energy_threshold = False
        else:
            r.dynamic_energy_threshold = True
            r.energy_threshold = 300

        with sr.AudioFile(wav_io) as source:
            audio_data = r.record(source)

        # ── 3. Recognize ────────────────────────────────────────────────
        try:
            # show_all=True provides better accuracy by returning ranked alternatives
            result = r.recognize_google(audio_data, language="en-US", show_all=True)
            
            if not result or "alternative" not in result:
                return "", None

            alternatives = result.get("alternative", [])
            if not alternatives:
                return "", None

            # Return the top-ranked transcript
            transcript = alternatives[0].get("transcript", "").strip()
            return transcript, None

        except sr.UnknownValueError:
            return "", None
        except sr.RequestError as e:
            return None, f"Speech service error: {e}"

    except Exception as e:
        return None, f"Processing error: {str(e)}"


def calculate_wpm(transcript, duration_seconds):
    """Calculate words per minute"""
    if not transcript or duration_seconds == 0:
        return 0
    word_count = len(transcript.split())
    wpm = (word_count / duration_seconds) * 60
    return round(wpm, 2)


def calculate_simple_score(transcript: str, duration_seconds: float, wpm: float) -> int:
    """
    Return a simple 1–5 score for a recording.

    This is intentionally lightweight and heuristic-based so we always
    have a score, even if external AI services are unavailable.
    """
    if not transcript or not transcript.strip() or not duration_seconds:
        return 1

    words = len(transcript.split())
    if words < 5 or duration_seconds < 3:
        return 2

    # Target a comfortable reading pace around ~120 wpm.
    target_wpm = 120.0
    diff = abs((wpm or 0) - target_wpm)

    if diff <= 20:
        return 5
    elif diff <= 40:
        return 4
    elif diff <= 60:
        return 3
    else:
        return 2


import cohere

client = cohere.ClientV2(api_key=COHERE_API_KEY)


def get_ai_feedback(transcript: str, lesson_content: str | None = None) -> str:
    if not transcript or not transcript.strip():
        return "No speech detected in your recording. Please try speaking clearly into the microphone."

    if not COHERE_API_KEY:
        # Fallback if AI service is not configured
        if lesson_content:
            return f"Practice noted for '{lesson_content[:30]}...'. Keep focusing on your pronunciation and pace!"
        return "Recording saved! Continue practicing to improve your English fluency."

    try:
        import cohere

        client = cohere.ClientV2(api_key=COHERE_API_KEY)

        transcript_for_ai = (
            "LANGUAGE LEARNING ANALYSIS REQUEST:\n"
            f'LEARNER TRANSCRIPT: "{transcript}"\n'
        )

        if lesson_content and lesson_content.strip():
            transcript_for_ai += (
                f'TARGET LESSON TEXT: "{lesson_content}"\n'
                "Please compare the LEARNER TRANSCRIPT against the TARGET LESSON TEXT word-for-word."
            )
            system_instruction = (
                "You are an expert, high-standard English language tutor. "
                "CRITICAL: A REFERENCE LESSON TEXT is provided. You must perform a word-for-word comparison. "
                "Be extremely strict. Your feedback must include: "
                "\n1. WRONG WORDS: Identify specific words the learner said incorrectly and provide the correct word from the lesson. "
                "\n2. OMISSIONS: List exactly which phrases or sentences were skipped. "
                "\n3. PRONUNCIATION: Point out phonetic mistakes (e.g., if 'Today' sounded like 'to die'). "
                "\n\nFormat your response as a detailed correction list. "
                "Example: 'You said \"to die\" instead of \"Today\". You also missed the phrase \"have fun together\".' "
                "\n\nIf the transcript is highly inaccurate, tell the learner exactly where they started failing and demand they re-read the specific lines carefully. "
                "Do not be overly polite; be professional, detailed, and corrective."
            )
        else:
            system_instruction = (
                "You are a friendly and encouraging language coach. "
                "The user has provided a general recording without a specific lesson. "
                "Analyse their speech for clarity, flow, and naturalness. "
                "Provide 3-4 specific, actionable sentences of feedback. "
                "Do not mention any 'lesson text' or 'deviations' since there is no reference text. "
                "Focus on what you can hear in their transcript and offer tips for improvement."
            )

        response = client.chat(
            model="command-r-plus-08-2024",
            messages=[
                {
                    "role": "system",
                    "content": system_instruction,
                },
                {"role": "user", "content": transcript_for_ai},
            ],
            max_tokens=300,
        )

        msg = getattr(response, "message", None)
        if msg:
            content = getattr(msg, "content", None)
            if isinstance(content, list):
                texts = [p.text for p in content if getattr(p, "text", None)]
                ai_feedback = " ".join(texts).strip() if texts else None
            elif hasattr(content, "text"):
                ai_feedback = content.text.strip()
            else:
                ai_feedback = str(content).strip()
        else:
            ai_feedback = None

        if not ai_feedback:
            if lesson_content:
                ai_feedback = (
                    "Excellent practice session! I analyzed your speech against the lesson content. "
                    "Keep working on your clarity and rhythm to sound even more natural."
                )
            else:
                ai_feedback = (
                    "Excellent recording! Your speech is clear and well-paced. "
                    "Continue practicing to maintain this natural flow."
                )

        return ai_feedback

    except Exception as e:
        print("Cohere feedback error:", e)
        if lesson_content:
            return (
                "Great effort on this lesson! I was able to record your practice session. "
                "Continue focusing on each word's pronunciation for the best results."
            )
        return (
            "Great recording session! Your audio has been saved successfully. "
            "Keep practicing to further improve your English fluency."
        )


def get_pronunciation_analysis(
    transcript: str, lesson_content: str | None = None
) -> dict | None:
    """
    Ask Cohere to produce structured pronunciation analytics.

    Returns a dict with keys:
        pronunciation_score  – int 0-100
        pos_breakdown        – list of {pos, accuracy, weak_examples}
        weak_words           – list of {word, phonetic, likely_error, phoneme_category}
        phonetic_patterns    – list of {pattern, description, severity, example_words}
    Returns None on failure or if the transcript is too short.
    """
    if not transcript or len(transcript.strip().split()) < 3:
        return None
    if not COHERE_API_KEY:
        return None

    try:
        import json as _json

        client_pron = cohere.ClientV2(api_key=COHERE_API_KEY)

        reference_block = ""
        if lesson_content and lesson_content.strip():
            reference_block = (
                "\n\nREFERENCE TEXT (what the learner was meant to say):\n"
                f'"{lesson_content.strip()[:600]}"\n'
                "Use this to identify specific mismatched or omitted words."
            )

        system_prompt = (
            "You are an expert English phonetics coach and linguist. "
            "Analyse the pronunciation quality of an English language learner "
            "based on their speech-to-text transcript. "
            "Respond with ONLY a valid JSON object — no markdown fences, no extra text."
        )

        user_prompt = (
            "Analyse this learner's spoken English and return a JSON pronunciation report.\n\n"
            f'TRANSCRIPT (what speech-to-text heard):\n"{transcript.strip()[:800]}"\n'
            f"{reference_block}\n\n"
            "Return ONLY this JSON structure (fill every field with realistic values):\n"
            "{\n"
            '  "pronunciation_score": <integer 0-100>,\n'
            '  "pos_breakdown": [\n'
            '    {"pos": "Nouns",        "accuracy": <0-100>, "weak_examples": [<up to 3 words>]},\n'
            '    {"pos": "Verbs",        "accuracy": <0-100>, "weak_examples": [<up to 3 words>]},\n'
            '    {"pos": "Adjectives",   "accuracy": <0-100>, "weak_examples": [<up to 2 words>]},\n'
            '    {"pos": "Adverbs",      "accuracy": <0-100>, "weak_examples": [<up to 2 words>]},\n'
            '    {"pos": "Pronouns",     "accuracy": <0-100>, "weak_examples": [<up to 2 words>]},\n'
            '    {"pos": "Prepositions", "accuracy": <0-100>, "weak_examples": [<up to 2 words>]}\n'
            "  ],\n"
            '  "weak_words": [\n'
            "    {\n"
            '      "word": "<word from transcript>",\n'
            '      "phonetic": "<IPA or simplified respelling>",\n'
            '      "likely_error": "<e.g. th-to-d substitution — max 12 words>",\n'
            '      "phoneme_category": "<one of: th_blend | consonant_cluster | vowel_sound | silent_letter | word_stress | final_consonant | r_sound | l_sound | sh_sound | vowel_reduction | other>"\n'
            "    }\n"
            "  ],\n"
            '  "phonetic_patterns": [\n'
            "    {\n"
            '      "pattern": "<short name e.g. th- blend, short vowels, word stress>",\n'
            '      "description": "<one clear sentence about this weakness>",\n'
            '      "severity": "<low|medium|high>",\n'
            '      "example_words": [<up to 3 words from the transcript>]\n'
            "    }\n"
            "  ]\n"
            "}\n\n"
            "Rules:\n"
            "- Include 1-4 weak_words items and 1-3 phonetic_patterns items.\n"
            "- If transcript looks fluent and clear, give score 80-95 with fewer weak items.\n"
            "- For pos_breakdown, base accuracy on how clearly each word class is typically enunciated.\n"
            "- If transcript is very short (< 5 words), set pronunciation_score to 50 and use minimal arrays."
        )

        response = client_pron.chat(
            model="command-r-plus-08-2024",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            max_tokens=1000,
        )

        msg = getattr(response, "message", None)
        if not msg:
            return None
        content = getattr(msg, "content", None)
        if isinstance(content, list):
            texts = [
                getattr(p, "text", "") for p in content if getattr(p, "text", None)
            ]
            raw = " ".join(texts).strip()
        elif hasattr(content, "text"):
            raw = content.text.strip()
        else:
            raw = str(content).strip()

        # Strip markdown code fences if Cohere wraps the JSON anyway
        if raw.startswith("```"):
            parts = raw.split("```")
            raw = parts[1] if len(parts) > 1 else raw
            if raw.startswith("json"):
                raw = raw[4:]
        raw = raw.strip()

        data = _json.loads(raw)
        if "pronunciation_score" not in data:
            return None
        return data

    except Exception as exc:
        print(f"[LexiStream] Pronunciation analysis error: {exc}")
        return None


def ensure_schema_upgrades():
    """
    Lightweight schema upgrade helper for MySQL.

    Flask-SQLAlchemy's db.create_all() will NOT alter existing tables.
    If the database already exists, we add missing columns here.
    """
    try:
        inspector = inspect(db.engine)
        tables = set(inspector.get_table_names())
        if "user" in tables:
            cols = {c["name"] for c in inspector.get_columns("user")}
            alter_statements = []
            if "is_admin" not in cols:
                alter_statements.append(
                    "ALTER TABLE user ADD COLUMN is_admin INTEGER NOT NULL DEFAULT 0"
                )
            if "display_name" not in cols:
                alter_statements.append(
                    "ALTER TABLE user ADD COLUMN display_name VARCHAR(120)"
                )
            if "bio" not in cols:
                alter_statements.append("ALTER TABLE user ADD COLUMN bio TEXT")
            if "location" not in cols:
                alter_statements.append(
                    "ALTER TABLE user ADD COLUMN location VARCHAR(120)"
                )
            if "website" not in cols:
                alter_statements.append(
                    "ALTER TABLE user ADD COLUMN website VARCHAR(255)"
                )
            if "avatar_url" not in cols:
                alter_statements.append(
                    "ALTER TABLE user ADD COLUMN avatar_url VARCHAR(255)"
                )
            if "role" not in cols:
                alter_statements.append(
                    "ALTER TABLE user ADD COLUMN role VARCHAR(20) NOT NULL DEFAULT 'user'"
                )
            if "is_verified" not in cols:
                # DEFAULT 1 so every pre-existing account (including admin)
                # is treated as already verified and not locked out.
                alter_statements.append(
                    "ALTER TABLE user ADD COLUMN is_verified TINYINT(1) NOT NULL DEFAULT 1"
                )
            if "proficiency_level" not in cols:
                alter_statements.append(
                    "ALTER TABLE user ADD COLUMN proficiency_level VARCHAR(20) NOT NULL DEFAULT 'Beginner'"
                )

            if alter_statements:
                with db.engine.begin() as conn:
                    for stmt in alter_statements:
                        conn.execute(text(stmt))
                print("Database upgraded: user table columns synchronized")

        if "recording" in tables:
            rec_cols = {c["name"] for c in inspector.get_columns("recording")}
            alter_statements = []
            if "ai_feedback" not in rec_cols:
                alter_statements.append(
                    "ALTER TABLE recording ADD COLUMN ai_feedback TEXT"
                )
            if "score" not in rec_cols:
                alter_statements.append(
                    "ALTER TABLE recording ADD COLUMN score INTEGER"
                )
            if "lesson_id" not in rec_cols:
                alter_statements.append(
                    "ALTER TABLE recording ADD COLUMN lesson_id INTEGER"
                )
            if "pronunciation_data" not in rec_cols:
                alter_statements.append(
                    "ALTER TABLE recording ADD COLUMN pronunciation_data TEXT"
                )
            if "is_deleted" not in rec_cols:
                alter_statements.append(
                    "ALTER TABLE recording ADD COLUMN is_deleted TINYINT(1) NOT NULL DEFAULT 0"
                )
            if alter_statements:
                with db.engine.begin() as conn:
                    for stmt in alter_statements:
                        conn.execute(text(stmt))
                print("Database upgraded: recording table columns synchronized")

        if "lesson" in tables:
            lesson_cols = {c["name"] for c in inspector.get_columns("lesson")}
            alter_statements = []
            if "category" not in lesson_cols:
                alter_statements.append(
                    "ALTER TABLE lesson ADD COLUMN category VARCHAR(100) NOT NULL DEFAULT 'General'"
                )
            if alter_statements:
                with db.engine.begin() as conn:
                    for stmt in alter_statements:
                        conn.execute(text(stmt))
                print("Database upgraded: lesson table columns synchronized")
    except Exception as e:
        # Don't crash the app if inspection fails; print a helpful message.
        print(f"Warning: schema upgrade check failed: {e}")


def init_database():
    """Initialize database and create sample data"""
    db.create_all()
    ensure_schema_upgrades()

    # Create admin user if it doesn't exist
    admin = User.query.filter_by(username="admin").first()
    if not admin:
        admin = User(
            username="admin",
            email="admin@lexistream.com",
            password_hash=generate_password_hash("admin123"),
            is_admin=True,
            role="admin",
            is_verified=True,
        )
        db.session.add(admin)
        db.session.commit()
        print("Admin user created!")

    # Create sample lessons
    if Lesson.query.count() == 0:
        sample_lessons = [
            # Easy Lessons
            Lesson(
                title="The Cat and the Hat",
                content="The cat sat on the mat. The hat was red. The cat wore the hat.",
                difficulty="Easy",
            ),
            Lesson(
                title="A Day at the Park",
                content="Today is a sunny day. We go to the park. We play on the swings. We have fun together.",
                difficulty="Easy",
            ),
            Lesson(
                title="My Pet Dog",
                content="I have a dog. His name is Max. Max likes to play. We run in the yard. Max is happy.",
                difficulty="Easy",
            ),
            Lesson(
                title="The Red Ball",
                content="I see a red ball. The ball is big. I can throw the ball. The ball bounces high. I catch the ball.",
                difficulty="Easy",
            ),
            Lesson(
                title="In the Garden",
                content="The garden has flowers. Flowers are pretty. Bees like flowers. I water the flowers. The garden smells nice.",
                difficulty="Easy",
            ),
            Lesson(
                title="Breakfast Time",
                content="I eat breakfast. I have eggs and toast. The eggs are hot. I drink orange juice. Breakfast is good.",
                difficulty="Easy",
            ),
            Lesson(
                title="Going to School",
                content="I go to school. School is fun. I learn new things. I see my friends. School makes me smart.",
                difficulty="Easy",
            ),
            Lesson(
                title="The Rainbow",
                content="After rain comes a rainbow. The rainbow has many colors. Red, orange, yellow, green, blue. The rainbow is beautiful.",
                difficulty="Easy",
            ),
            Lesson(
                title="My Family",
                content="I love my family. Mom and Dad are kind. My sister is nice. We eat dinner together. Family is important.",
                difficulty="Easy",
            ),
            Lesson(
                title="Playing Outside",
                content="I play outside. The sun is bright. I ride my bike. I jump and run. Playing is fun.",
                difficulty="Easy",
            ),
            # Medium Lessons
            Lesson(
                title="The Library Adventure",
                content="Sarah visited the local library every Saturday morning. She loved exploring the shelves filled with books from different genres. Her favorite section was the mystery novels, where she could spend hours reading about detectives solving complex cases.",
                difficulty="Medium",
            ),
            Lesson(
                title="A Rainy Day Story",
                content="When the rain started pouring, Emma decided to stay indoors and bake cookies with her grandmother. They mixed flour, sugar, and chocolate chips together. The warm cookies filled the house with a delicious aroma that made everyone smile.",
                difficulty="Medium",
            ),
            Lesson(
                title="The School Project",
                content="Marcus worked diligently on his science project about the solar system. He created colorful models of planets using paper and paint. His teacher was impressed by his creativity and attention to detail.",
                difficulty="Medium",
            ),
            Lesson(
                title="Weekend Adventure",
                content="Last weekend, my friends and I decided to explore the hiking trail near our town. We packed sandwiches, water bottles, and a camera. The trail was challenging but the view from the top was absolutely breathtaking.",
                difficulty="Medium",
            ),
            Lesson(
                title="Learning to Cook",
                content="Cooking has become one of my favorite hobbies. I started by following simple recipes from cookbooks. Now I can prepare delicious meals for my family. The kitchen has become my creative space.",
                difficulty="Medium",
            ),
            Lesson(
                title="The Art Museum",
                content="During our field trip to the art museum, we saw paintings from different time periods. Each artwork told a unique story. Our guide explained the techniques artists used to create these masterpieces.",
                difficulty="Medium",
            ),
            Lesson(
                title="Volunteer Work",
                content="Every month, I volunteer at the local animal shelter. I help feed the animals and clean their cages. The experience has taught me responsibility and compassion for living creatures.",
                difficulty="Medium",
            ),
            Lesson(
                title="The Science Fair",
                content="Students from different schools gathered to showcase their science experiments. There were projects about plants, electricity, and even space. The fair encouraged young minds to explore and discover.",
                difficulty="Medium",
            ),
            Lesson(
                title="A Day at the Beach",
                content="The beach was crowded with families enjoying the sunny weather. Children built sandcastles while adults relaxed under colorful umbrellas. The sound of waves created a peaceful atmosphere.",
                difficulty="Medium",
            ),
            Lesson(
                title="The Book Club",
                content="Our book club meets every Tuesday evening to discuss the latest novel we've read. We share our thoughts and opinions about the characters and plot. These discussions help us understand different perspectives.",
                difficulty="Medium",
            ),
            # Hard Lessons
            Lesson(
                title="The Scientific Method",
                content="The scientific method is a systematic approach to understanding natural phenomena. Researchers begin by observing a problem, formulating a hypothesis, conducting experiments, analyzing results, and drawing conclusions. This rigorous process ensures that scientific knowledge is reliable and reproducible.",
                difficulty="Hard",
            ),
            Lesson(
                title="Climate Change Impact",
                content="Climate change represents one of the most pressing challenges of our time. Rising global temperatures, caused primarily by greenhouse gas emissions, lead to melting ice caps, rising sea levels, and extreme weather patterns. Addressing this issue requires international cooperation and sustainable practices.",
                difficulty="Hard",
            ),
            Lesson(
                title="Artificial Intelligence Revolution",
                content="Artificial intelligence has transformed numerous industries, from healthcare to transportation. Machine learning algorithms can process vast amounts of data, identify patterns, and make predictions with remarkable accuracy. However, this technological advancement raises important ethical questions about privacy, employment, and decision-making autonomy.",
                difficulty="Hard",
            ),
            Lesson(
                title="Economic Globalization",
                content="Economic globalization has created interconnected markets where goods, services, and capital flow across borders with unprecedented ease. While this integration has lifted millions out of poverty and fostered innovation, it has also created economic disparities and cultural homogenization that challenge traditional values and local economies.",
                difficulty="Hard",
            ),
            Lesson(
                title="Renewable Energy Transition",
                content="The transition to renewable energy sources represents a fundamental shift in how humanity generates power. Solar and wind technologies have become increasingly cost-effective, challenging the dominance of fossil fuels. This transformation requires substantial infrastructure investment, policy support, and public acceptance to achieve sustainable energy independence.",
                difficulty="Hard",
            ),
            Lesson(
                title="The Digital Age",
                content="The digital age has revolutionized communication, education, and commerce. Social media platforms connect billions of people worldwide, while e-commerce has transformed retail. However, this digital transformation also presents challenges including cybersecurity threats, information overload, and the digital divide between those with and without access to technology.",
                difficulty="Hard",
            ),
            Lesson(
                title="Biodiversity Conservation",
                content="Biodiversity conservation is essential for maintaining ecosystem stability and human survival. Habitat destruction, pollution, and climate change threaten countless species. Conservation efforts require coordinated action between governments, organizations, and communities to protect endangered species and preserve natural habitats for future generations.",
                difficulty="Hard",
            ),
            Lesson(
                title="Space Exploration",
                content="Space exploration has expanded humanity's understanding of the universe and our place within it. Missions to Mars, asteroid mining, and the search for exoplanets represent ambitious endeavors that push technological boundaries. These ventures inspire scientific curiosity while raising questions about resource allocation and international cooperation.",
                difficulty="Hard",
            ),
            Lesson(
                title="Quantum Computing",
                content="Quantum computing harnesses the principles of quantum mechanics to process information in fundamentally different ways than classical computers. Quantum bits, or qubits, can exist in multiple states simultaneously, potentially solving complex problems exponentially faster. This emerging technology promises breakthroughs in cryptography, drug discovery, and optimization problems.",
                difficulty="Hard",
            ),
            Lesson(
                title="Social Media Influence",
                content="Social media platforms have become powerful tools for information dissemination and social connection. They enable rapid communication and community building across geographical boundaries. However, these platforms also facilitate the spread of misinformation, create echo chambers, and raise concerns about mental health and privacy in the digital age.",
                difficulty="Hard",
            ),
        ]
        for lesson in sample_lessons:
            db.session.add(lesson)
        db.session.commit()
        print("Sample lessons created!")


# ─────────────────────────────────────────────────────────────────────────────
# Recording limits
# ─────────────────────────────────────────────────────────────────────────────

MAX_RECORDING_SECONDS = 120  # 2 minutes — hard cap per recording

# ─────────────────────────────────────────────────────────────────────────────
# OTP helpers
# ─────────────────────────────────────────────────────────────────────────────


def generate_otp():
    """Return a random 6-digit numeric string."""
    return "".join(random.choices(string.digits, k=6))


def _mask_email(email: str) -> str:
    """Return e.g. 'jo***@gmail.com' so we don't expose the full address."""
    local, domain = email.split("@", 1)
    visible = min(2, len(local))
    return local[:visible] + "*" * max(1, len(local) - visible) + "@" + domain


def send_otp_email(
    user_email: str, user_name: str, otp_code: str, purpose: str
) -> bool:
    """
    Send an OTP e-mail.  Returns True on success.

    If MAIL_USERNAME is not configured (dev / local testing) the code is
    printed to the console instead so the flow still works without SMTP.
    """
    if not app.config.get("MAIL_USERNAME"):
        # ── Dev / no-SMTP fallback ────────────────────────────────────────
        print("\n" + "=" * 55)
        print(f"  [DEV] OTP for {user_email}  ({purpose}):  {otp_code}")
        print("=" * 55 + "\n")
        return True

    try:
        label = "Login Verification" if purpose == "login" else "Email Verification"
        action = (
            "complete your sign-in"
            if purpose == "login"
            else "verify your e-mail and activate your account"
        )

        html_body = f"""
        <div style="font-family:Arial,sans-serif;max-width:600px;margin:0 auto;padding:20px;">
          <div style="text-align:center;margin-bottom:24px;">
            <h1 style="color:#2d6a4f;font-size:26px;margin:0;">&#127891; Lexi-Stream</h1>
            <p style="color:#888;font-size:13px;margin:4px 0 0;">English Language Learning Platform</p>
          </div>
          <div style="background:#f4f7f4;border-radius:12px;padding:32px;text-align:center;">
            <h2 style="color:#1b4332;margin-top:0;">{label}</h2>
            <p style="color:#444;font-size:15px;">Hello <strong>{user_name}</strong>,</p>
            <p style="color:#444;font-size:15px;">Use the code below to {action}:</p>
            <div style="display:inline-block;background:#2d6a4f;color:#fff;
                        font-size:38px;font-weight:700;letter-spacing:14px;
                        padding:18px 36px;border-radius:10px;margin:20px 0;">
              {otp_code}
            </div>
            <p style="color:#888;font-size:13px;margin-top:8px;">
              &#9203; This code expires in <strong>10 minutes</strong>.
            </p>
            <p style="color:#bbb;font-size:12px;">
              If you did not request this, please ignore this e-mail.
            </p>
          </div>
          <p style="color:#ccc;font-size:11px;text-align:center;margin-top:20px;">
            &copy; Lexi-Stream &mdash; All rights reserved.
          </p>
        </div>
        """

        msg = Message(
            subject=f"[Lexi-Stream] Your {label} Code",
            recipients=[user_email],
            html=html_body,
        )
        mail.send(msg)
        return True
    except Exception as exc:
        print(f"[EMAIL ERROR] Could not send OTP to {user_email}: {exc}")
        return False


def _create_and_send_otp(user, purpose: str) -> bool:
    """
    Invalidate any active OTPs for this user+purpose, create a new one,
    persist it, and e-mail (or console-print) the code.
    Returns True if the e-mail was sent successfully.
    """
    # Invalidate old codes
    OTPVerification.query.filter_by(
        user_id=user.id, purpose=purpose, is_used=False
    ).update({"is_used": True})
    db.session.commit()

    otp_code = generate_otp()
    record = OTPVerification(
        user_id=user.id,
        otp_code=otp_code,
        purpose=purpose,
        expires_at=datetime.utcnow() + timedelta(minutes=10),
    )
    db.session.add(record)
    db.session.commit()

    return send_otp_email(user.email, user.username, otp_code, purpose)


# Routes
@app.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        proficiency = request.form.get("proficiency", "Beginner")

        # Validation
        errors = []

        # Username validation: 7-15 characters
        if len(username) < 7:
            errors.append("Username must be at least 7 characters long")
        elif len(username) > 15:
            errors.append("Username must be no more than 15 characters long")

        # Email validation: minimum 8 characters (e.g., a@b.co = 6, so 8 is reasonable)
        if len(email) < 8:
            errors.append("Email must be at least 8 characters long")
        elif "@" not in email or "." not in email:
            errors.append("Please enter a valid email address")

        # Password validation: minimum 7 characters
        if len(password) < 7:
            errors.append("Password must be at least 7 characters long")

        if errors:
            for error in errors:
                flash(error)
            return redirect(url_for("register"))

        # Check if username exists
        if User.query.filter_by(username=username).first():
            flash("Username already exists")
            return redirect(url_for("register"))

        # Check if email exists
        if User.query.filter_by(email=email).first():
            flash("Email already registered")
            return redirect(url_for("register"))

        user = User(
            username=username,
            email=email,
            password_hash=generate_password_hash(password),
            role="user",
            proficiency_level=proficiency,
            is_admin=False,
            is_verified=False,  # Must verify e-mail before first login
        )
        db.session.add(user)
        db.session.commit()

        # Create default goal
        goal = Goal(user_id=user.id, daily_minutes=15)
        db.session.add(goal)
        db.session.commit()

        # Generate OTP and send to user's e-mail
        email_sent = _create_and_send_otp(user, "registration")

        session["otp_user_id"] = user.id
        session["otp_purpose"] = "registration"

        if email_sent:
            flash(
                f"A 6-digit verification code has been sent to {_mask_email(email)}. "
                "Please enter it below to activate your account."
            )
        else:
            flash(
                "Account created but we could not send the verification e-mail. "
                "Please use the Resend button or contact support."
            )
        return redirect(url_for("verify_otp"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = User.query.filter_by(email=email).first()

        if user and check_password_hash(user.password_hash, password):
            # ── Bypass verification for admins ──────────────────────────
            if user.role == "admin" or user.is_admin:
                login_user(user)
                flash(f"Welcome back, {user.username}!")
                return redirect(url_for("dashboard"))

            # ── Account not yet e-mail verified ──────────────────────────
            if not user.is_verified:
                email_sent = _create_and_send_otp(user, "registration")
                session["otp_user_id"] = user.id
                session["otp_purpose"] = "registration"
                if email_sent:
                    flash(
                        "Your account is not yet verified. "
                        f"A new code has been sent to {_mask_email(user.email)}."
                    )
                else:
                    flash(
                        "Your account is not yet verified and we could not send "
                        "a code. Please use the Resend button."
                    )
                return redirect(url_for("verify_otp"))

            # ── Correct password → send 2FA OTP ──────────────────────────
            email_sent = _create_and_send_otp(user, "login")
            session["otp_user_id"] = user.id
            session["otp_purpose"] = "login"

            if email_sent:
                flash(
                    f"A login verification code has been sent to "
                    f"{_mask_email(user.email)}. Please enter it below."
                )
            else:
                flash(
                    "Could not send the login code. "
                    "Please use the Resend button or check your e-mail settings."
                )
            return redirect(url_for("verify_otp"))
        else:
            flash("Invalid username or password.")

    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("index"))


# ─────────────────────────────────────────────────────────────────────────────
# OTP verification routes
# ─────────────────────────────────────────────────────────────────────────────


@app.route("/verify", methods=["GET", "POST"])
def verify_otp():
    """Handle OTP entry for both registration (email activation) and login (2FA)."""
    user_id = session.get("otp_user_id")
    purpose = session.get("otp_purpose", "registration")

    # Guard: no pending verification in session
    if not user_id:
        flash("No pending verification found. Please register or log in again.")
        return redirect(url_for("login"))

    user = User.query.get(user_id)
    if not user:
        session.pop("otp_user_id", None)
        session.pop("otp_purpose", None)
        flash("User not found. Please try again.")
        return redirect(url_for("register"))

    if request.method == "POST":
        entered = request.form.get("otp", "").strip().replace(" ", "")

        # Fetch the most recent active OTP for this user+purpose
        record = (
            OTPVerification.query.filter_by(
                user_id=user_id, purpose=purpose, is_used=False
            )
            .order_by(OTPVerification.created_at.desc())
            .first()
        )

        if not record:
            flash("No active verification code found. Please request a new one.")
            return redirect(url_for("verify_otp"))

        # Expired?
        if datetime.utcnow() > record.expires_at:
            record.is_used = True
            db.session.commit()
            flash("Your code has expired. Please request a new one.")
            return redirect(url_for("verify_otp"))

        # Too many wrong attempts?
        if record.attempts >= 3:
            record.is_used = True
            db.session.commit()
            flash("Too many incorrect attempts. Please request a new code.")
            return redirect(url_for("verify_otp"))

        # Wrong code?
        if entered != record.otp_code:
            record.attempts += 1
            db.session.commit()
            remaining = 3 - record.attempts
            flash(f"Incorrect code. {remaining} attempt(s) remaining.")
            return redirect(url_for("verify_otp"))

        # ── Code is correct ──────────────────────────────────────────────
        record.is_used = True
        db.session.commit()

        # Clear OTP session keys
        session.pop("otp_user_id", None)
        session.pop("otp_purpose", None)

        if purpose == "registration":
            user.is_verified = True
            db.session.commit()
            flash("Email verified! Your account is now active. Please log in.")
            return redirect(url_for("login"))

        if purpose == "login":
            login_user(user)
            flash(f"Welcome back, {user.username}!")
            return redirect(url_for("dashboard"))

        # Fallback (should not happen)
        flash("Verification complete.")
        return redirect(url_for("index"))

    # GET – render the verification page
    masked = _mask_email(user.email)
    return render_template(
        "verify_otp.html",
        masked_email=masked,
        purpose=purpose,
        user=user,
    )


@app.route("/resend-otp", methods=["POST"])
def resend_otp():
    """Re-generate and re-send an OTP for the user currently in the session."""
    user_id = session.get("otp_user_id")
    purpose = session.get("otp_purpose", "registration")

    if not user_id:
        flash("Session expired. Please register or log in again.")
        return redirect(url_for("login"))

    user = User.query.get(user_id)
    if not user:
        flash("User not found. Please try again.")
        return redirect(url_for("register"))

    email_sent = _create_and_send_otp(user, purpose)

    if email_sent:
        flash(f"A new code has been sent to {_mask_email(user.email)}.")
    else:
        flash("Could not send e-mail. Please check your SMTP settings.")

    return redirect(url_for("verify_otp"))


@app.route("/dashboard")
@login_required
def dashboard():
    # If admin and they didn't explicitly ask for user dashboard, redirect
    if not request.args.get("view") == "user":
        if current_user.is_admin or getattr(current_user, "role", "user") == "admin":
            return redirect(url_for("admin_dashboard"))

    # Get recent progress data
    progress_data = (
        Progress.query.filter_by(user_id=current_user.id)
        .order_by(Progress.date.desc())
        .limit(30)
        .all()
    )

    # Get goal info
    goal = Goal.query.filter_by(user_id=current_user.id).first()
    if not goal:
        goal = Goal(user_id=current_user.id, daily_minutes=15)
        db.session.add(goal)
        db.session.commit()

    # Calculate today's minutes
    today = datetime.utcnow().date()
    today_recordings = (
        Recording.query.filter_by(user_id=current_user.id, is_deleted=False)
        .filter(db.func.date(Recording.created_at) == today)
        .all()
    )
    today_minutes = sum(r.duration_seconds for r in today_recordings) / 60

    return render_template(
        "dashboard.html",
        progress_data=progress_data,
        goal=goal,
        today_minutes=round(today_minutes, 2),
    )


@app.route("/record", methods=["GET", "POST"])
@login_required
def record():
    if request.method == "POST":
        if "audio" not in request.files:
            flash("No audio file provided")
            return redirect(url_for("record"))

        file = request.files["audio"]
        if file.filename == "":
            flash("No file selected")
            return redirect(url_for("record"))

        if file and allowed_file(file.filename):
            # IMPORTANT: keep extension consistent with what browser sends
            filename = secure_filename(
                f"{current_user.id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.webm"
            )

            filepath = os.path.join(app.config["UPLOAD_FOLDER"], "recordings", filename)
            file.save(filepath)

            duration = request.form.get("duration", 0, type=float)

            # ── Server-side hard cap ──────────────────────────────────────
            # Add a small buffer (+3 s) to absorb minor browser/network lag.
            if duration > MAX_RECORDING_SECONDS + 3:
                # Remove the already-saved file so we don't accumulate junk
                try:
                    os.remove(filepath)
                except OSError:
                    pass
                mins = MAX_RECORDING_SECONDS // 60
                secs = MAX_RECORDING_SECONDS % 60
                flash(
                    f"Recording rejected: it is longer than the "
                    f"{mins}:{secs:02d} maximum allowed duration. "
                    "Please record again and stay within the time limit."
                )
                return redirect(url_for("record"))

            lesson_id = request.form.get("lesson_id", type=int)
            live_transcript = request.form.get("transcript", "").strip()

            # We always prefer the live transcript for consistency if it was captured.
            # We still run transcribe_audio to get accuracy for analytics, but 
            # for the main display, we keep what the user saw.
            transcript = live_transcript
            
            try:
                # We still process audio to ensure we have a valid recording and 
                # potentially better text for back-end analysis if live failed.
                final_transcript, error = transcribe_audio(filepath)
                if not transcript and final_transcript:
                    transcript = final_transcript
            except Exception as e:
                print("Transcription failed:", e)

            wpm = calculate_wpm(transcript, duration) if transcript else 0

            # SAVE RECORDING FIRST
            recording = Recording(
                user_id=current_user.id,
                filename=filename,
                transcript=transcript or "",
                lesson_id=lesson_id,
                words_per_minute=wpm,
                duration_seconds=duration,
                score=calculate_simple_score(transcript or "", duration, wpm),
            )
            db.session.add(recording)
            db.session.flush()  # ← THIS LINE FIXES THE DB ISSUE

            # NOW recording.id EXISTS
            progress = Progress(
                user_id=current_user.id, recording_id=recording.id, words_per_minute=wpm
            )
            db.session.add(progress)

            # Update goal streak
            goal = Goal.query.filter_by(user_id=current_user.id).first()
            if goal:
                today = datetime.utcnow().date()
                if goal.last_activity_date:
                    yesterday = today - timedelta(days=1)
                    if goal.last_activity_date == yesterday:
                        goal.current_streak += 1
                    elif goal.last_activity_date != today:
                        goal.current_streak = 1
                else:
                    goal.current_streak = 1
                goal.last_activity_date = today

            db.session.commit()

            # Fetch AI feedback from transcript and save
            if transcript and transcript.strip():
                lesson_content = (
                    recording.lesson.content if recording.lesson else None
                )
                ai_feedback = get_ai_feedback(transcript, lesson_content)
                if ai_feedback:
                    recording.ai_feedback = ai_feedback
                else:
                    # Fallback feedback if AI did not return anything
                    recording.ai_feedback = (
                        "No AI feedback could be generated for this recording. "
                        "Make sure your audio is clear and long enough (at least a few words)."
                    )
                db.session.commit()
            else:
                # Fallback feedback if transcript is empty
                recording.ai_feedback = (
                    "No transcript available, so no AI feedback could be generated. "
                    "Try speaking more clearly or for longer."
                )
                db.session.commit()

            # ── Pronunciation analytics ───────────────────────────────────
            if transcript and transcript.strip():
                try:
                    lesson_content = (
                        recording.lesson.content if recording.lesson else None
                    )
                    pron_data = get_pronunciation_analysis(transcript, lesson_content)
                    if pron_data:
                        recording.pronunciation_data = json.dumps(pron_data)
                        db.session.commit()
                except Exception as _pron_exc:
                    print(
                        f"[LexiStream] Could not save pronunciation data: {_pron_exc}"
                    )

            flash("Recording saved successfully!")
            return redirect(url_for("recording_result", recording_id=recording.id))

    # If a lesson_id is provided, fetch the lesson so the user
    # can see the text they chose to practice while recording.
    lesson_id = request.args.get("lesson_id", type=int)
    selected_lesson = None
    if lesson_id:
        selected_lesson = Lesson.query.get(lesson_id)

    return render_template(
        "record.html",
        selected_lesson=selected_lesson,
        max_seconds=MAX_RECORDING_SECONDS,
    )


@app.route("/transcribe_chunk", methods=["POST"])
@login_required
def transcribe_chunk():
    """
    Real-time transcription endpoint for the live-transcription panel.

    The browser POSTs a growing WebM blob (all audio chunks recorded so far)
    every few seconds.  We transcribe it with the existing transcribe_audio()
    helper and return the full transcript seen so far as JSON.
    """
    import tempfile

    audio_file = request.files.get("audio")
    if not audio_file:
        return jsonify({"error": "No audio data received"}), 400

    # Persist the blob to a temp file so pydub / speech_recognition can read it
    try:
        suffix = ".webm"
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            audio_file.save(tmp.name)
            tmp_path = tmp.name
    except Exception as exc:
        return jsonify({"error": f"Could not save audio: {exc}"}), 500

    try:
        # Use fast_mode=True for live chunks to reduce latency
        transcript, error = transcribe_audio(tmp_path, fast_mode=True)
    except Exception as exc:
        transcript, error = None, str(exc)
    finally:
        try:
            os.remove(tmp_path)
        except OSError:
            pass

    if error:
        # Surface non-fatal errors so the JS can show a status hint
        return jsonify({"transcript": "", "warning": error}), 200

    return jsonify({"transcript": transcript or ""}), 200


@app.route("/recordings")
@login_required
def recordings():
    recordings_list = (
        Recording.query.filter_by(user_id=current_user.id, is_deleted=False)
        .order_by(Recording.created_at.desc())
        .all()
    )
    return render_template("recordings.html", recordings=recordings_list)


@app.route("/recording/<int:recording_id>/result")
@login_required
def recording_result(recording_id):
    """Show what the user said (transcript) and AI feedback after saving a recording."""
    recording = Recording.query.get_or_404(recording_id)
    if recording.user_id != current_user.id:
        flash("You can only view your own recordings.")
        return redirect(url_for("recordings"))

    pronunciation_data = None
    if recording.pronunciation_data:
        try:
            pronunciation_data = json.loads(recording.pronunciation_data)
        except Exception:
            pronunciation_data = None

    return render_template(
        "recording_result.html",
        recording=recording,
        pronunciation_data=pronunciation_data,
    )


@app.route("/lessons")
@login_required
def lessons():
    difficulty = request.args.get("difficulty", "all")
    query = Lesson.query
    if difficulty != "all":
        query = query.filter_by(difficulty=difficulty)
    lessons_list = query.order_by(Lesson.difficulty, Lesson.title).all()
    return render_template(
        "lessons.html", lessons=lessons_list, current_difficulty=difficulty
    )


@app.route("/progress")
@login_required
def progress():
    progress_data = (
        Progress.query.filter_by(user_id=current_user.id)
        .order_by(Progress.date.asc())
        .all()
    )

    chart_data = {
        "dates": [p.date.strftime("%Y-%m-%d") for p in progress_data],
        "wpm": [p.words_per_minute for p in progress_data],
    }

    return render_template("progress.html", chart_data=chart_data)


@app.route("/reviews")
@login_required
def reviews():
    # Get all public recordings (for now, all recordings)
    all_recordings = (
        Recording.query.filter_by(is_deleted=False)
        .order_by(Recording.created_at.desc())
        .limit(50)
        .all()
    )
    my_reviews = Review.query.filter_by(reviewer_id=current_user.id).all()
    return render_template(
        "reviews.html", recordings=all_recordings, my_reviews=my_reviews
    )


@app.route("/review/<int:recording_id>", methods=["GET", "POST"])
@login_required
def review_recording(recording_id):
    recording = Recording.query.get_or_404(recording_id)

    if request.method == "POST":
        feedback = request.form.get("feedback")
        if feedback:
            review = Review(
                recording_id=recording_id,
                reviewer_id=current_user.id,
                feedback_text=feedback,
            )
            db.session.add(review)
            db.session.commit()
            flash("Review submitted successfully!")
            return redirect(url_for("reviews"))

    existing_reviews = Review.query.filter_by(recording_id=recording_id).all()
    return render_template(
        "review_detail.html", recording=recording, reviews=existing_reviews
    )


@app.route("/vocabulary")
@login_required
def vocabulary():
    words = (
        Vocabulary.query.filter_by(user_id=current_user.id)
        .order_by(Vocabulary.created_at.desc())
        .all()
    )
    return render_template("vocabulary.html", words=words)


@app.route("/dictionary")
@login_required
def dictionary():
    word = request.args.get("word", "").strip()
    result = None
    error = None

    if word:
        import requests

        try:
            response = requests.get(
                f"https://api.dictionaryapi.dev/api/v2/entries/en/{word}"
            )
            if response.status_code == 200:
                # The API returns a list, take the first entry
                result = response.json()[0]
            elif response.status_code == 404:
                error = f"Word '{word}' not found."
            else:
                error = "An error occurred while fetching the definition."
        except Exception as e:
            error = f"Error: {str(e)}"

    return render_template("dictionary.html", word=word, result=result, error=error)


@app.route("/grammar", methods=["GET", "POST"])
@login_required
def grammar_checker():
    text_to_check = request.form.get("text", "").strip()
    format_type = request.form.get("format", "standard").lower()
    result = None
    error = None

    if request.method == "POST" and text_to_check:
        try:
            prompt = (
                f"Act as an expert English teacher. Check the following text for grammar, punctuation, and spelling errors. "
                f"Provide the corrected version and then provide a rephrased version in a '{format_type}' tone/style. "
                f"Formats available: standard, fluent, academic, formal, simple, shorten, expand.\n\n"
                f'Input Text: "{text_to_check}"\n'
                f"Selected Format: {format_type}\n\n"
                "Respond strictly in the following JSON format:\n"
                "{\n"
                '  "original": "original text",\n'
                '  "corrected": "corrected version with fixed grammar/spelling",\n'
                '  "rephrased": "rephrased version in the requested format",\n'
                '  "explanation": "briefly explain what was corrected (max 2 sentences)"\n'
                "}"
            )

            response = client.chat(
                model="command-r-plus-08-2024",
                messages=[
                    {
                        "role": "system",
                        "content": "You are a precise grammar checker and writing assistant. Always return valid JSON.",
                    },
                    {"role": "user", "content": prompt},
                ],
                response_format={"type": "json_object"},
            )

            msg = getattr(response, "message", None)
            if msg:
                content = getattr(msg, "content", None)
                if isinstance(content, list):
                    texts = [p.text for p in content if getattr(p, "text", None)]
                    json_str = " ".join(texts).strip()
                elif hasattr(content, "text"):
                    json_str = content.text.strip()
                else:
                    json_str = str(content).strip()

                result = json.loads(json_str)
            else:
                error = "Could not generate a response. Please try again."

        except Exception as e:
            print("Cohere grammar error:", e)
            error = f"An error occurred: {str(e)}"

    return render_template(
        "grammar.html",
        text=text_to_check,
        format_type=format_type,
        result=result,
        error=error,
    )


@app.route("/uploads/<path:filename>")
def uploaded_file(filename):
    """Serve uploaded files (avatars, recordings, etc.) — Windows-safe.

    split the path so send_from_directory always receives a plain filename
    with no subdirectory component, avoiding cross-platform path-separator
    issues on Windows where mixed '/' and '\\' can cause 404s.
    """
    # Normalise separators, drop empty / traversal parts
    parts = [p for p in filename.replace("\\", "/").split("/") if p and p != ".."]
    if not parts:
        abort(404)

    upload_root = os.path.join(app.root_path, app.config["UPLOAD_FOLDER"])

    # Security: ensure the resolved path stays inside the upload folder
    target = os.path.realpath(os.path.join(upload_root, *parts))
    safe_root = os.path.realpath(upload_root)
    if not target.startswith(safe_root + os.sep) and target != safe_root:
        abort(403)

    directory = (
        os.path.join(upload_root, *parts[:-1]) if len(parts) > 1 else upload_root
    )
    return send_from_directory(directory, parts[-1])


@app.route("/vocabulary/add", methods=["POST"])
@login_required
def add_vocabulary():
    word = request.form.get("word")
    phonetic = request.form.get("phonetic", "")
    definition = request.form.get("definition", "")
    notes = request.form.get("notes", "")

    if word:
        vocab = Vocabulary(
            user_id=current_user.id,
            word=word,
            phonetic=phonetic,
            definition=definition,
            notes=notes,
        )
        db.session.add(vocab)
        db.session.commit()
        flash("Word added to vocabulary bank!")

    return redirect(url_for("vocabulary"))


@app.route("/vocabulary/delete/<int:vocab_id>")
@login_required
def delete_vocabulary(vocab_id):
    vocab = Vocabulary.query.get_or_404(vocab_id)
    if vocab.user_id == current_user.id:
        db.session.delete(vocab)
        db.session.commit()
        flash("Word removed from vocabulary bank")
    return redirect(url_for("vocabulary"))


@app.route("/goals", methods=["GET", "POST"])
@login_required
def goals():
    goal = Goal.query.filter_by(user_id=current_user.id).first()

    if request.method == "POST":
        daily_minutes = request.form.get("daily_minutes", type=int)
        if daily_minutes and daily_minutes > 0:
            if goal:
                goal.daily_minutes = daily_minutes
            else:
                goal = Goal(user_id=current_user.id, daily_minutes=daily_minutes)
                db.session.add(goal)
            db.session.commit()
            flash("Goal updated successfully!")
            return redirect(url_for("goals"))

    if not goal:
        goal = Goal(user_id=current_user.id, daily_minutes=15)
        db.session.add(goal)
        db.session.commit()

    # Calculate today's progress
    today = datetime.utcnow().date()
    today_recordings = (
        Recording.query.filter_by(user_id=current_user.id, is_deleted=False)
        .filter(db.func.date(Recording.created_at) == today)
        .all()
    )
    today_minutes = sum(r.duration_seconds for r in today_recordings) / 60

    return render_template(
        "goals.html", goal=goal, today_minutes=round(today_minutes, 2)
    )


@app.route("/profile")
@login_required
def profile():
    return render_template("profile.html", user=current_user)


@app.route("/profile/edit", methods=["GET", "POST"])
@login_required
def edit_profile():
    if request.method == "POST":
        display_name = request.form.get("display_name", "").strip()
        bio = request.form.get("bio", "").strip()
        location = request.form.get("location", "").strip()
        remove_avatar = request.form.get("remove_avatar", "0").strip()
        avatar_file = request.files.get("avatar_file")

        # ── Validation ────────────────────────────────────────────
        errors = []
        if len(display_name) > 120:
            errors.append("Display name is too long (max 120 characters).")
        if len(bio) > 500:
            errors.append("Bio is too long (max 500 characters).")
        if len(location) > 120:
            errors.append("Location is too long (max 120 characters).")

        if errors:
            for msg in errors:
                flash(msg, "error")
            return redirect(url_for("edit_profile"))

        # ── Avatar handling ────────────────────────────────────────
        # Start with the user's current avatar URL (no change by default)
        new_avatar_url = current_user.avatar_url

        def _delete_old_avatar():
            """Remove the previously uploaded avatar file from disk (best-effort)."""
            if (
                current_user.avatar_url
                and "/uploads/avatars/" in current_user.avatar_url
            ):
                rel = current_user.avatar_url.split("/uploads/")[-1]
                full_path = os.path.join(
                    app.root_path, app.config["UPLOAD_FOLDER"], rel
                )
                if os.path.isfile(full_path):
                    try:
                        os.remove(full_path)
                    except OSError:
                        pass

        if avatar_file and avatar_file.filename:
            # New file uploaded — validate extension
            _, ext = os.path.splitext(avatar_file.filename)
            ext = ext.lower()
            if ext not in {".png", ".jpg", ".jpeg", ".gif", ".webp"}:
                flash(
                    "Unsupported image type. Please upload PNG, JPG, GIF, or WEBP.",
                    "error",
                )
                return redirect(url_for("edit_profile"))

            # Save new file, removing the old one first
            _delete_old_avatar()
            avatars_folder = os.path.join(
                app.root_path, app.config["UPLOAD_FOLDER"], "avatars"
            )
            os.makedirs(avatars_folder, exist_ok=True)
            safe_name = (
                f"avatar_{current_user.id}_{int(datetime.utcnow().timestamp())}{ext}"
            )
            avatar_file.save(os.path.join(avatars_folder, safe_name))
            # Use a plain path string instead of url_for to avoid
            # percent-encoding the '/' separator on some Werkzeug versions.
            new_avatar_url = f"/uploads/avatars/{safe_name}"

        elif remove_avatar == "1":
            # User explicitly removed their photo
            _delete_old_avatar()
            new_avatar_url = None

        # ── Persist ───────────────────────────────────────────────
        current_user.display_name = display_name or None
        current_user.bio = bio or None
        current_user.location = location or None
        current_user.avatar_url = new_avatar_url

        db.session.commit()
        flash("Profile updated successfully!", "success")
        return redirect(url_for("profile"))

    return render_template("profile_edit.html", user=current_user)


@app.route("/pronunciation")
@login_required
def pronunciation():
    return render_template("pronunciation.html")


# Admin Routes
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            flash("Admin access required")
            return redirect(url_for("dashboard"))
        return f(*args, **kwargs)

    return decorated_function


def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        role = getattr(current_user, "role", "user")
        if not current_user.is_authenticated or (
            not current_user.is_admin and role != "admin"
        ):
            flash("Administrator access required")
            return redirect(url_for("dashboard"))
        return f(*args, **kwargs)

    return decorated_function


@app.route("/admin/dashboard")
@login_required
@admin_required
def admin_dashboard():
    total_users = User.query.count()
    total_recordings = Recording.query.filter_by(is_deleted=False).count()
    total_lessons = Lesson.query.count()
    total_reviews = Review.query.count()

    recent_users = User.query.order_by(User.created_at.desc()).limit(5).all()
    recent_recordings = (
        Recording.query.filter_by(is_deleted=False)
        .order_by(Recording.created_at.desc())
        .limit(5)
        .all()
    )

    return render_template(
        "admin/dashboard.html",
        total_users=total_users,
        total_recordings=total_recordings,
        total_lessons=total_lessons,
        total_reviews=total_reviews,
        recent_users=recent_users,
        recent_recordings=recent_recordings,
    )


@app.route("/admin/lessons")
@login_required
@admin_required
def admin_lessons():
    difficulty = request.args.get("difficulty", "all")

    query = Lesson.query
    if difficulty != "all":
        query = query.filter_by(difficulty=difficulty)

    lessons = query.order_by(Lesson.difficulty, Lesson.title).all()

    return render_template(
        "admin/lessons.html",
        lessons=lessons,
        current_difficulty=difficulty,
    )


@app.route("/admin/lessons/add", methods=["GET", "POST"])
@login_required
@admin_required
def admin_add_lesson():
    if request.method == "POST":
        title = request.form.get("title")
        category = request.form.get("category", "General")
        content = request.form.get("content")
        difficulty = request.form.get("difficulty")

        if title and content and difficulty:
            lesson = Lesson(
                title=title, category=category, content=content, difficulty=difficulty
            )
            db.session.add(lesson)
            db.session.commit()
            flash("Lesson added successfully!")
            return redirect(url_for("admin_lessons"))

    return render_template("admin/add_lesson.html")


@app.route("/admin/lessons/edit/<int:lesson_id>", methods=["GET", "POST"])
@login_required
@admin_required
def admin_edit_lesson(lesson_id):
    lesson = Lesson.query.get_or_404(lesson_id)

    if request.method == "POST":
        lesson.title = request.form.get("title")
        lesson.content = request.form.get("content")
        lesson.category = request.form.get("category", "General")
        lesson.difficulty = request.form.get("difficulty")
        db.session.commit()
        flash("Lesson updated successfully!")
        return redirect(url_for("admin_lessons"))

    return render_template("admin/edit_lesson.html", lesson=lesson)


@app.route("/admin/lessons/delete/<int:lesson_id>", methods=["GET", "POST"])
@login_required
@admin_required
def admin_delete_lesson(lesson_id):
    try:
        lesson = Lesson.query.get_or_404(lesson_id)

        # Unlink recordings from this lesson before deleting it
        Recording.query.filter_by(lesson_id=lesson_id).update({"lesson_id": None})

        db.session.delete(lesson)
        db.session.commit()
        flash("Lesson deleted successfully!")
    except Exception as e:
        db.session.rollback()
        print(f"Error deleting lesson: {e}")
        flash(f"Error deleting lesson: {str(e)}")

    return redirect(url_for("admin_lessons"))


@app.route("/admin/users")
@login_required
@admin_required
def admin_users():
    users = User.query.order_by(User.created_at.desc()).all()
    # Pre-calculate stats for all users
    user_data = []
    for user in users:
        stats = user.get_stats()
        user_data.append({
            "user": user,
            "stats": stats
        })
    return render_template("admin/users.html", user_data=user_data)


@app.route("/admin/users/progress")
@login_required
@admin_required
def admin_user_progress():
    users = User.query.order_by(User.created_at.desc()).all()
    user_stats = []
    for user in users:
        stats = user.get_stats()
        # Get latest recording date
        latest_rec = Recording.query.filter_by(user_id=user.id, is_deleted=False).order_by(Recording.created_at.desc()).first()
        stats['last_active'] = latest_rec.created_at if latest_rec else None
        stats['username'] = user.username
        stats['user_id'] = user.id
        user_stats.append(stats)
    
    # Sort by avg WPM descending to show top performers first
    user_stats.sort(key=lambda x: x['avg_wpm'], reverse=True)
    
    return render_template("admin/user_progress.html", user_stats=user_stats)

@app.route("/admin/users/details/<int:user_id>")
@login_required
@admin_required
def admin_user_details(user_id):
    """View detailed statistics, charts and history for a single user."""
    user = User.query.get_or_404(user_id)
    stats = user.get_stats()
    history = user.get_detailed_history()
    
    # Chart data
    chart_data = {
        "dates": [h["short_date"] for h in history],
        "wpm": [h["wpm"] for h in history],
        "durations": [h["duration"] for h in history],
        "scores": [h["score"] for h in history]
    }
    
    return render_template("admin/user_details.html", user=user, stats=stats, history=history[::-1], chart_data=chart_data)

@app.route("/admin/users/report/<int:user_id>")
@login_required
@admin_required
def admin_user_report(user_id):
    """Printable report for a single user."""
    user = User.query.get_or_404(user_id)
    start_date = request.args.get("start")
    end_date = request.args.get("end")
    
    if start_date:
        start_date = datetime.strptime(start_date, "%Y-%m-%d")
    if end_date:
        end_date = datetime.strptime(end_date, "%Y-%m-%d")
        # Set to end of day
        end_date = end_date.replace(hour=23, minute=59, second=59)
    
    stats = user.get_stats()
    history = user.get_detailed_history(start_date, end_date)
    
    return render_template("admin/user_report.html", 
                         user=user, 
                         stats=stats, 
                         history=history[::-1], 
                         start_date=start_date, 
                         end_date=end_date or datetime.now(),
                         now=datetime.now())

@app.route("/admin/users/edit/<int:user_id>", methods=["GET", "POST"])
@login_required
@admin_required
def admin_edit_user(user_id):
    user = User.query.get_or_404(user_id)

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        role = request.form.get("role", "user")

        # Validation
        errors = []

        if len(username) < 7:
            errors.append("Username must be at least 7 characters long")
        elif len(username) > 15:
            errors.append("Username must be no more than 15 characters long")

        if len(email) < 8:
            errors.append("Email must be at least 8 characters long")
        elif "@" not in email or "." not in email:
            errors.append("Please enter a valid email address")

        # Check if username is taken by another user
        existing_user = User.query.filter_by(username=username).first()
        if existing_user and existing_user.id != user_id:
            errors.append("Username already taken")

        # Check if email is taken by another user
        existing_email = User.query.filter_by(email=email).first()
        if existing_email and existing_email.id != user_id:
            errors.append("Email already taken")

        if errors:
            for error in errors:
                flash(error)
            return redirect(url_for("admin_edit_user", user_id=user_id))

        user.username = username
        user.email = email
        # Normalize role
        if role not in ("admin", "user"):
            role = "user"
        user.role = role
        user.is_admin = role == "admin"
        if user.is_admin:
            user.is_verified = True

        db.session.commit()
        flash("User updated successfully!")
        return redirect(url_for("admin_users"))

    return render_template("admin/edit_user.html", user=user)


@app.route("/admin/users/delete/<int:user_id>", methods=["GET", "POST"])
@login_required
@admin_required
def admin_delete_user(user_id):
    try:
        user = User.query.get_or_404(user_id)
        if user.is_admin or user.role == "admin":
            flash("Cannot delete admin user")
            return redirect(url_for("admin_users"))

        # 1. First, delete all records that reference this user directly
        Progress.query.filter_by(user_id=user_id).delete()
        Vocabulary.query.filter_by(user_id=user_id).delete()
        Goal.query.filter_by(user_id=user_id).delete()
        Review.query.filter_by(reviewer_id=user_id).delete()

        # 2. Now handle recordings made by this user (Soft Delete Only)
        user_recordings = Recording.query.filter_by(user_id=user_id).all()
        for recording in user_recordings:
            recording.is_deleted = True
            # We keep the file and related Review/Progress records as per request

        # 3. Finally delete user
        db.session.delete(user)
        db.session.commit()
        flash("User deleted successfully! Recordings have been archived.")
    except Exception as e:
        db.session.rollback()
        print(f"Error deleting user: {e}")
        flash(f"Error deleting user: {str(e)}")

    return redirect(url_for("admin_users"))


@app.route("/admin/recordings")
@login_required
@admin_required
def admin_recordings():
    recordings = (
        Recording.query.filter_by(is_deleted=False)
        .order_by(Recording.created_at.desc())
        .all()
    )
    return render_template("admin/recordings.html", recordings=recordings)


@app.route("/admin/recordings/archived")
@login_required
@admin_required
def admin_archived_recordings():
    recordings = (
        Recording.query.filter_by(is_deleted=True)
        .order_by(Recording.created_at.desc())
        .all()
    )
    return render_template(
        "admin/recordings.html", recordings=recordings, is_archive=True
    )


@app.route("/admin/recordings/delete/<int:recording_id>", methods=["GET", "POST"])
@login_required
@admin_required
def admin_delete_recording(recording_id):
    """Soft delete a recording (archive it)."""
    try:
        recording = Recording.query.get_or_404(recording_id)
        recording.is_deleted = True
        db.session.commit()
        flash("Recording moved to archive successfully!")
    except Exception as e:
        db.session.rollback()
        print(f"Error in admin_delete_recording: {e}")
        flash(f"Error archiving recording: {str(e)}")

    return redirect(url_for("admin_recordings"))


@app.route("/admin/recordings/restore/<int:recording_id>", methods=["GET", "POST"])
@login_required
@admin_required
def admin_restore_recording(recording_id):
    """Restore a soft-deleted recording."""
    try:
        recording = Recording.query.get_or_404(recording_id)
        recording.is_deleted = False
        db.session.commit()
        flash("Recording restored successfully!")
    except Exception as e:
        db.session.rollback()
        print(f"Error in admin_restore_recording: {e}")
        flash(f"Error restoring recording: {str(e)}")

    return redirect(url_for("admin_archived_recordings"))


# Removed cleanup recordings as per request to keep all user data.
# @app.route("/admin/cleanup", methods=["POST"])
# ... (removed)


@app.route("/admin/export")
@login_required
@admin_required
def admin_export_data():
    import csv
    import io

    from flask import make_response

    si = io.StringIO()
    cw = csv.writer(si)

    cw.writerow(
        ["User ID", "Username", "Email", "Role", "Created At", "Recording Count (Active)"]
    )
    users = User.query.all()
    for user in users:
        recording_count = Recording.query.filter_by(user_id=user.id, is_deleted=False).count()
        cw.writerow(
            [
                user.id,
                user.username,
                user.email,
                user.role,
                user.created_at.strftime("%Y-%m-%d"),
                recording_count,
            ]
        )

    output = make_response(si.getvalue())
    output.headers["Content-Disposition"] = "attachment; filename=lexistream_users.csv"
    output.headers["Content-type"] = "text/csv"
    return output


@app.route("/admin/security")
@login_required
@admin_required
def admin_security_overview():
    from datetime import datetime, timedelta

    # 1. Inactive Users (No recordings in last 30 days)
    cutoff = datetime.utcnow() - timedelta(days=30)
    all_users = User.query.all()
    inactive_users = []

    for user in all_users:
        last_rec = (
            Recording.query.filter_by(user_id=user.id, is_deleted=False)
            .order_by(Recording.created_at.desc())
            .first()
        )
        if not last_rec or last_rec.created_at < cutoff:
            inactive_users.append(user)

    # 2. System Stats for Security
    total_admins = User.query.filter_by(role="admin").count()
    unprotected_users = User.query.filter(
        (User.role == "user") | (User.role == None)
    ).count()

    # 3. Storage Analysis
    total_recordings = Recording.query.count()
    # Estimate size (assuming average 500KB per file)
    estimated_storage_mb = (total_recordings * 500) / 1024

    return render_template(
        "admin/security.html",
        inactive_users=inactive_users,
        total_admins=total_admins,
        unprotected_users=unprotected_users,
        estimated_storage_mb=round(estimated_storage_mb, 2),
    )


if __name__ == "__main__":
    with app.app_context():
        init_database()
        print("Database initialized successfully!")

    print("\n" + "=" * 50)
    print("LexiStream is starting...")
    print("=" * 50)
    print("Open your browser and go to: http://localhost:5000")
    print("=" * 50 + "\n")

    app.run(debug=True, host="0.0.0.0", port=5000)
