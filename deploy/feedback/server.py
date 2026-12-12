#!/usr/bin/env python3
"""The homepage message board: anyone may leave a message, signed or not, and everyone can read them.

    server.py serve --db PATH [--port 8770] [--origin https://shouyulove.cn ...]
    server.py list --db PATH [--all] [--limit 30]      # newest first; hidden ones are marked
    server.py hide --db PATH ID [ID ...]               # take messages off the board (kept in the database)
    server.py show --db PATH ID [ID ...]               # put them back
    server.py hide-writer --db PATH ID                 # hide everything written from the same place as message ID
    server.py delete --db PATH ID [ID ...]             # remove for good

It listens on loopback only; Nginx passes it `= /__syl/feedback` with the reader's address in X-Real-IP.
No account, no cookie. A writer is told apart only by a keyed hash of the network address, which is what
the rate limits and `hide-writer` use; the address itself is never stored.
"""

import argparse
import hashlib
import hmac
import ipaddress
import json
import os
import re
import sqlite3
import threading
import time
import unicodedata
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

ROUTE = "/__syl/feedback"
ORIGINS = ("https://shouyulove.cn", "https://www.shouyulove.cn")
TEXT_LIMIT = 500
NAME_LIMIT = 20
PAGE = 20
BODY_LIMIT = 4096
# (seconds, messages): how much one writer may post, and how much the whole board accepts from everyone.
WRITER_LIMITS = ((600, 3), (86400, 12))
BOARD_LIMITS = ((3600, 60), (86400, 300))
INVISIBLE = re.compile("[­​‎‏‪-‮⁠-⁤⁦-⁩﻿]")
SCHEMA = """
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created INTEGER NOT NULL,
    name TEXT NOT NULL DEFAULT '',
    text TEXT NOT NULL,
    writer TEXT NOT NULL,
    hidden INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS messages_writer ON messages (writer, created);
"""


class Refused(Exception):
    """A request the board turns down: (HTTP status, a short code the page has words for)."""

    def __init__(self, status, code):
        super().__init__(code)
        self.status, self.code = status, code


def readable(value, *, lines):
    """Keep what a person typed and drop what only a machine would send: control characters, invisible
    spacing and text-direction overrides (the joiners inside emoji stay), stray whitespace at the ends,
    and more than one blank line in a row."""
    if not isinstance(value, str):
        raise Refused(400, "bad")
    value = unicodedata.normalize("NFC", value.replace("\r\n", "\n").replace("\r", "\n"))
    kept = []
    for char in value:
        if char == "\n" and lines:
            kept.append(char)
        elif char in "\n\t":
            kept.append(" ")
        elif unicodedata.category(char) in ("Cc", "Cs", "Zl", "Zp") or INVISIBLE.match(char):
            continue
        else:
            kept.append(char)
    value = "".join(kept)
    if not lines:
        return re.sub(r"\s+", " ", value).strip()
    value = "\n".join(line.rstrip() for line in value.split("\n"))
    return re.sub(r"\n{3,}", "\n\n", value).strip()


class Board:
    def __init__(self, path):
        self.path = Path(path)
        self.lock = threading.Lock()
        self.db = sqlite3.connect(self.path, check_same_thread=False, timeout=10)
        self.db.executescript(SCHEMA)
        self.db.commit()
        os.chmod(self.path, 0o600)
        self.key = self.secret()

    def secret(self):
        path = self.path.with_name("secret.key")
        if not path.exists():
            descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(os.urandom(32))
        return path.read_bytes()

    def writer(self, address):
        """One household shares an IPv6 /64, so that is what counts as one writer."""
        try:
            parsed = ipaddress.ip_address(address)
            if parsed.version == 6:
                parsed = ipaddress.ip_network(f"{parsed}/64", strict=False).network_address
            address = str(parsed)
        except ValueError:
            pass
        return hmac.new(self.key, address.encode(), hashlib.sha256).hexdigest()[:24]

    def page(self, before=None):
        with self.lock:
            rows = self.db.execute(
                "SELECT id, created, name, text FROM messages WHERE hidden = 0 AND id < ? ORDER BY id DESC LIMIT ?",
                (before or 1 << 62, PAGE + 1)).fetchall()
            total = self.db.execute("SELECT count(*) FROM messages WHERE hidden = 0").fetchone()[0]
        return {"messages": [dict(zip(("id", "time", "name", "text"), row)) for row in rows[:PAGE]],
                "more": len(rows) > PAGE, "total": total}

    def add(self, name, text, address, now=None):
        name, text = readable(name, lines=False), readable(text, lines=True)
        if not text:
            raise Refused(400, "empty")
        if len(text) > TEXT_LIMIT or len(name) > NAME_LIMIT:
            raise Refused(400, "long")
        now = int(time.time() if now is None else now)
        writer = self.writer(address)
        count = lambda where, *values: self.db.execute("SELECT count(*) FROM messages WHERE " + where, values).fetchone()[0]
        with self.lock:
            if count("writer = ? AND text = ? AND created > ?", writer, text, now - 86400):
                raise Refused(409, "same")
            if any(count("writer = ? AND created > ?", writer, now - span) >= most for span, most in WRITER_LIMITS):
                raise Refused(429, "slow")
            if any(count("created > ?", now - span) >= most for span, most in BOARD_LIMITS):
                raise Refused(429, "busy")
            cursor = self.db.execute("INSERT INTO messages (created, name, text, writer) VALUES (?, ?, ?, ?)",
                                     (now, name, text, writer))
            self.db.commit()
        return {"id": cursor.lastrowid, "time": now, "name": name, "text": text}


def handler(board, origins):
    class Handler(BaseHTTPRequestHandler):
        server_version = "SylFeedback"
        sys_version = ""
        timeout = 10

        def log_message(self, *arguments):
            pass

        def reply(self, status, body=None):
            data = b"" if body is None else json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)

        def refuse(self, status, code):
            self.close_connection = True
            self.reply(status, {"error": code})

        def do_GET(self):
            url = urlsplit(self.path)
            if url.path != ROUTE:
                return self.refuse(404, "bad")
            before = parse_qs(url.query).get("before", [""])[0]
            if before and not re.fullmatch(r"[1-9]\d{0,15}", before):
                return self.refuse(400, "bad")
            self.reply(200, board.page(int(before) if before else None))

        def do_POST(self):
            if urlsplit(self.path).path != ROUTE:
                return self.refuse(404, "bad")
            # Only the site's own pages may post, and only as JSON, which another site's form cannot send.
            if self.headers.get("Origin") not in origins:
                return self.refuse(403, "bad")
            if self.headers.get("Content-Type", "").split(";")[0].strip().lower() != "application/json":
                return self.refuse(415, "bad")
            try:
                length = int(self.headers.get("Content-Length", ""))
            except ValueError:
                return self.refuse(411, "bad")
            if not 0 < length <= BODY_LIMIT:
                return self.refuse(413, "long")
            try:
                sent = json.loads(self.rfile.read(length).decode("utf-8"))
                if not isinstance(sent, dict):
                    raise ValueError
                address = self.headers.get("X-Real-IP") or self.client_address[0]
                self.reply(201, board.add(sent.get("name", ""), sent.get("text", ""), address))
            except Refused as refused:
                self.refuse(refused.status, refused.code)
            except (ValueError, UnicodeDecodeError):
                self.refuse(400, "bad")

        def do_HEAD(self):
            self.refuse(405, "bad")

        do_PUT = do_DELETE = do_PATCH = do_OPTIONS = do_HEAD

    return Handler


def serve(arguments):
    board = Board(arguments.db)
    server = ThreadingHTTPServer(("127.0.0.1", arguments.port), handler(board, set(arguments.origin or ORIGINS)))
    server.daemon_threads = True
    print(f"Message board on http://127.0.0.1:{arguments.port}{ROUTE}", flush=True)
    server.serve_forever()


def manage(arguments):
    db = sqlite3.connect(arguments.db, timeout=10)
    if arguments.command == "list":
        rows = db.execute("SELECT id, created, hidden, writer, name, text FROM messages"
                          + ("" if arguments.all else " WHERE hidden = 0") + " ORDER BY id DESC LIMIT ?", (arguments.limit,))
        for number, created, hidden, writer, name, text in rows:
            when = time.strftime("%Y-%m-%d %H:%M", time.localtime(created))
            print(f"#{number}  {when}  {'[hidden] ' if hidden else ''}{name or '(anonymous)'}  writer {writer[:8]}")
            print("    " + text.replace("\n", "\n    "))
        visible, hidden = db.execute("SELECT coalesce(sum(hidden = 0), 0), coalesce(sum(hidden), 0) FROM messages").fetchone()
        print(f"{visible} on the board, {hidden} hidden")
        return
    marks = ",".join("?" * len(arguments.ids))
    if arguments.command == "hide-writer":
        changed = db.execute("UPDATE messages SET hidden = 1 WHERE writer = (SELECT writer FROM messages WHERE id = ?)",
                             arguments.ids).rowcount
    elif arguments.command == "delete":
        changed = db.execute(f"DELETE FROM messages WHERE id IN ({marks})", arguments.ids).rowcount
    else:
        changed = db.execute(f"UPDATE messages SET hidden = ? WHERE id IN ({marks})",
                             [int(arguments.command == "hide"), *arguments.ids]).rowcount
    db.commit()
    print(f"{arguments.command}: {changed} message(s)")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("serve", "list", "hide", "show", "hide-writer", "delete"):
        command = commands.add_parser(name)
        command.add_argument("--db", required=True)
        if name == "serve":
            command.add_argument("--port", type=int, default=8770)
            command.add_argument("--origin", action="append", help="a page origin allowed to post (default: the site's own)")
        elif name == "list":
            command.add_argument("--all", action="store_true", help="include hidden messages")
            command.add_argument("--limit", type=int, default=30)
        else:
            command.add_argument("ids", type=int, nargs=1 if name == "hide-writer" else "+", metavar="ID")
    arguments = parser.parse_args()
    serve(arguments) if arguments.command == "serve" else manage(arguments)


if __name__ == "__main__":
    main()
