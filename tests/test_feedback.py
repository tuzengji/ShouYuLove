import importlib.util
import json
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVER = ROOT / "deploy/feedback/server.py"
spec = importlib.util.spec_from_file_location("feedback_server", SERVER)
feedback = importlib.util.module_from_spec(spec)
spec.loader.exec_module(feedback)
ORIGIN = "https://shouyulove.cn"


class BoardTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "feedback.sqlite"
        self.board = feedback.Board(self.path)
        self.addCleanup(self.board.db.close)
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), feedback.handler(self.board, {ORIGIN}))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.address = f"http://127.0.0.1:{self.server.server_address[1]}{feedback.ROUTE}"

    def call(self, body=None, *, query="", origin=ORIGIN, kind="application/json", address="203.0.113.7", method=None):
        headers = {"X-Real-IP": address}
        if body is not None:
            headers["Content-Type"] = kind
            if origin:
                headers["Origin"] = origin
        data = None if body is None else (body if isinstance(body, bytes) else json.dumps(body).encode())
        request = urllib.request.Request(self.address + query, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return response.status, json.loads(response.read() or b"null"), response.headers
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read() or b"null"), error.headers

    def test_a_message_is_public_at_once_signed_or_not(self):
        self.assertEqual(self.call()[1], {"messages": [], "more": False, "total": 0})
        status, first, _ = self.call({"name": "", "text": "页面很好看"})
        self.assertEqual((status, first["name"], first["text"]), (201, "", "页面很好看"))
        self.assertEqual(self.call({"name": " 小 明 ", "text": "想要一个搜索"})[1]["name"], "小 明")
        status, page, headers = self.call()
        self.assertEqual([message["text"] for message in page["messages"]], ["想要一个搜索", "页面很好看"])
        self.assertEqual(set(page["messages"][0]), {"id", "time", "name", "text"})
        self.assertEqual((headers["Cache-Control"], headers["Content-Type"]), ("no-store", "application/json; charset=utf-8"))

    def test_text_is_tidied_and_markup_is_only_ever_text(self):
        sent = "  <script>alert(1)</script>\r\n\r\n\r\n\r\n第二段‮​\x00\t尾  "
        stored = self.call({"name": "a\nb", "text": sent})[1]
        self.assertEqual(stored["text"], "<script>alert(1)</script>\n\n第二段 尾")
        self.assertEqual(stored["name"], "a b")
        self.assertEqual(self.call({"text": "一家人 👨‍👩‍👧 都在"})[1]["text"], "一家人 👨‍👩‍👧 都在")

    def test_empty_long_and_malformed_messages_are_refused(self):
        for body, expected in [({"text": "   \n "}, (400, "empty")), ({"text": "长" * 501}, (400, "long")),
                               ({"text": "好", "name": "名" * 21}, (400, "long")), ({"text": 5}, (400, "bad")),
                               (["好"], (400, "bad")), (b"{", (400, "bad")), (b"x" * 5000, (413, "long"))]:
            status, answer, _ = self.call(body)
            self.assertEqual((status, answer["error"]), expected, body)
        self.assertEqual(self.call({"text": "长" * 500})[0], 201)
        self.assertEqual(self.call()[1]["total"], 1)

    def test_only_the_sites_own_pages_may_post(self):
        for options in ({"origin": "https://example.com"}, {"origin": None}, {"kind": "text/plain"},
                        {"kind": "application/x-www-form-urlencoded"}):
            status, answer, _ = self.call({"text": "好"}, **options)
            self.assertIn(status, (403, 415), options)
            self.assertEqual(answer["error"], "bad")
        self.assertEqual(self.call(method="DELETE")[0], 405)
        self.assertEqual(self.call()[1]["total"], 0)

    def test_one_writer_is_slowed_without_slowing_others(self):
        for index in range(3):
            self.assertEqual(self.call({"text": f"第 {index} 条"})[0], 201)
        status, answer, _ = self.call({"text": "第 3 条"})
        self.assertEqual((status, answer["error"]), (429, "slow"))
        self.assertEqual(self.call({"text": "第 3 条"}, address="203.0.113.8")[0], 201)
        # One IPv6 /64 is one writer; a repeated message is refused as such.
        self.assertEqual(self.call({"text": "v6"}, address="2001:db8:1:2::1")[0], 201)
        self.assertEqual(self.call({"text": "v6"}, address="2001:db8:1:2:ffff::9")[1]["error"], "same")
        self.assertEqual(self.call({"text": "v6"}, address="2001:db8:1:3::1")[0], 201)

    def test_limits_reopen_with_time_and_cap_the_whole_board(self):
        now = 1_800_000_000
        for index in range(3):
            self.board.add("", f"早 {index}", "198.51.100.1", now=now)
        with self.assertRaises(feedback.Refused):
            self.board.add("", "早 3", "198.51.100.1", now=now + 599)
        self.board.add("", "早 3", "198.51.100.1", now=now + 601)
        for index in range(feedback.BOARD_LIMITS[0][1] - 4):
            self.board.add("", "人", f"198.51.{index // 250}.{index % 250 + 2}", now=now + 700)
        with self.assertRaises(feedback.Refused) as refused:
            self.board.add("", "再来一条", "192.0.2.200", now=now + 700)
        self.assertEqual((refused.exception.status, refused.exception.code), (429, "busy"))

    def test_pages_run_newest_first_and_never_store_the_address(self):
        for index in range(feedback.PAGE + 5):
            self.board.add("", f"第 {index} 条", f"192.0.2.{index}")
        first = self.call()[1]
        self.assertEqual((len(first["messages"]), first["more"], first["total"]), (feedback.PAGE, True, feedback.PAGE + 5))
        rest = self.call(query=f"?before={first['messages'][-1]['id']}")[1]
        self.assertEqual(([message["text"] for message in rest["messages"]], rest["more"]),
                         ([f"第 {index} 条" for index in range(4, -1, -1)], False))
        self.assertEqual(self.call(query="?before=abc")[0], 400)
        self.assertNotIn(b"192.0.2.", self.path.read_bytes())
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.assertEqual((self.path.parent / "secret.key").stat().st_mode & 0o777, 0o600)

    def test_the_owner_can_hide_restore_and_remove_messages(self):
        ids = [self.board.add("", text, address)["id"] for text, address in
               [("留下", "192.0.2.1"), ("广告一", "192.0.2.66"), ("广告二", "192.0.2.66"), ("也留下", "192.0.2.2")]]
        manage = lambda *arguments: subprocess.run([sys.executable, "-B", str(SERVER), arguments[0], "--db", str(self.path),
                                                    *map(str, arguments[1:])], check=True, capture_output=True, text=True).stdout
        shown = lambda: [message["text"] for message in self.call()[1]["messages"]]
        self.assertIn("hide-writer: 2 message(s)", manage("hide-writer", ids[1]))
        self.assertEqual(shown(), ["也留下", "留下"])
        self.assertIn("[hidden] ", manage("list", "--all"))
        self.assertNotIn("广告", manage("list"))
        manage("show", ids[2])
        self.assertEqual(shown(), ["也留下", "广告二", "留下"])
        manage("delete", ids[2], ids[1])
        self.assertIn("2 on the board, 0 hidden", manage("list", "--all"))


if __name__ == "__main__":
    unittest.main()
