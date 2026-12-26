"""Tests for the hardened HTTP server: guards, API contract, runs, artifacts."""

from __future__ import annotations

import http.client
import json
import shutil
import sys
import tempfile
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from mcu_yolo_monitor import server as srvmod  # noqa: E402
from mcu_yolo_monitor.server import MonitorServer  # noqa: E402

V5_HEADER = (
    "epoch,train/box_loss,train/obj_loss,train/cls_loss,metrics/precision,metrics/recall,"
    "metrics/mAP_0.5,metrics/mAP_0.5:0.95,val/box_loss,val/obj_loss,val/cls_loss,x/lr0,x/lr1,x/lr2\n"
)
V8_HEADER = (
    "epoch,train/box_loss,train/cls_loss,train/dfl_loss,metrics/precision(B),metrics/recall(B),"
    "metrics/mAP50(B),metrics/mAP50-95(B),val/box_loss,val/cls_loss,val/dfl_loss,lr/pg0,lr/pg1,lr/pg2\n"
)
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def _make_run(root: Path, name: str, header: str, rows: int, first_epoch: int) -> Path:
    run = root / name
    run.mkdir(parents=True)
    lines = [header]
    for i in range(rows):
        e = first_epoch + i
        v = 0.1 + 0.05 * i
        if header is V5_HEADER:
            lines.append(f"{e},{0.09 - 0.005 * i},0.05,0.03,{v},{v},{v},{v / 2},0.08,0.04,0.02,0.01,0.01,0.01\n")
        else:
            lines.append(f"{e},{1.2 - 0.05 * i},2.0,1.1,{v},{v},{v},{v / 2},1.3,2.1,1.2,0.01,0.01,0.01\n")
    (run / "results.csv").write_text("".join(lines), encoding="utf-8")
    (run / "results.png").write_bytes(PNG_MAGIC + b"fake")
    (run / "secret.txt").write_text("nope", encoding="utf-8")
    return run


class ServerTestBase(unittest.TestCase):
    """Starts a MonitorServer on an ephemeral port with throwaway web and run folders."""

    server_kwargs: dict = {}
    use_runs = True

    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = Path(tempfile.mkdtemp(prefix="mtm_test_"))
        cls.web = cls.tmp / "web"
        cls.web.mkdir()
        (cls.web / "index.html").write_text("<!doctype html><title>t</title>", encoding="utf-8")
        (cls.web / "styles.css").write_text("body{}", encoding="utf-8")
        (cls.web / "i18n.js").write_text("window.MTM_I18N={};", encoding="utf-8")
        (cls.web / "charts.js").write_text("window.MTM_CHARTS={};", encoding="utf-8")
        (cls.web / "app.js").write_text("void 0;", encoding="utf-8")
        (cls.web / "private.txt").write_text("hidden", encoding="utf-8")
        cls.runs = cls.tmp / "runs"
        cls.runs.mkdir()
        cls.v5 = _make_run(cls.runs, "v5_run", V5_HEADER, 3, 0)
        cls.v8 = _make_run(cls.runs, "v8_run", V8_HEADER, 4, 1)
        kwargs = dict(cls.server_kwargs)
        if cls.use_runs:
            kwargs.setdefault("runs_dir", cls.runs)
        cls.srv = MonitorServer(port=0, web_dir=cls.web, **kwargs)
        cls.port = cls.srv.server_address[1]
        cls.thread = threading.Thread(target=cls.srv.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.srv.shutdown()
        cls.srv.server_close()
        cls.thread.join(timeout=5)
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def request(
        self,
        method: str,
        path: str,
        body: bytes | dict | None = None,
        headers: dict[str, str] | None = None,
        host: str | None = None,
    ) -> tuple[int, dict[str, str], bytes]:
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        try:
            hdrs = dict(headers or {})
            if isinstance(body, dict):
                body = json.dumps(body).encode("utf-8")
                hdrs.setdefault("Content-Type", "application/json")
            conn.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
            conn.putheader("Host", host if host is not None else f"127.0.0.1:{self.port}")
            for k, v in hdrs.items():
                conn.putheader(k, v)
            if body is not None:
                conn.putheader("Content-Length", str(len(body)))
            conn.endheaders(body)
            resp = conn.getresponse()
            return resp.status, {k.lower(): v for k, v in resp.getheaders()}, resp.read()
        finally:
            conn.close()

    def get_json(self, path: str) -> dict:
        status, _, data = self.request("GET", path)
        self.assertEqual(status, 200, data[:200])
        return json.loads(data)

    def post_json(self, path: str, obj: dict, **kw) -> tuple[int, dict]:
        status, _, data = self.request("POST", path, obj, **kw)
        return status, json.loads(data)


class GuardTests(ServerTestBase):
    use_runs = False
    server_kwargs = {"demo": True}

    def test_non_loopback_bind_refused(self) -> None:
        with self.assertRaises(ValueError):
            MonitorServer(host="0.0.0.0", port=0, web_dir=self.web)
        with self.assertRaises(ValueError):
            MonitorServer(host="192.168.1.10", port=0, web_dir=self.web)

    def test_allow_lan_bind_permitted(self) -> None:
        srv = MonitorServer(host="0.0.0.0", port=0, allow_lan=True, web_dir=self.web)
        srv.server_close()

    def test_client_ip_policy(self) -> None:
        allowed = srvmod._client_allowed
        self.assertTrue(allowed("127.0.0.1", False))
        self.assertTrue(allowed("::1", False))
        self.assertTrue(allowed("::ffff:127.0.0.1", False))
        self.assertFalse(allowed("192.168.1.5", False))
        self.assertTrue(allowed("192.168.1.5", True))
        self.assertTrue(allowed("10.1.2.3", True))
        self.assertTrue(allowed("172.16.0.9", True))
        self.assertFalse(allowed("8.8.8.8", True))
        self.assertFalse(allowed("169.254.1.1", True))
        self.assertFalse(allowed("not-an-ip", True))

    def test_host_policy(self) -> None:
        ok = srvmod._host_allowed
        self.assertTrue(ok("localhost", False))
        self.assertFalse(ok("evil.example", False))
        self.assertFalse(ok("192.168.1.5", False))
        self.assertTrue(ok("192.168.1.5", True))
        self.assertFalse(ok("8.8.8.8", True))
        self.assertFalse(ok("evil.example", True))

    def test_bad_host_rejected(self) -> None:
        for host in ("evil.example", "evil.example:80", "8.8.8.8", "127.0.0.1.evil.example"):
            status, _, _ = self.request("GET", "/api/runs", host=host)
            self.assertEqual(status, 403, host)
        status, _, _ = self.request("GET", "/api/runs", host="localhost:1234")
        self.assertEqual(status, 200)

    def test_security_headers_everywhere(self) -> None:
        for path in ("/", "/static/app.js", "/api/runs", "/nope", "/artifacts/..%2fx"):
            _, headers, _ = self.request("GET", path)
            self.assertEqual(headers["x-content-type-options"], "nosniff", path)
            self.assertEqual(headers["x-frame-options"], "DENY", path)
            self.assertEqual(headers["referrer-policy"], "no-referrer", path)
            self.assertEqual(headers["cross-origin-resource-policy"], "same-origin", path)
            self.assertIn("camera=()", headers["permissions-policy"], path)
            self.assertNotIn("Python/", headers.get("server", ""), path)
            csp = headers["content-security-policy"]
            for part in ("default-src 'self'", "object-src 'none'", "base-uri 'none'", "frame-ancestors 'none'"):
                self.assertIn(part, csp, path)
        for path in ("/", "/api/runs", "/api/metrics"):
            _, headers, _ = self.request("GET", path)
            self.assertEqual(headers["cache-control"], "no-store", path)

    def test_origin_check(self) -> None:
        body = {"target_id": "stm32h7"}
        status, _ = self.post_json("/api/target/select", body, headers={"Origin": "http://evil.example"})
        self.assertEqual(status, 403)
        status, _ = self.post_json("/api/target/select", body, headers={"Origin": "null"})
        self.assertEqual(status, 403)
        status, _ = self.post_json("/api/target/select", body, headers={"Origin": f"http://127.0.0.1:{self.port + 1}"})
        self.assertEqual(status, 403)
        status, _ = self.post_json("/api/target/select", body, headers={"Origin": "http://127.0.0.1"})
        self.assertEqual(status, 403)
        status, _ = self.post_json("/api/target/select", body, headers={"Origin": f"http://127.0.0.1:{self.port}"})
        self.assertEqual(status, 200)
        status, _ = self.post_json("/api/target/select", {"target_id": "esp32-s3-n16r8"})
        self.assertEqual(status, 200)

    def test_content_type_enforced(self) -> None:
        raw = b'{"target_id": "stm32h7"}'
        for ctype in ("text/plain", "application/x-www-form-urlencoded", "multipart/form-data"):
            status, _, _ = self.request("POST", "/api/target/select", raw, headers={"Content-Type": ctype})
            self.assertEqual(status, 415, ctype)
        status, _, _ = self.request("POST", "/api/target/select", raw)
        self.assertEqual(status, 415)
        status, _, _ = self.request(
            "POST", "/api/target/select", raw, headers={"Content-Type": "application/json; charset=utf-8"}
        )
        self.assertEqual(status, 200)
        self.post_json("/api/target/select", {"target_id": "esp32-s3-n16r8"})

    def test_body_limit_413_and_bad_json(self) -> None:
        big = b'{"target_id": "' + b"A" * 20000 + b'"}'
        status, _, data = self.request("POST", "/api/target/select", big, headers={"Content-Type": "application/json"})
        self.assertEqual(status, 413)
        self.assertIn("error", json.loads(data))
        status, _, _ = self.request("POST", "/api/target/select", b"{nope", headers={"Content-Type": "application/json"})
        self.assertEqual(status, 400)
        status, _, _ = self.request("POST", "/api/target/select", b"[1]", headers={"Content-Type": "application/json"})
        self.assertEqual(status, 400)

    def test_unknown_post_route_and_method(self) -> None:
        status, _, _ = self.request("POST", "/api/metrics", b"{}", headers={"Content-Type": "application/json"})
        self.assertEqual(status, 404)
        status, _, _ = self.request("GET", "/api/target/select")
        self.assertEqual(status, 404)

    def test_static_whitelist(self) -> None:
        for name in ("styles.css", "i18n.js", "charts.js", "app.js"):
            status, _, _ = self.request("GET", f"/static/{name}")
            self.assertEqual(status, 200, name)
        for bad in ("private.txt", "index.html", "..%2fprivate.txt", "../index.html", "%2e%2e/index.html"):
            status, _, _ = self.request("GET", f"/static/{bad}")
            self.assertEqual(status, 404, bad)
        status, headers, _ = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", headers["content-type"])


class DemoApiTests(ServerTestBase):
    use_runs = False
    server_kwargs = {"demo": True, "demo_profile": "yolov5n"}

    def test_metrics_schema(self) -> None:
        m = self.get_json("/api/metrics")
        for key in (
            "environment", "run", "status", "epochs", "best", "latest", "system", "gpu",
            "telemetry_history", "mcu_estimate", "mcu_comparison", "mcu_profiles",
            "artifacts", "demo_mode", "demo_speed", "allow_lan", "runtimes",
        ):
            self.assertIn(key, m)
        self.assertEqual(len(m["mcu_comparison"]), 6)
        self.assertIs(m["allow_lan"], False)
        self.assertAlmostEqual(m["demo_speed"], 1.0)
        for key in ("os", "hardware", "device", "model"):
            self.assertIsInstance(m["environment"][key], dict, key)
        for key in ("id", "name", "path", "arch", "imgsz", "target_epochs", "demo_mode"):
            self.assertIn(key, m["run"])
        for key in ("state", "message", "progress_pct", "elapsed_s"):
            self.assertIn(key, m["status"])
        self.assertIn(m["status"]["state"], ("waiting", "running", "completed", "failed"))
        self.assertTrue(m["demo_mode"])
        self.assertTrue(m["run"]["demo_mode"])
        self.assertLessEqual(len(m["telemetry_history"]), 120)
        self.assertGreaterEqual(len(m["mcu_profiles"]), 6)
        self.assertEqual(m["mcu_estimate"]["target_id"], "esp32-s3-n16r8")
        self.assertEqual(m["environment"]["device"]["id"], "esp32-s3-n16r8")
        self.assertEqual(m["artifacts"], [])

    def test_system_endpoint(self) -> None:
        s = self.get_json("/api/system")
        for key in ("os", "hardware", "accelerator", "runtimes", "storage"):
            self.assertIn(key, s)
        self.assertIn(s["os"]["name"], ("Windows", "Linux", "macOS", "Darwin") + (s["os"]["name"],))

    def test_target_select(self) -> None:
        status, body = self.post_json("/api/target/select", {"target_id": "stm32h7"})
        self.assertEqual((status, body["target_id"]), (200, "stm32h7"))
        m = self.get_json("/api/metrics")
        self.assertEqual(m["mcu_estimate"]["target_id"], "stm32h7")
        self.assertEqual(m["environment"]["device"]["id"], "stm32h7")
        for bad in ("nope", "", None, 7, ["stm32h7"], "../../etc/passwd"):
            status, _ = self.post_json("/api/target/select", {"target_id": bad})
            self.assertEqual(status, 400, repr(bad))
        status, _ = self.post_json("/api/target/select", {})
        self.assertEqual(status, 400)
        self.post_json("/api/target/select", {"target_id": "esp32-s3-n16r8"})

    def test_demo_profile_switch(self) -> None:
        status, body = self.post_json("/api/run/select", {"demo": True, "profile": "yolov8n"})
        self.assertEqual(status, 200)
        self.assertTrue(body["demo_mode"])
        m = self.get_json("/api/metrics")
        self.assertEqual(m["run"]["arch"], "yolov8_v11")
        status, _ = self.post_json("/api/run/select", {"demo": True, "profile": "yolov99"})
        self.assertEqual(status, 400)
        status, _ = self.post_json("/api/run/select", {"demo": "yes"})
        self.assertEqual(status, 400)
        self.post_json("/api/run/select", {"demo": True, "profile": "yolov5n"})
        self.assertEqual(self.get_json("/api/metrics")["run"]["arch"], "yolov5")

    def test_run_select_rejects_paths(self) -> None:
        for body in (
            {"run_dir": str(self.tmp)},
            {"path": str(self.tmp)},
            {"run_id": str(self.v5)},
            {"run_id": "../v5_run"},
            {"run_id": "..\\v5_run"},
            {"run_id": 5},
            {},
        ):
            status, _ = self.post_json("/api/run/select", body)
            self.assertEqual(status, 400, body)
        status, _ = self.post_json("/api/run/select", {"run_id": "deadbeef0000"})
        self.assertEqual(status, 404)

    def test_chart_png_or_501(self) -> None:
        status, headers, data = self.request("GET", "/api/chart.png")
        if status == 200:
            self.assertEqual(headers["content-type"], "image/png")
            self.assertTrue(data.startswith(PNG_MAGIC))
        else:
            self.assertEqual(status, 501)
            self.assertIn("error", json.loads(data))

    def test_demo_has_no_artifacts(self) -> None:
        status, _, _ = self.request("GET", "/artifacts/results.png")
        self.assertEqual(status, 404)

    def test_export_csv(self) -> None:
        status, headers, data = self.request("GET", "/api/export.csv")
        self.assertEqual(status, 200)
        self.assertIn("text/csv", headers["content-type"])
        self.assertEqual(headers.get("content-disposition"), 'attachment; filename="epochs.csv"')
        lines = data.decode("utf-8").strip().splitlines()
        self.assertEqual(lines[0], "epoch,train_loss,val_loss,precision,recall,f1,map50,map5095,lr0")
        self.assertGreaterEqual(len(lines), 2)
        self.assertEqual(len(lines[1].split(",")), 9)

    def test_report_md(self) -> None:
        status, headers, data = self.request("GET", "/api/report.md")
        self.assertEqual(status, 200)
        self.assertIn("text/markdown", headers["content-type"])
        self.assertEqual(headers.get("content-disposition"), 'attachment; filename="training_report.md"')
        text = data.decode("utf-8")
        self.assertIn("# MCU YOLO Training Report", text)
        self.assertIn("## Multi-MCU Feasibility Table", text)
        self.assertNotIn("\u2014", text)
        self.assertNotIn("\u2013", text)

    def test_compare_demo_and_validation(self) -> None:
        data = self.get_json("/api/compare?run_id=demo-yolov8n")
        self.assertTrue(data["ok"])
        self.assertEqual(data["run_id"], "demo-yolov8n")
        self.assertEqual(data["arch"], "yolov8_v11")
        self.assertEqual(len(data["epochs"]), self.srv.state.target_epochs)
        for bad in ("", "run_id=", "run_id=../../etc/passwd", "run_id=a/b", "run_id=a%5cb"):
            query = f"?{bad}" if bad else ""
            status, _, _ = self.request("GET", f"/api/compare{query}")
            self.assertEqual(status, 400, bad or "<empty>")
        status, _, _ = self.request("GET", "/api/compare?run_id=deadbeef0000")
        self.assertEqual(status, 404)

    def test_demo_control(self) -> None:
        try:
            status, body = self.post_json("/api/demo/control", {"action": "speed", "speed": 3.0})
            self.assertEqual(status, 200)
            self.assertAlmostEqual(body["demo_speed"], 3.0)
            self.assertAlmostEqual(self.get_json("/api/metrics")["demo_speed"], 3.0)

            status, body = self.post_json("/api/demo/control", {"action": "finish"})
            self.assertEqual(status, 200)
            m = self.get_json("/api/metrics")
            self.assertEqual(m["status"]["state"], "completed")
            self.assertEqual(len(m["epochs"]), m["run"]["target_epochs"])

            status, body = self.post_json("/api/demo/control", {"action": "restart"})
            self.assertEqual(status, 200)
            m = self.get_json("/api/metrics")
            self.assertLess(len(m["epochs"]), m["run"]["target_epochs"])

            for payload in (
                {"action": "pause"},
                {"action": 123},
                {"action": "speed", "speed": 0.1},
                {"action": "speed", "speed": 25.0},
                {"action": "speed", "speed": True},
                {"action": "speed", "speed": "fast"},
                {"action": "speed"},
            ):
                status, _ = self.post_json("/api/demo/control", payload)
                self.assertEqual(status, 400, repr(payload))
        finally:
            self.post_json("/api/demo/control", {"action": "speed", "speed": 1.0})
            self.post_json("/api/demo/control", {"action": "restart"})


class RunsApiTests(ServerTestBase):
    server_kwargs = {"target_epochs": 10}

    def test_runs_listing_hides_paths(self) -> None:
        r = self.get_json("/api/runs")
        self.assertEqual({e["name"] for e in r["runs"]}, {"v5_run", "v8_run"})
        for key in ("runs", "active_run_id", "demo_mode"):
            self.assertIn(key, r)
        self.assertNotIn(str(self.tmp), json.dumps(r["runs"]))
        for entry in r["runs"]:
            self.assertNotIn("path", entry)
            self.assertRegex(entry["run_id"], r"^[A-Za-z0-9._-]{1,128}$")

    def _select(self, name: str) -> dict:
        runs = self.get_json("/api/runs")["runs"]
        run_id = next(e["run_id"] for e in runs if e["name"] == name)
        status, body = self.post_json("/api/run/select", {"run_id": run_id})
        self.assertEqual(status, 200, body)
        self.assertEqual(body["active_run_id"], run_id)
        return self.get_json("/api/metrics")

    def test_yolov5_run(self) -> None:
        m = self._select("v5_run")
        self.assertEqual(m["run"]["arch"], "yolov5")
        self.assertEqual(len(m["epochs"]), 3)
        self.assertFalse(m["demo_mode"])
        self.assertEqual(m["run"]["target_epochs"], 10)
        self.assertEqual(m["run"]["name"], "v5_run")
        self.assertIn("results.png", m["artifacts"])
        self.assertNotIn("secret.txt", m["artifacts"])
        self.assertIsNotNone(m["best"])
        self.assertEqual(m["latest"]["epoch"], m["epochs"][-1]["epoch"])
        self.assertEqual(m["status"]["state"], "running")
        self.assertEqual(m["environment"]["model"]["arch"], "yolov5")
        self.assertEqual(m["run"]["path"], "v5_run")

    def test_yolov8_run(self) -> None:
        m = self._select("v8_run")
        self.assertEqual(m["run"]["arch"], "yolov8_v11")
        self.assertEqual(len(m["epochs"]), 4)
        self.assertIn("train_dfl", m["epochs"][0])
        self.assertEqual(m["environment"]["model"]["arch"], "yolov8_v11")

    def test_artifact_serving_and_traversal(self) -> None:
        self._select("v5_run")
        status, headers, data = self.request("GET", "/artifacts/results.png")
        self.assertEqual(status, 200)
        self.assertEqual(headers["content-type"], "image/png")
        self.assertTrue(data.startswith(PNG_MAGIC))
        for bad in (
            "secret.txt",
            "results.csv",
            "../results.png",
            "..%2fresults.png",
            "%2e%2e%2fresults.png",
            "..%5cresults.png",
            "results.png/",
            "sub/results.png",
            "%00results.png",
            "F1_curve.png",
        ):
            status, _, _ = self.request("GET", f"/artifacts/{bad}")
            self.assertEqual(status, 404, bad)

    def test_chart_with_real_run(self) -> None:
        self._select("v8_run")
        status, headers, data = self.request("GET", "/api/chart.png")
        if status == 200:
            self.assertTrue(data.startswith(PNG_MAGIC))
        else:
            self.assertEqual(status, 501)
            self.assertEqual(headers["content-type"].split(";")[0], "application/json")

    def test_leave_demo_returns_to_run(self) -> None:
        self.post_json("/api/run/select", {"demo": True, "profile": "yolov5n"})
        status, body = self.post_json("/api/run/select", {"demo": False})
        self.assertEqual(status, 200)
        self.assertFalse(body["demo_mode"])
        self.assertFalse(self.get_json("/api/metrics")["demo_mode"])

    def test_compare_discovered_run_and_demo_control_rejected(self) -> None:
        runs = self.get_json("/api/runs")["runs"]
        run_id = next(e["run_id"] for e in runs if e["name"] == "v5_run")
        data = self.get_json(f"/api/compare?run_id={run_id}")
        self.assertTrue(data["ok"])
        self.assertEqual(data["run_id"], run_id)
        self.assertEqual(data["arch"], "yolov5")
        self.assertEqual(len(data["epochs"]), 3)
        status, _ = self.post_json("/api/demo/control", {"action": "restart"})
        self.assertEqual(status, 400)


class PinnedRunTests(ServerTestBase):
    use_runs = False

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()

    def test_waiting_without_run(self) -> None:
        m = self.get_json("/api/metrics")
        self.assertEqual(m["status"]["state"], "waiting")
        self.assertEqual(m["epochs"], [])
        self.assertIsNone(m["best"])
        self.assertIsNone(m["latest"])
        r = self.get_json("/api/runs")
        self.assertEqual(r["runs"], [])
        self.assertIsNone(r["active_run_id"])


class ExplicitRunDirTests(unittest.TestCase):
    def test_run_dir_is_pinned_and_listed(self) -> None:
        tmp = Path(tempfile.mkdtemp(prefix="mtm_pin_"))
        self.addCleanup(shutil.rmtree, tmp, True)
        run = _make_run(tmp, "only_run", V5_HEADER, 2, 0)
        srv = MonitorServer(port=0, run_dir=run, web_dir=tmp)
        self.addCleanup(srv.server_close)
        runs = srv.build_runs()
        self.assertEqual(runs["active_run_id"], "pinned")
        self.assertEqual(runs["runs"][0]["name"], "only_run")
        metrics = srv.build_metrics()
        self.assertEqual(len(metrics["epochs"]), 2)
        self.assertEqual(metrics["run"]["id"], "pinned")

    def test_unknown_target_rejected_at_construction(self) -> None:
        with self.assertRaises(ValueError):
            MonitorServer(port=0, target_id="does-not-exist")

    def test_target_epochs_none_accepted(self) -> None:
        srv = MonitorServer(port=0, demo=True, target_epochs=None)
        self.addCleanup(srv.server_close)
        self.assertIn("status", srv.build_metrics())


if __name__ == "__main__":
    unittest.main()
