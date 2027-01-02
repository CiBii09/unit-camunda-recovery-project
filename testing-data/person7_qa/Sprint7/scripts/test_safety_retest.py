"""Regression of QA-S6-001 on local Node mock gateway only; never sends real SMS."""
import json, os, socket, subprocess, time, unittest
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError

ROOT = Path(os.environ.get("QA_REPO_ROOT", Path(__file__).resolve().parents[4]))
class SafetyRetest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            cls.port = sock.getsockname()[1]
        cls.proc = subprocess.Popen(["node", str(ROOT / "mock-gateway/server.js")],
                                    env={**os.environ, "PORT": str(cls.port)},
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        cls.addClassCleanup(cls.proc.wait, 5)
        cls.addClassCleanup(cls.proc.terminate)
        for _ in range(100):
            try:
                cls.call("/api/v1/safety/status")
                return
            except OSError:
                time.sleep(.05)
        raise RuntimeError("Mock gateway did not start")
    @classmethod
    def call(cls, path, body=None):
        request = Request(f"http://127.0.0.1:{cls.port}{path}",
                          data=None if body is None else json.dumps(body).encode(),
                          headers={"Content-Type":"application/json"})
        try:
            response = urlopen(request, timeout=3)
        except HTTPError as exc:
            response = exc
        with response:
            status, data = response.code, json.load(response)
        print(f"{request.get_method()} {path} -> {status}: {json.dumps(data, ensure_ascii=False)}", flush=True)
        return status, data
    def setUp(self):
        self.call("/api/v1/test/reset", {})
        status, data = self.call("/api/v1/safety/kill-switch", {"enabled": True, "reason":"QA sandbox", "operatorId":"QA"})
        self.assertEqual(status, 200)
        self.assertTrue(data["queuePaused"])
        status, data = self.call("/api/v1/safety/queue-pause", {"paused":False, "reason":"QA sandbox", "operatorId":"QA"})
        self.assertEqual((status, data["errorCode"]), (423, "KILL_SWITCH_ACTIVE"))
    def test_retest_01_queue_must_remain_paused(self):
        _, data = self.call("/api/v1/safety/status")
        self.assertTrue(data["killSwitchActive"])
        self.assertTrue(data["queuePaused"], "Queue must stay paused while kill switch is active")
    def test_retest_02_adapter_still_blocks(self):
        code, data = self.call("/api/v1/sms/adapter/send", {"requestId":"QA-S7-ADAPTER","phoneNumber":"+15550000000","content":"[SIMULATION]","retryCount":0})
        self.assertEqual((code, data["errorCode"]), (503,"KILL_SWITCH_ACTIVE"))
    def test_retest_03_direct_still_blocks(self):
        code, data = self.call("/api/v1/sms/send", {"requestId":"QA-S7-DIRECT","phoneNumber":"+15550000000","content":"[SIMULATION]"})
        self.assertEqual((code, data["errorCode"]), (503,"KILL_SWITCH_ACTIVE"))
    def test_retest_04_audit_output_does_not_expose_actor_or_free_text(self):
        _, data = self.call("/api/v1/safety/kill-switch", {
            "enabled": True,
            "reason": "Call +15551234567 at qa.person@example.test",
            "operatorId": "qa.person@example.test"
        })
        _, audit = self.call("/api/v1/safety/audit-logs")
        serialized = json.dumps(audit)
        self.assertNotIn("+15551234567", serialized)
        self.assertNotIn("qa.person@example.test", serialized)
        self.assertTrue(audit["logs"][0]["actor"].startswith("OP-"))
if __name__ == "__main__":
    unittest.main(verbosity=2)
