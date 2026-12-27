"""Saves chats in one SQLite file on this Mac."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path

DATABASE = Path(__file__).resolve().parent.parent / "data" / "wisp.db"

TABLES = """
CREATE TABLE IF NOT EXISTS chats (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    updated TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY,
    chat_id INTEGER NOT NULL REFERENCES chats(id) ON DELETE CASCADE,
    role TEXT NOT NULL,
    text TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS messages_by_chat ON messages(chat_id);
CREATE VIRTUAL TABLE IF NOT EXISTS spoken USING fts5(text, tokenize = 'porter unicode61'); -- for finding what was said
CREATE TRIGGER IF NOT EXISTS message_spoken AFTER INSERT ON messages WHEN new.role != 'step'
    BEGIN INSERT INTO spoken (rowid, text) VALUES (new.id, new.text); END;
CREATE TRIGGER IF NOT EXISTS message_forgotten AFTER DELETE ON messages
    BEGIN DELETE FROM spoken WHERE rowid = old.id; END;
INSERT INTO spoken (rowid, text) -- chats saved before this table existed
    SELECT id, text FROM messages WHERE role != 'step' AND id NOT IN (SELECT rowid FROM spoken);
CREATE TABLE IF NOT EXISTS activity (
    id INTEGER PRIMARY KEY,
    time TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    action TEXT NOT NULL,
    details TEXT NOT NULL,
    decision TEXT NOT NULL,
    result TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS companion (
    name TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS apps ( -- when each app was last in front, for "close the apps I don't use"
    name TEXT PRIMARY KEY,
    used TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS settings (
    name TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""

SETTINGS = {"theme": "system", "call_me": "", "my_name": "", "tone": "friend", "extra": "", "internet": "on", "voice": "on", "wake": "on", "speak": "on", "hands_free": "on", "ask": "off", "speaker": "own",
            "browser": "", "helper": "chatgpt", "official_mail": "", "official_mail_in": "gmail", "personal_mail": "", "personal_mail_in": "gmail",
            "briefing": "on", "briefed": "", "keep_open": "Finder, Claude", "routines": "[]",
            "testing": "", "doing": ""}  # until the user changes them


def _run(sql, values=()):
    """Run one statement, save it, and return any rows plus the new row's id."""
    with closing(sqlite3.connect(DATABASE)) as db, db:
        db.execute("PRAGMA foreign_keys = ON")
        cursor = db.execute(sql, values)
        return cursor.fetchall(), cursor.lastrowid


def setup():
    DATABASE.parent.mkdir(mode=0o700, exist_ok=True)
    DATABASE.parent.chmod(0o700)  # only this Mac user can read the chats
    with closing(sqlite3.connect(DATABASE)) as db, db:
        db.executescript(TABLES)


def new_chat(title):
    return _run("INSERT INTO chats (title) VALUES (?)", (title,))[1]


def list_chats(search=""):
    rows, _ = _run(
        """SELECT id, title FROM chats
           WHERE instr(lower(title), lower(?1))
              OR id IN (SELECT chat_id FROM messages WHERE instr(lower(text), lower(?1)))
           ORDER BY updated DESC, id DESC""",
        (search,),
    )
    return [{"id": id, "title": title} for id, title in rows]


def delete_chat(chat_id):
    _run("DELETE FROM chats WHERE id = ?", (chat_id,))


def add_message(chat_id, role, text):
    """Does nothing if the chat was deleted while the answer was being written."""
    _run(
        "INSERT INTO messages (chat_id, role, text) SELECT id, ?, ? FROM chats WHERE id = ?",
        (role, text, chat_id),
    )
    _run("UPDATE chats SET updated = datetime('now') WHERE id = ?", (chat_id,))


def messages(chat_id):
    rows, _ = _run("SELECT role, text FROM messages WHERE chat_id = ? ORDER BY id", (chat_id,))
    return [{"role": role, "content": text} for role, text in rows]


def mentions(word):
    """Which questions, in any chat, have this word in them or in their reply, and how strongly each matches. A briefing at the start of a chat answers no question."""
    rows, _ = _run(
        """SELECT (SELECT max(id) FROM messages WHERE chat_id = found.chat_id AND role = 'user' AND id <= found.id), -rank
           FROM spoken JOIN messages AS found ON found.id = spoken.rowid
           WHERE spoken MATCH ? ORDER BY rank LIMIT 200""",
        ('"' + word.replace('"', "") + '"',),
    )
    return [(question, strength) for question, strength in rows if question]


def latest_questions():
    return [id for (id,) in _run("SELECT id FROM messages WHERE role = 'user' ORDER BY id DESC LIMIT 20")[0]]


def exchange(question_id):
    """One question from any chat: the day that chat was last used, the question, and the reply."""
    return _run(
        """SELECT date(chats.updated, 'localtime'), asked.text,
                  (SELECT ifnull(group_concat(text, ' '), '') FROM messages
                   WHERE chat_id = asked.chat_id AND role = 'assistant' AND id > asked.id AND id < ifnull(
                       (SELECT min(id) FROM messages WHERE chat_id = asked.chat_id AND role = 'user' AND id > asked.id), 1e18))
           FROM messages AS asked JOIN chats ON chats.id = asked.chat_id WHERE asked.id = ?""",
        (question_id,),
    )[0][0]


def log(action, details, decision, result):
    """Keep a record of what Wisp did, was refused, or was told not to do. Stays when a chat is deleted."""
    values = (action, details[:2000], decision, result[:500])
    _run("INSERT INTO activity (action, details, decision, result) VALUES (?, ?, ?, ?)", values)


def activity():
    rows, _ = _run("SELECT time, action, details, decision, result FROM activity ORDER BY id DESC LIMIT 200")
    return [dict(zip(("time", "action", "details", "decision", "result"), row)) for row in rows]


def settings():
    """What the user chose in Settings, apart from the creature."""
    return {**SETTINGS, **dict(_run("SELECT name, value FROM settings")[0])}


def save_setting(name, value):
    _run("INSERT OR REPLACE INTO settings (name, value) VALUES (?, ?)", (name, value))


def apps_used():
    return dict(_run("SELECT name, used FROM apps")[0])


def save_app_used(name, moment):
    _run("INSERT OR REPLACE INTO apps (name, used) VALUES (?, ?)", (name, moment))


def companion():
    """The creature's saved size, place and choices."""
    return {name: json.loads(value) for name, value in _run("SELECT name, value FROM companion")[0]}


def save_companion(name, value):
    _run("INSERT OR REPLACE INTO companion (name, value) VALUES (?, ?)", (name, json.dumps(value)))
