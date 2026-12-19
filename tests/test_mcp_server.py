"""MCP 서버(stdio JSON-RPC) 테스트."""
import copy
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from endfield_factory import mcp_server as M  # noqa: E402

from test_helpers import BASE  # noqa: E402

OK = str(ROOT / "examples" / "canyon_demo_ok.json")
FAIL = str(ROOT / "examples" / "canyon_demo_fail.json")


def text(res):
    return res["content"][0]["text"]


class TestProtocol(unittest.TestCase):
    def test_initialize_and_list(self):
        r = M.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                      "params": {"protocolVersion": "2024-11-05", "capabilities": {}}})
        self.assertEqual(r["result"]["protocolVersion"], "2024-11-05")
        self.assertIn("tools", r["result"]["capabilities"])
        self.assertIsNone(M.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}))
        names = [t["name"] for t in M.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})["result"]["tools"]]
        self.assertEqual(names, ["rates", "validate", "ports", "route", "poles", "split", "insert", "draft", "guide", "render"])

    def test_unknown_version_and_method(self):
        r = M.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "1999"}})
        self.assertEqual(r["result"]["protocolVersion"], M.PROTOCOL_VERSIONS[0])
        self.assertEqual(M.handle({"jsonrpc": "2.0", "id": 3, "method": "nope"})["error"]["code"], -32601)

    def test_serve_lines(self):
        inp = io.StringIO('{"jsonrpc":"2.0","id":1,"method":"ping"}\n\nnot json\n'
                          '{"jsonrpc":"2.0","method":"notifications/initialized"}\n')
        out = io.StringIO()
        M.serve(inp, out)
        lines = [json.loads(x) for x in out.getvalue().splitlines()]
        self.assertEqual(lines[0], {"jsonrpc": "2.0", "id": 1, "result": {}})
        self.assertEqual(lines[1]["error"]["code"], -32700)
        self.assertEqual(len(lines), 2)


class TestTools(unittest.TestCase):
    def test_validate(self):
        r = M.call_tool("validate", {"layout": OK})
        self.assertFalse(r["isError"])
        self.assertIn("cost", text(r))
        r = M.call_tool("validate", {"layout": FAIL, "json": True})
        self.assertFalse(r["isError"])  # 검증 실패는 정상 결과
        self.assertFalse(json.loads(text(r))["ok"])

    def test_bad_args(self):
        self.assertTrue(M.call_tool("validate", {})["isError"])
        self.assertTrue(M.call_tool("validate", {"layout": OK, "bogus": 1})["isError"])
        self.assertTrue(M.call_tool("nope", {})["isError"])
        r = M.call_tool("validate", {"layout": "/없는/파일.json"})
        self.assertTrue(r["isError"])
        self.assertIn("FileNotFoundError", text(r))

    def test_rates(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "r.json")
            r = M.call_tool("rates", {"region": "4번 협곡", "target": ["페리움 부품=30"], "save_json": p})
            self.assertFalse(r["isError"])
            self.assertIn("JSON 저장", text(r))
            self.assertEqual(json.loads(Path(p).read_text(encoding="utf-8"))["status"], "optimal")

    def test_build_with_tools(self):
        """ports → route(add) → poles(add) → validate → guide 를 도구로만 수행."""
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "lay.json")
            Path(p).write_text(json.dumps(copy.deepcopy(BASE), ensure_ascii=False), encoding="utf-8")
            r = M.call_tool("ports", {"layout": p, "uid": "F1", "json": True})
            self.assertFalse(r["isError"])
            self.assertTrue(all(x["uid"] == "F1" for x in json.loads(text(r))))
            for a in ({"from": "edge", "to": "F1:0", "item": "페리움 광석", "rate": 30},
                      {"from": "F1:3", "to": "P1:1", "item": "페리움 조각"},
                      {"from": "P1:4", "to": "edge", "item": "페리움 부품"}):
                r = M.call_tool("route", {"layout": p, "add": True, **a})
                self.assertFalse(r["isError"], text(r))
            self.assertFalse(M.call_tool("poles", {"layout": p, "add": True})["isError"])
            r = M.call_tool("validate", {"layout": p, "json": True})
            self.assertTrue(json.loads(text(r))["ok"], text(r))
            g = os.path.join(d, "g.html")
            self.assertFalse(M.call_tool("guide", {"layout": p, "out": g})["isError"])
            self.assertTrue(Path(g).read_text(encoding="utf-8").startswith("<!DOCTYPE html>"))

    def test_route_failure_is_error(self):
        r = M.call_tool("route", {"layout": OK, "from": "없음:0", "to": "edge"})
        self.assertTrue(r["isError"])

    def test_relative_path_uses_project_dir(self):
        old = os.environ.get("CLAUDE_PROJECT_DIR")
        os.environ["CLAUDE_PROJECT_DIR"] = str(ROOT)
        try:
            self.assertFalse(M.call_tool("validate", {"layout": "examples/canyon_demo_ok.json"})["isError"])
        finally:
            if old is None:
                del os.environ["CLAUDE_PROJECT_DIR"]
            else:
                os.environ["CLAUDE_PROJECT_DIR"] = old


class TestStdio(unittest.TestCase):
    def test_subprocess_roundtrip(self):
        """플러그인과 같은 방식(PYTHONPATH=src, -m)으로 띄워 도구 호출."""
        reqs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize",
                 "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                            "clientInfo": {"name": "t", "version": "0"}}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                 "params": {"name": "validate", "arguments": {"layout": OK}}}]
        env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "PYTHONIOENCODING": "utf-8"}
        p = subprocess.run([sys.executable, "-m", "endfield_factory.mcp_server"], cwd=tempfile.gettempdir(),
                           input="".join(json.dumps(r, ensure_ascii=False) + "\n" for r in reqs),
                           capture_output=True, text=True, encoding="utf-8", env=env, timeout=60)
        out = [json.loads(x) for x in p.stdout.splitlines()]
        self.assertEqual([o["id"] for o in out], [1, 2], p.stderr)
        self.assertIn("검증 통과", text(out[1]["result"]))


if __name__ == "__main__":
    unittest.main()
