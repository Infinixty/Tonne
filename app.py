from pathlib import Path
import os, sqlite3
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, abort, send_from_directory
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

BASE = Path(__file__).resolve().parent
UPLOAD_DIR = BASE / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)
DB_PATH = BASE / "streamnest.db"
ALLOWED = {"mp4", "webm", "mov"}
MAX_BYTES = 500 * 1024 * 1024

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-development-key")
app.config["MAX_CONTENT_LENGTH"] = MAX_BYTES

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS videos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id),
            title TEXT NOT NULL,
            description TEXT DEFAULT '',
            filename TEXT NOT NULL,
            views INTEGER NOT NULL DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS likes (
            user_id INTEGER NOT NULL REFERENCES users(id),
            video_id INTEGER NOT NULL REFERENCES videos(id),
            PRIMARY KEY (user_id, video_id)
        );
        """)
init_db()

def current_user():
    if "user_id" not in session:
        return None
    with db() as con:
        return con.execute("SELECT id, username FROM users WHERE id=?", (session["user_id"],)).fetchone()

def login_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not current_user():
            flash("Please sign in first.")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapped

@app.context_processor
def inject_user():
    return {"user": current_user()}

@app.get("/")
def home():
    q = request.args.get("q", "").strip()
    with db() as con:
        if q:
            videos = con.execute("""
                SELECT videos.*, users.username,
                (SELECT COUNT(*) FROM likes WHERE video_id=videos.id) AS likes
                FROM videos JOIN users ON users.id=videos.user_id
                WHERE videos.title LIKE ? OR videos.description LIKE ?
                ORDER BY videos.created_at DESC
            """, (f"%{q}%", f"%{q}%")).fetchall()
        else:
            videos = con.execute("""
                SELECT videos.*, users.username,
                (SELECT COUNT(*) FROM likes WHERE video_id=videos.id) AS likes
                FROM videos JOIN users ON users.id=videos.user_id
                ORDER BY videos.created_at DESC
            """).fetchall()
    return render_template("home.html", videos=videos, query=q)

@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        if len(username) < 3 or len(username) > 24 or not username.replace("_", "").isalnum():
            flash("Username must be 3–24 characters (letters, numbers, underscores).")
        elif len(password) < 8:
            flash("Password must be at least 8 characters.")
        else:
            try:
                with db() as con:
                    cur = con.execute("INSERT INTO users(username,password_hash) VALUES(?,?)",
                                      (username, generate_password_hash(password)))
                    session["user_id"] = cur.lastrowid
                return redirect(url_for("home"))
            except sqlite3.IntegrityError:
                flash("That username is already taken.")
    return render_template("auth.html", mode="Create account")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        with db() as con:
            account = con.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        if account and check_password_hash(account["password_hash"], password):
            session["user_id"] = account["id"]
            return redirect(url_for("home"))
        flash("Username or password is incorrect.")
    return render_template("auth.html", mode="Sign in")

@app.get("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))

@app.route("/upload", methods=["GET", "POST"])
@login_required
def upload():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        file = request.files.get("video")
        if not title or len(title) > 100:
            flash("Add a title (up to 100 characters).")
        elif not file or not file.filename:
            flash("Choose a video file.")
        else:
            safe_name = secure_filename(file.filename)
            ext = safe_name.rsplit(".", 1)[-1].lower() if "." in safe_name else ""
            if ext not in ALLOWED:
                flash("Supported formats: MP4, WebM, MOV.")
            else:
                # Store under a generated name, never the original user-supplied path.
                import uuid
                stored = f"{uuid.uuid4().hex}.{ext}"
                file.save(UPLOAD_DIR / stored)
                with db() as con:
                    cur = con.execute(
                        "INSERT INTO videos(user_id,title,description,filename) VALUES(?,?,?,?)",
                        (session["user_id"], title, description[:2000], stored))
                    video_id = cur.lastrowid
                return redirect(url_for("watch", video_id=video_id))
    return render_template("upload.html")

@app.get("/watch/<int:video_id>")
def watch(video_id):
    with db() as con:
        video = con.execute("""
            SELECT videos.*, users.username,
            (SELECT COUNT(*) FROM likes WHERE video_id=videos.id) AS likes
            FROM videos JOIN users ON users.id=videos.user_id
            WHERE videos.id=?
        """, (video_id,)).fetchone()
        if not video:
            abort(404)
        con.execute("UPDATE videos SET views=views+1 WHERE id=?", (video_id,))
        related = con.execute("""
            SELECT videos.*, users.username FROM videos JOIN users ON users.id=videos.user_id
            WHERE videos.id != ? ORDER BY videos.created_at DESC LIMIT 4
        """, (video_id,)).fetchall()
        liked = False
        if session.get("user_id"):
            liked = con.execute("SELECT 1 FROM likes WHERE user_id=? AND video_id=?",
                                (session["user_id"], video_id)).fetchone() is not None
    return render_template("watch.html", video=video, related=related, liked=liked)

@app.post("/like/<int:video_id>")
@login_required
def like(video_id):
    with db() as con:
        exists = con.execute("SELECT 1 FROM videos WHERE id=?", (video_id,)).fetchone()
        if not exists:
            abort(404)
        con.execute("INSERT OR IGNORE INTO likes(user_id,video_id) VALUES(?,?)",
                    (session["user_id"], video_id))
    return redirect(url_for("watch", video_id=video_id))

@app.get("/media/<path:filename>")
def media(filename):
    return send_from_directory(UPLOAD_DIR, filename, as_attachment=False)

@app.errorhandler(413)
def too_large(_):
    flash("That file is too large. Maximum upload size is 500 MB.")
    return redirect(url_for("upload"))

if __name__ == "__main__":
    app.run(debug=True)
