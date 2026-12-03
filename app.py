import json, os, secrets, sqlite3
from functools import wraps
from flask import Flask, g, jsonify, render_template, request, session
from pypdf import PdfReader
from werkzeug.security import check_password_hash, generate_password_hash
import ai

app = Flask(__name__)
app.config.update(SECRET_KEY=os.getenv("SECRET_KEY") or secrets.token_hex(32),
                  MAX_CONTENT_LENGTH=5 * 1024 * 1024, SESSION_COOKIE_SAMESITE="Lax",
                  DATABASE=os.getenv("DATABASE", "interviewer.db"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT UNIQUE, password TEXT);
CREATE TABLE IF NOT EXISTS interviews(id INTEGER PRIMARY KEY, user_id INTEGER, role TEXT,
  questions TEXT, results TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
"""


def db():
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.executescript(SCHEMA)
    return g.db


@app.teardown_appcontext
def close(_):
    if "db" in g:
        g.db.close()


def err(msg, code=400):
    return jsonify(error=msg), code


def login_required(f):
    @wraps(f)
    def wrapper(*a, **k):
        return f(*a, **k) if "uid" in session else err("Please log in.", 401)
    return wrapper


@app.get("/")
def home():
    return render_template("index.html")


@app.post("/api/<action>")
def auth(action):
    if action not in ("register", "login", "logout"):
        return err("Not found", 404)
    if action == "logout":
        session.clear()
        return jsonify(ok=True)
    d = request.get_json(silent=True) or {}
    name, pw = str(d.get("name", "")).strip(), str(d.get("password", ""))
    if not name or len(pw) < 6:
        return err("Enter a name and a password of at least 6 characters.")
    if action == "register":
        try:
            db().execute("INSERT INTO users(name,password) VALUES(?,?)", (name, generate_password_hash(pw)))
            db().commit()
        except sqlite3.IntegrityError:
            return err("That name is already registered.")
    u = db().execute("SELECT * FROM users WHERE name=?", (name,)).fetchone()
    if not u or not check_password_hash(u["password"], pw):
        return err("Wrong name or password.", 401)
    session["uid"] = u["id"]
    return jsonify(ok=True)


@app.post("/api/interview")
@login_required
def start():
    role = request.form.get("role", "").strip() or "Software Developer"
    level = request.form.get("level", "easy")
    resume = ""
    f = request.files.get("resume")
    if f and f.filename:
        try:
            if f.filename.lower().endswith(".pdf"):
                resume = "\n".join(p.extract_text() or "" for p in PdfReader(f.stream).pages)
            else:
                resume = f.read().decode("utf-8", "ignore")
        except Exception:
            return err("Could not read that resume. Upload a PDF or TXT file.")
    qs = ai.make_questions(resume, role, level)
    cur = db().execute("INSERT INTO interviews(user_id,role,questions,results) VALUES(?,?,?,'[]')",
                       (session["uid"], role, json.dumps(qs)))
    db().commit()
    return jsonify(id=cur.lastrowid, questions=qs, skills=ai.find_skills(resume))


@app.post("/api/interview/<int:iid>/answer")
@login_required
def answer(iid):
    row = db().execute("SELECT * FROM interviews WHERE id=? AND user_id=?", (iid, session["uid"])).fetchone()
    if not row:
        return err("Interview not found.", 404)
    qs, results = json.loads(row["questions"]), json.loads(row["results"])
    if len(results) >= len(qs):
        return err("Interview already finished.")
    d = request.get_json(silent=True) or {}
    try:
        seconds = max(0, float(d.get("seconds", 0)))
    except (TypeError, ValueError):
        seconds = 0
    q, a = qs[len(results)], str(d.get("answer", ""))
    r = {"question": q, "answer": a, **ai.evaluate(q, a, row["role"], seconds)}
    results.append(r)
    db().execute("UPDATE interviews SET results=? WHERE id=?", (json.dumps(results), iid))
    db().commit()
    return jsonify(result=r, done=len(results) == len(qs))


@app.get("/api/history")
@login_required
def history():
    rows = db().execute("SELECT * FROM interviews WHERE user_id=? ORDER BY id DESC", (session["uid"],))
    out = []
    for r in rows:
        res = json.loads(r["results"])
        if res:
            out.append({"role": r["role"], "date": r["created"], "answered": len(res),
                        "average": round(sum(x["score"] for x in res) / len(res), 1)})
    return jsonify(out)


if __name__ == "__main__":
    app.run(debug=os.getenv("DEBUG") == "1")
