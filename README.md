# LogSieve

> **Zero-LLM CI & Crash-Log Stack-Frame Deduplicator & Root-Cause Clusterer**  
> *Turn 5,000-line CI logs and repeated tracebacks into deduplicated root-cause clusters and GitHub-ready Markdown summaries in milliseconds.*

<div align="center">
  <img src="assets/demo.gif" width="100%" alt="LogSieve Live Demo"/>
</div>

---

## Why LogSieve?

CI failures and container logs bury the real bug under thousands of lines of noise:
- **Repeated Retry Cascades:** One failed startup dependency triggers 200 identical `ConnectionRefusedError` tracebacks downstream.
- **Volatile Log Noise:** Timestamps, UUIDs, request IDs, memory pointers (`0x7f...`), and temp paths make identical stack traces look different to `grep`/`uniq`.
- **Slow Root-Cause Triage:** Developers scroll backward past thousands of lines to spot the **first causal error**.

**LogSieve** runs pure Python 3.9+ standard library (`0` dependencies, offline, zero LLM latency) to parse Python, JS/Node, Java, Go, and generic error blocks into crisp clusters.

---

## Key Capabilities

- **Noise-Stripping Stack Fingerprinter:** Normalizes ISO timestamps, UUIDs, hex addresses, IPv4:port pairs, temp paths, and request IDs before hashing stack traces.
- **Earliest Causal Failure Isolation:** Separates the *first* distinct root-cause error from downstream retry storms.
- **Built-In Remediation Hints:** Flags common CI culprits (`EADDRINUSE`, `ConnectionRefusedError`, `ModuleNotFoundError`, `TimeoutError`, `OOM`).
- **PR-Ready Markdown, JSON & Interactive HTML Reports (`--format md|json`, `--html`, `--fail-on-error`):** Supports log files or piped stdin (`-`).

---

## Installation & Quickstart

```bash
git clone https://github.com/Rishabhraj06/LogSieve.git
cd LogSieve
pip install -e .
```

### Usage

```bash
# Deduplicate a CI log and emit interactive HTML cluster map
logsieve analyze ci_failure.log --html logsieve-report.html

# Pipe directly from pytest / docker logs and output GitHub Markdown
pytest 2>&1 | logsieve analyze - --format md

# Fail CI step if error clusters exist
logsieve analyze app.log --format json --fail-on-error
```

---

## Verification

```bash
python -m pytest tests -v
# 3 passed
```

---

## Author & License

- **Author:** Rishabh Raj ([@Rishabhraj06](https://github.com/Rishabhraj06))
- **License:** MIT
