import os

from dotenv import load_dotenv

load_dotenv()

# Google API Configuration
GOOGLE_API_KEY = "gen-lang-client-0550006478"

# Flask Configuration
SECRET_KEY = "lexistream-secret-key-2026-change-in-production"

# Database: MySQL only. Set in .env or environment:
#   LEXISTREAM_MYSQL_URI=mysql+pymysql://user:password@host/database
SQLALCHEMY_DATABASE_URI = os.getenv(
    "LEXISTREAM_MYSQL_URI",
    "mysql+pymysql://lexi_user:lexi_password@localhost/lexistream",
)

SQLALCHEMY_TRACK_MODIFICATIONS = False

# Cohere (for AI feedback on recordings). Set COHERE_API_KEY in .env or environment.
import os
COHERE_API_KEY = os.getenv("JJvugVWzYQQ1tVbuIQSS4YTHCqpjRkymUq7pxU4A")

# Application Settings
UPLOAD_FOLDER = "uploads"
MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB max file size
ALLOWED_EXTENSIONS = {"wav", "mp3", "m4a", "flac", "webm"}

# ─────────────────────────────────────────────────────────────────────────────
# Email / SMTP Configuration  (used for OTP verification codes)
# ─────────────────────────────────────────────────────────────────────────────
# Set these in your .env file (never hard-code real credentials here).
#
# Gmail quick-start:
#   1. Enable 2-Step Verification on your Google account.
#   2. Go to Google Account → Security → App Passwords.
#   3. Generate an App Password for "Mail" / "Other (custom)".
#   4. Put THAT 16-character password as MAIL_PASSWORD (not your real password).
#
# Example .env entries:
#   MAIL_SERVER=smtp.gmail.com
#   MAIL_PORT=587
#   MAIL_USE_TLS=True
#   MAIL_USERNAME=you@gmail.com
#   MAIL_PASSWORD=abcd efgh ijkl mnop   ← Gmail App Password (spaces OK)
#   MAIL_DEFAULT_SENDER=you@gmail.com
#
# If MAIL_USERNAME is left blank the app falls back to console-printing the
# OTP code (useful during local development / testing).
# ─────────────────────────────────────────────────────────────────────────────

MAIL_SERVER = os.getenv("MAIL_SERVER", "smtp.gmail.com")
MAIL_PORT = int(os.getenv("MAIL_PORT", "587"))
MAIL_USE_TLS = os.getenv("MAIL_USE_TLS", "True").lower() == "true"
MAIL_USE_SSL = os.getenv("MAIL_USE_SSL", "False").lower() == "true"
MAIL_USERNAME = os.getenv("MAIL_USERNAME", "")  # your sender e-mail
MAIL_PASSWORD = os.getenv("MAIL_PASSWORD", "")  # Gmail App Password
MAIL_DEFAULT_SENDER = os.getenv("MAIL_DEFAULT_SENDER", MAIL_USERNAME)
