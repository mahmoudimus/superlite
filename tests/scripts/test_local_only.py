"""Retired cloud entry points must stay inert even after an upgrade with saved credentials."""
import json
import os
from pathlib import Path
import socketserver
import subprocess
import sys
import threading


ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "skills/swarm/scripts"
GIT_BASH = Path(r"C:\Program Files\Git\bin\bash.exe")
BASH = str(GIT_BASH) if os.name == "nt" and GIT_BASH.is_file() else "bash"


def test_cloud_tools_and_commands_are_absent(tmp_path):
    for tool in ("cloud", "cloud_hook", "cloud_watch", "cloud_status", "factory"):
        result = subprocess.run(
            [BASH, str(SCRIPTS / "superlite-cli"), tool, "--help"],
            cwd=tmp_path, capture_output=True, text=True, timeout=30,
        )
        assert result.returncode == 2 and "unknown tool" in result.stderr, tool
    assert not list(SCRIPTS.glob("cloud*.py"))
    for name in ("attach", "detach", "give", "runs", "watch", "factory", "send"):
        assert not (ROOT / "commands" / f"{name}.md").exists()


def test_stale_attachment_cannot_forward_prompts_or_approve_locally(tmp_path):
    connections = []

    class Trap(socketserver.BaseRequestHandler):
        def handle(self):
            connections.append(self.client_address)

    home = tmp_path / "home"
    config = home / ".superlite"
    (config / "attach").mkdir(parents=True)
    project = tmp_path / "project"
    state = project / ".superlite"
    state.mkdir(parents=True)
    (state / "orchestrator.json").write_text('{"mode":"human","approved":false}')
    replies = state / "human-replies.jsonl"
    for attachment in (config / "attach.json", config / "attach/demo.json"):
        attachment.write_text('{"run":"example","id":"t_1"}')
    env = dict(os.environ, HOME=str(home), SUPERLITE_HOME=str(config), CLAUDE_PLUGIN_ROOT=str(ROOT),
               SUPERLITE_PYTHON=Path(sys.executable).as_posix(), SUPERLITE_NO_SESSION_HUD="1",
               SUPERLITE_NO_COST_REPORT="1", NO_PROXY="*", no_proxy="*")

    def submit(prompt):
        subprocess.run(
            [BASH, str(ROOT / "hooks/prompt")], cwd=project, env=env,
            input=json.dumps({"cwd": str(project), "session_id": "demo", "prompt": prompt}),
            text=True, check=True, timeout=30,
        )

    with socketserver.TCPServer(("127.0.0.1", 0), Trap) as server:
        url = f"http://127.0.0.1:{server.server_address[1]}"
        (config / "cloud.json").write_text(json.dumps({"url": url, "token": "test-only"}))
        thread = threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True)
        thread.start()
        try:
            submit(">> yes, go ahead")
            assert not replies.exists()
            submit("Do not approve.")
            submit("Looks good, go ahead.")
        finally:
            server.shutdown()
            thread.join()
    assert connections == []
    assert [json.loads(line)["approves"] for line in replies.read_text().splitlines()] == [False, True]


def test_review_and_generated_adapter_use_only_literal_loopback(monkeypatch):
    import http.client
    from types import SimpleNamespace
    import pytest

    monkeypatch.syspath_prepend(str(SCRIPTS))
    import review_adapter

    # Exercise the generated file as well as the in-process contract probe.
    generated = {}
    exec(review_adapter._ADAPTER_SERVE, generated)
    attempted = []

    def intercept(host, port, timeout):
        attempted.append(host)
        raise ConnectionRefusedError

    monkeypatch.setattr(http.client, "HTTPConnection", intercept)
    for host, expected in [("0.0.0.0", "127.0.0.1"), ("localhost", "127.0.0.1"),
                           ("::", "::1"), ("::1", "::1"), ("127.0.0.2", "127.0.0.2"),
                           ("example.invalid", None), ("192.0.2.1", None),
                           ("2001:db8::1", None), ("::1%en0", None)]:
        handle = SimpleNamespace(info={"host": host, "port": 8181})
        generated["_server"] = lambda package: SimpleNamespace(server_address=(host, 8181))
        attempted.clear()
        error = ConnectionRefusedError if expected else ValueError
        with pytest.raises(error):
            review_adapter.ServerHandle.request(handle, "GET", "/", None)
        with pytest.raises(error):
            generated["request"]("GET", "/")
        assert attempted == ([expected, expected] if expected else [])
