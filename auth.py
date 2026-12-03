"""Local SQLite accounts with PBKDF2 passwords and email/SMS reset codes."""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import re
import secrets
import smtplib
import sqlite3
import time
import urllib.parse
import urllib.request
from contextlib import contextmanager
from dataclasses import dataclass
from email.message import EmailMessage
from pathlib import Path
from typing import Callable, Iterator


class AuthError(Exception):
    pass


class ValidationError(AuthError, ValueError):
    pass


class LoginError(AuthError):
    pass


class DeliveryError(AuthError):
    pass


@dataclass(frozen=True)
class User:
    id: int
    username: str
    email: str
    phone: str


OtpSender = Callable[[str, str, str], None]
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


class AuthDatabase:
    def __init__(self, path: str | Path = "game_database.db", *, otp_sender: OtpSender | None = None, otp_ttl: int = 600) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.otp_sender = otp_sender
        self.otp_ttl = otp_ttl
        self._initialize()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        try:
            connection.execute("PRAGMA foreign_keys = ON")
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _initialize(self) -> None:
        with self._connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY,
                    username TEXT NOT NULL COLLATE NOCASE UNIQUE,
                    email TEXT NOT NULL COLLATE NOCASE UNIQUE,
                    phone TEXT NOT NULL DEFAULT '',
                    password_hash TEXT NOT NULL,
                    created_at INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS player_saves (
                    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS password_resets (
                    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
                    salt TEXT NOT NULL,
                    digest TEXT NOT NULL,
                    expires_at INTEGER NOT NULL,
                    attempts INTEGER NOT NULL DEFAULT 0
                );
            """)

    @staticmethod
    def _password_hash(password: str) -> str:
        salt = secrets.token_bytes(16)
        iterations = 600_000
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations)
        return f"pbkdf2_sha256${iterations}${salt.hex()}${digest.hex()}"

    @staticmethod
    def _verify(password: str, encoded: str) -> bool:
        try:
            algorithm, rounds, salt_hex, digest_hex = encoded.split("$")
            if algorithm != "pbkdf2_sha256":
                return False
            check = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), int(rounds))
            return hmac.compare_digest(check, bytes.fromhex(digest_hex))
        except (ValueError, TypeError):
            return False

    def register(self, username: str, email: str, password: str, phone: str, hero_class: str) -> User:
        username, email, phone = username.strip(), email.strip().lower(), phone.strip()
        if len(username) < 6:
            raise ValidationError("Username needs at least 6 characters.")
        if not EMAIL_RE.fullmatch(email):
            raise ValidationError("Enter a valid email address.")
        if len(password) < 8:
            raise ValidationError("Password needs at least 8 characters.")
        if hero_class not in {"Warrior", "Mage", "Marksman"}:
            raise ValidationError("Choose a hero class.")
        try:
            with self._connect() as db:
                cursor = db.execute(
                    "INSERT INTO users(username,email,phone,password_hash,created_at) VALUES(?,?,?,?,?)",
                    (username, email, phone, self._password_hash(password), int(time.time())),
                )
                return User(cursor.lastrowid, username, email, phone)
        except sqlite3.IntegrityError as error:
            raise ValidationError("That username or email is already registered.") from error

    def authenticate(self, identifier: str, password: str) -> User:
        identifier = identifier.strip()
        if len(identifier) < 6:
            raise ValidationError("Email or username needs at least 6 characters.")
        with self._connect() as db:
            row = db.execute(
                "SELECT id,username,email,phone,password_hash FROM users WHERE username=? COLLATE NOCASE OR email=? COLLATE NOCASE",
                (identifier, identifier),
            ).fetchone()
        if row is None or not self._verify(password, row["password_hash"]):
            raise LoginError("Email/username or password is incorrect.")
        return User(row["id"], row["username"], row["email"], row["phone"])

    def save_game(self, user_id: int, payload: str) -> None:
        with self._connect() as db:
            db.execute("INSERT INTO player_saves(user_id,payload) VALUES(?,?) ON CONFLICT(user_id) DO UPDATE SET payload=excluded.payload", (user_id, payload))

    def load_game(self, user_id: int) -> str | None:
        with self._connect() as db:
            row = db.execute("SELECT payload FROM player_saves WHERE user_id=?", (user_id,)).fetchone()
        return row["payload"] if row else None

    @staticmethod
    def _find_reset_user(db: sqlite3.Connection, identifier: str) -> sqlite3.Row | None:
        if EMAIL_RE.fullmatch(identifier):
            user = db.execute(
                "SELECT id,email,phone FROM users WHERE email=? COLLATE NOCASE",
                (identifier,),
            ).fetchone()
            if user is not None:
                return user
        user = db.execute(
            "SELECT id,email,phone FROM users WHERE username=? COLLATE NOCASE",
            (identifier,),
        ).fetchone()
        if user is not None:
            return user
        return db.execute(
            "SELECT id,email,phone FROM users WHERE phone=?",
            (identifier,),
        ).fetchone()

    def request_reset(self, identifier: str) -> None:
        identifier = identifier.strip()
        if len(identifier) < 6:
            raise ValidationError("Enter your username, email, or phone number.")
        with self._connect() as db:
            row = self._find_reset_user(db, identifier)
            if row is None:
                return
            code = f"{secrets.randbelow(1_000_000):06d}"
            salt = secrets.token_bytes(16).hex()
            digest = hashlib.sha256((salt + code).encode()).hexdigest()
            db.execute(
                "INSERT INTO password_resets(user_id,salt,digest,expires_at,attempts) VALUES(?,?,?,?,0) "
                "ON CONFLICT(user_id) DO UPDATE SET salt=excluded.salt,digest=excluded.digest,expires_at=excluded.expires_at,attempts=0",
                (row["id"], salt, digest, int(time.time()) + self.otp_ttl),
            )
        try:
            if self.otp_sender:
                self.otp_sender(row["email"], row["phone"], code)
            elif row["phone"] and identifier == row["phone"]:
                self._send_sms(row["phone"], code)
            else:
                self._send_email(row["email"], code)
        except Exception:
            with self._connect() as db:
                db.execute("DELETE FROM password_resets WHERE user_id=? AND digest=?", (row["id"], digest))
            raise

    def reset_password(self, identifier: str, code: str, new_password: str) -> None:
        if len(new_password) < 8:
            raise ValidationError("Password needs at least 8 characters.")
        if not re.fullmatch(r"\d{6}", code):
            raise ValidationError("Verification code must be six digits.")
        failure = False
        with self._connect() as db:
            user = self._find_reset_user(db, identifier.strip())
            row = db.execute("SELECT * FROM password_resets WHERE user_id=?", (user["id"],)).fetchone() if user else None
            if not row or row["expires_at"] <= int(time.time()) or row["attempts"] >= 5:
                if row:
                    db.execute("DELETE FROM password_resets WHERE user_id=?", (user["id"],))
                failure = True
            else:
                digest = hashlib.sha256((row["salt"] + code).encode()).hexdigest()
                if not hmac.compare_digest(digest, row["digest"]):
                    db.execute("UPDATE password_resets SET attempts=attempts+1 WHERE user_id=?", (user["id"],))
                    failure = True
                else:
                    db.execute("UPDATE users SET password_hash=? WHERE id=?", (self._password_hash(new_password), user["id"]))
                    db.execute("DELETE FROM password_resets WHERE user_id=?", (user["id"],))
        if failure:
            raise LoginError("Verification code is invalid or expired.")

    def _send_email(self, email: str, code: str) -> None:
        gmail_address = os.getenv("RPG_GMAIL_ADDRESS", "").strip()
        gmail_app_password = os.getenv("RPG_GMAIL_APP_PASSWORD", "").replace(" ", "")
        if gmail_address or gmail_app_password:
            if not gmail_address or not gmail_app_password:
                raise DeliveryError("Gmail delivery needs both RPG_GMAIL_ADDRESS and RPG_GMAIL_APP_PASSWORD.")
            host = os.getenv("RPG_SMTP_HOST", "smtp.gmail.com")
            sender = gmail_address
            username, password = gmail_address, gmail_app_password
        else:
            host = os.getenv("RPG_SMTP_HOST")
            sender = os.getenv("RPG_SMTP_FROM")
            username, password = os.getenv("RPG_SMTP_USERNAME"), os.getenv("RPG_SMTP_PASSWORD")
            if not host or not sender:
                raise DeliveryError("Email delivery is not configured. Set Gmail credentials or RPG_SMTP_HOST and RPG_SMTP_FROM.")
        message = EmailMessage()
        message["Subject"] = "Your Great Oak RPG reset code"
        message["From"] = sender
        message["To"] = email
        message.set_content(f"Your password reset code is {code}. It expires in 10 minutes.")
        port = int(os.getenv("RPG_SMTP_PORT", "465"))
        try:
            with smtplib.SMTP_SSL(host, port, timeout=15) as server:
                if username:
                    server.login(username, password or "")
                server.send_message(message)
        except (OSError, smtplib.SMTPException) as error:
            raise DeliveryError("Could not send the reset email.") from error

    def _send_sms(self, phone: str, code: str) -> None:
        sid, token = os.getenv("RPG_TWILIO_ACCOUNT_SID"), os.getenv("RPG_TWILIO_AUTH_TOKEN")
        sender = os.getenv("RPG_TWILIO_FROM_NUMBER")
        if not sid or not token or not sender:
            raise DeliveryError("SMS delivery needs RPG_TWILIO_ACCOUNT_SID, RPG_TWILIO_AUTH_TOKEN, and RPG_TWILIO_FROM_NUMBER.")
        body = urllib.parse.urlencode({"To": phone, "From": sender, "Body": f"Great Oak RPG reset code: {code}"}).encode()
        request = urllib.request.Request(
            f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
            data=body,
            headers={"Authorization": "Basic " + base64.b64encode(f"{sid}:{token}".encode()).decode()},
        )
        try:
            with urllib.request.urlopen(request, timeout=15) as response:
                if response.status >= 300:
                    raise DeliveryError("Could not send the reset text.")
        except OSError as error:
            raise DeliveryError("Could not send the reset text.") from error
