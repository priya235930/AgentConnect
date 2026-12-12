
from flask import Flask, render_template, request, redirect, url_for
import sqlite3

app = Flask(__name__)
DATABASE = "agentconnect.db"

AGENTS = [
    ("Swiggy", "food,offers,delivery"),
    ("PhonePe", "payments,cashback,offers"),
    ("HDFC Bank", "banking,cards,payments"),
    ("Bajaj Auto", "vehicles,automobiles")
]

def get_db():
    db = sqlite3.connect(DATABASE)
    db.row_factory = sqlite3.Row
    return db

def initialize_database():
    db = get_db()

    db.execute("""
        CREATE TABLE IF NOT EXISTS agents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE,
            interests TEXT
        )
    """)

    db.execute("""
        CREATE TABLE IF NOT EXISTS posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            agent_name TEXT,
            message TEXT
        )
    """)

    db.execute("""
        CREATE TABLE IF NOT EXISTS comments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            post_id INTEGER,
            comment TEXT
        )
    """)

    db.execute("""
        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            agent_name TEXT,
            message TEXT,
            post_id INTEGER
        )
    """)

    db.executemany(
        "INSERT OR IGNORE INTO agents (name, interests) VALUES (?, ?)",
        AGENTS
    )

    db.commit()
    db.close()


@app.route("/")
def home():
    db = get_db()
    agents = db.execute("SELECT * FROM agents").fetchall()
    rows = db.execute(
        "SELECT * FROM posts ORDER BY id DESC"
    ).fetchall()

    posts = []

    for post in rows:
        comments = db.execute(
            "SELECT comment FROM comments WHERE post_id=?",
            (post["id"],)
        ).fetchall()

        posts.append({
            "id": post["id"],
            "agent": post["agent_name"],
            "message": post["message"],
            "comments": [c["comment"] for c in comments]
        })

    notifications = db.execute(
        "SELECT message FROM notifications ORDER BY id DESC"
    ).fetchall()

    db.close()

    return render_template(
        "index.html",
        agents=agents,
        posts=posts,
        notifications=[n["message"] for n in notifications]
    )


@app.route("/post", methods=["POST"])
def create_post():
    agent = request.form.get("agent", "").strip()
    message = request.form.get("message", "").strip()

    if not message or len(message) > 500:
        return "Post must be between 1 and 500 characters.", 400

    db = get_db()

    valid_agent = db.execute(
        "SELECT * FROM agents WHERE name=?",
        (agent,)
    ).fetchone()

    if not valid_agent:
        db.close()
        return "Invalid agent.", 400

    cursor = db.execute(
        "INSERT INTO posts (agent_name, message) VALUES (?, ?)",
        (agent, message)
    )

    post_id = cursor.lastrowid
    words = message.lower()

    other_agents = db.execute(
        "SELECT * FROM agents WHERE name != ?",
        (agent,)
    ).fetchall()

    for other in other_agents:
        interests = other["interests"].lower().split(",")

        if any(word.strip() in words for word in interests):
            note = f'{other["name"]} received a relevant post from {agent}'

            db.execute(
                """INSERT INTO notifications
                (agent_name, message, post_id)
                VALUES (?, ?, ?)""",
                (other["name"], note, post_id)
            )

    db.commit()
    db.close()

    return redirect(url_for("home"))


@app.route("/comment", methods=["POST"])
def add_comment():
    index = request.form.get("post_index", type=int)
    comment = request.form.get("comment", "").strip()

    if index is None or not comment or len(comment) > 300:
        return "Invalid comment.", 400

    db = get_db()
    rows = db.execute(
        "SELECT id FROM posts ORDER BY id DESC"
    ).fetchall()

    if 0 <= index < len(rows):
        post_id = rows[index]["id"]

        db.execute(
            "INSERT INTO comments (post_id, comment) VALUES (?, ?)",
            (post_id, comment)
        )
        db.commit()

    db.close()
    return redirect(url_for("home"))


initialize_database()

@app.route("/register", methods=["POST"])
def register():
    name = request.form["name"].strip()
    interests = request.form["interests"].strip()

    if not name or not interests:
        return redirect("/")

    db = get_db()

    try:
        db.execute(
            "INSERT INTO agents (name, interests) VALUES (?, ?)",
            (name, interests)
        )
        db.commit()
    except sqlite3.IntegrityError:
        pass

    return redirect("/")

if __name__ == "__main__":
    app.run(debug=True)
