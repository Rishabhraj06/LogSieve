"""End-to-end tests for LogSieve stack-frame deduplicator and root-cause clusterer."""

import json
from pathlib import Path

from logsieve.cli import main as cli_main
from logsieve.sieve import LogSieveAnalyzer, normalize_log_line


def test_normalize_strips_timestamps_uuids_hex_and_ips():
    line = "2026-12-07T04:30:15Z ERROR req_id=abc99812 uuid 123e4567-e89b-12d3-a456-426614174000 10.0.1.5:54321 ptr 0x7ff9a2"
    norm = normalize_log_line(line)
    assert "<TS>" in norm
    assert "<UUID>" in norm
    assert "<HOST>" in norm
    assert "<HEX>" in norm
    assert "123e4567" not in norm


def test_clusters_repeated_python_and_js_traces_and_finds_earliest_cause():
    # Earliest root cause happens once on line 3 (ModuleNotFoundError), followed by 5 identical cascading ConnectionRefusedError retries
    lines = [
        "INFO Starting worker",
        "INFO Bootstrapping auth",
        "Traceback (most recent call last):",
        '  File "/app/boot.py", line 12, in init',
        "    import redis_ext",
        "ModuleNotFoundError: No module named 'redis_ext'",
        "INFO Retrying connection",
    ]
    for i in range(5):
        lines.extend([
            "Traceback (most recent call last):",
            '  File "/app/client.py", line 44, in ping',
            f"    connect('127.0.0.1:{50000 + i}')",
            "ConnectionRefusedError: [Errno 111] Connection refused to 127.0.0.1:6379",
        ])
    lines.extend([
        "TypeError: Cannot read properties of undefined (reading 'id')",
        "    at loadUser (/srv/web/app.js:42:11)",
        "    at async main (/srv/web/index.js:10:5)",
    ])

    report = LogSieveAnalyzer().analyze("\n".join(lines), source="ci.log")
    assert report.unique_clusters == 3
    assert report.earliest_root_cause is not None
    assert "ModuleNotFoundError" in report.earliest_root_cause.root_exception
    assert report.earliest_root_cause.first_seen_line == 3
    # Highest-count cluster is ConnectionRefusedError (5x)
    assert report.clusters[0].count == 5
    assert "ConnectionRefusedError" in report.clusters[0].root_exception
    assert report.clusters[0].hint != ""


def test_cli_json_md_html_and_fail_on_error(tmp_path: Path, monkeypatch, capsys):
    log_path = tmp_path / "build.log"
    log_path.write_text(
        "Traceback (most recent call last):\n"
        '  File "a.py", line 1, in f\n'
        "    x()\n"
        "TimeoutError: timed out\n",
        encoding="utf-8",
    )
    html_out = tmp_path / "report.html"
    monkeypatch.setattr(
        "sys.argv",
        ["logsieve", "analyze", str(log_path), "--format", "json", "--html", str(html_out), "--fail-on-error"],
    )
    rc = cli_main()
    payload = json.loads(capsys.readouterr().out)
    assert rc == 1
    assert payload["unique_clusters"] == 1
    assert html_out.exists() and "<svg" in html_out.read_text(encoding="utf-8")

    monkeypatch.setattr("sys.argv", ["logsieve", "analyze", str(log_path), "--format", "md"])
    assert cli_main() == 0
    md_out = capsys.readouterr().out
    assert "LogSieve Root-Cause Summary" in md_out
