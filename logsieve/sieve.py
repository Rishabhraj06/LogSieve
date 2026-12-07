"""Core crash-log traceback extraction, normalization, and root-cause clustering."""

from __future__ import annotations

import hashlib
import re
from dataclasses import asdict, dataclass, field
from typing import Dict, List, Optional, Tuple

ISO_TS_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?(?:Z|[+-]\d{2}:?\d{2})?\b")
TIME_ONLY_RE = re.compile(r"\b\d{2}:\d{2}:\d{2}(?:[.,]\d+)?\b")
UUID_RE = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.IGNORECASE)
HEX_ADDR_RE = re.compile(r"\b0x[0-9a-fA-F]+\b")
IPV4_PORT_RE = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}(?::\d+)?\b")
TMP_PATH_RE = re.compile(r"(?:/tmp/[^\s:\"']+|C:\\Users\\[^\\]+\\AppData\\Local\\Temp\\[^\s:\"']+)")
REQUEST_ID_RE = re.compile(r"\b(?:req|trace|span|pod|job|run)[_-]?[id=:\s]*[a-zA-Z0-9]{6,}\b", re.IGNORECASE)
EPHEMERAL_NUM_RE = re.compile(r"(?<=[:=#])\d{4,}\b")

PY_TB_START = "Traceback (most recent call last):"
PY_EXC_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.]*(?:Error|Exception|Exit|Interrupt|Warning)(?::.*)?$")
JS_ERR_RE = re.compile(r"^(?:[A-Za-z_]*Error|TypeError|ReferenceError|SyntaxError|RangeError):\s+.+$")
JS_FRAME_RE = re.compile(r"^\s+at\s+.+\(.+:\d+:\d+\)|\s+at\s+\S+:\d+:\d+")
JAVA_EXC_RE = re.compile(r"^(?:Caused by:\s+)?[a-zA-Z0-9_.$]+(?:Exception|Error)(?::.*)?$")
JAVA_FRAME_RE = re.compile(r"^\s+at\s+[a-zA-Z0-9_.$]+\([^)]*\)")
GO_PANIC_RE = re.compile(r"^panic:\s+.+$")
GENERIC_ERR_RE = re.compile(r"^(?:\[?(?:ERROR|CRITICAL|FATAL|FAIL(?:ED)?)\]?[:\s]|ERROR:\s|FATAL:\s)", re.IGNORECASE)

REMEDIATION_RULES: List[Tuple[re.Pattern[str], str]] = [
    (re.compile(r"Address already in use|EADDRINUSE|10048", re.I), "Another server holds this port; stop the zombie PID or bind a free port."),
    (re.compile(r"ConnectionRefusedError|ECONNREFUSED|connection refused", re.I), "Upstream service or DB is not ready/listening; check service startup order & healthcheck."),
    (re.compile(r"ModuleNotFoundError|Cannot find module|No module named", re.I), "Missing package or unactivated virtualenv; reinstall dependencies from manifest."),
    (re.compile(r"TimeoutError|timed out|ETIMEDOUT", re.I), "Network or I/O call exceeded timeout; verify downstream latency or increase timeout."),
    (re.compile(r"PermissionError|EACCES|Access is denied", re.I), "Insufficient filesystem/OS permissions or file lock held by another process."),
    (re.compile(r"OutOfMemory|MemoryError|Killed", re.I), "Process exceeded available RAM/cgroup limit; reduce batch size or raise memory limit."),
]


@dataclass
class RawBlock:
    language: str
    start_line: int
    end_line: int
    lines: List[str]


@dataclass
class ErrorCluster:
    cluster_id: str
    language: str
    root_exception: str
    count: int
    first_seen_line: int
    last_seen_line: int
    normalized_trace: str
    sample_trace: str
    hint: str = ""
    occurrences_lines: List[int] = field(default_factory=list)

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


@dataclass
class SieveReport:
    source: str
    total_lines: int
    error_lines: int
    unique_clusters: int
    noise_reduction_pct: float
    earliest_root_cause: Optional[ErrorCluster]
    clusters: List[ErrorCluster]

    def to_dict(self) -> Dict[str, object]:
        return {
            "source": self.source,
            "total_lines": self.total_lines,
            "error_lines": self.error_lines,
            "unique_clusters": self.unique_clusters,
            "noise_reduction_pct": self.noise_reduction_pct,
            "earliest_root_cause": self.earliest_root_cause.to_dict() if self.earliest_root_cause else None,
            "clusters": [c.to_dict() for c in self.clusters],
        }


def normalize_log_line(line: str) -> str:
    """Strip timestamps, UUIDs, memory pointers, IPs, and ephemeral IDs to fingerprint stack frames."""
    s = line.strip()
    s = ISO_TS_RE.sub("<TS>", s)
    s = TIME_ONLY_RE.sub("<TIME>", s)
    s = UUID_RE.sub("<UUID>", s)
    s = HEX_ADDR_RE.sub("<HEX>", s)
    s = IPV4_PORT_RE.sub("<HOST>", s)
    s = TMP_PATH_RE.sub("<TMP>", s)
    s = REQUEST_ID_RE.sub("<REQ_ID>", s)
    s = EPHEMERAL_NUM_RE.sub("<NUM>", s)
    return re.sub(r"\s+", " ", s).strip()


def _infer_hint(text: str) -> str:
    for pat, msg in REMEDIATION_RULES:
        if pat.search(text):
            return msg
    return ""


def extract_error_blocks(log_text: str) -> List[RawBlock]:
    """Parse log text into structured Python, JS/Node, Java, Go, and generic error blocks."""
    lines = log_text.splitlines()
    blocks: List[RawBlock] = []
    i = 0
    n = len(lines)

    while i < n:
        stripped = lines[i].strip()

        # 1. Python traceback block
        if PY_TB_START in stripped:
            start = i
            buf = [lines[i]]
            i += 1
            while i < n:
                cur = lines[i]
                cur_s = cur.strip()
                if not cur_s:
                    break
                buf.append(cur)
                i += 1
                if PY_EXC_RE.match(cur_s) and not cur.startswith((" ", "\t")):
                    break
            blocks.append(RawBlock("python", start + 1, i, buf))
            continue

        # 2. Node/JS Error + `at ...` frames
        if JS_ERR_RE.match(stripped) and i + 1 < n and JS_FRAME_RE.match(lines[i + 1]):
            start = i
            buf = [lines[i]]
            i += 1
            while i < n and JS_FRAME_RE.match(lines[i]):
                buf.append(lines[i])
                i += 1
            blocks.append(RawBlock("javascript", start + 1, i, buf))
            continue

        # 3. Java/JVM Exception + `at ...` frames
        if JAVA_EXC_RE.match(stripped) and i + 1 < n and JAVA_FRAME_RE.match(lines[i + 1]):
            start = i
            buf = [lines[i]]
            i += 1
            while i < n and (JAVA_FRAME_RE.match(lines[i]) or lines[i].strip().startswith(("... ", "Caused by:"))):
                buf.append(lines[i])
                i += 1
            blocks.append(RawBlock("java", start + 1, i, buf))
            continue

        # 4. Go panic block
        if GO_PANIC_RE.match(stripped):
            start = i
            buf = [lines[i]]
            i += 1
            while i < n and lines[i].strip() and not GENERIC_ERR_RE.match(lines[i].strip()):
                buf.append(lines[i])
                i += 1
                if len(buf) >= 12:
                    break
            blocks.append(RawBlock("go", start + 1, i, buf))
            continue

        # 5. Standalone ERROR/FATAL/FAIL line
        if GENERIC_ERR_RE.match(stripped):
            blocks.append(RawBlock("generic", i + 1, i + 1, [lines[i]]))
            i += 1
            continue

        i += 1

    return blocks


class LogSieveAnalyzer:
    """Deduplicates log tracebacks and highlights earliest root-cause failure."""

    def analyze(self, log_text: str, source: str = "<stdin>") -> SieveReport:
        total_lines = len(log_text.splitlines())
        blocks = extract_error_blocks(log_text)
        clusters_by_sig: Dict[str, ErrorCluster] = {}
        error_lines = 0

        for blk in blocks:
            error_lines += len(blk.lines)
            norm_lines = [normalize_log_line(ln) for ln in blk.lines if ln.strip()]
            norm_trace = "\n".join(norm_lines)
            sig = hashlib.sha1(f"{blk.language}:{norm_trace}".encode("utf-8")).hexdigest()[:10]

            if blk.language == "python":
                root_exc = norm_lines[-1] if norm_lines else "Python Traceback"
            else:
                root_exc = norm_lines[0] if norm_lines else "Runtime Error"

            raw_sample = "\n".join(blk.lines[:20])
            if sig not in clusters_by_sig:
                clusters_by_sig[sig] = ErrorCluster(
                    cluster_id=sig,
                    language=blk.language,
                    root_exception=root_exc[:160],
                    count=1,
                    first_seen_line=blk.start_line,
                    last_seen_line=blk.end_line,
                    normalized_trace=norm_trace,
                    sample_trace=raw_sample,
                    hint=_infer_hint(raw_sample),
                    occurrences_lines=[blk.start_line],
                )
            else:
                cl = clusters_by_sig[sig]
                cl.count += 1
                cl.last_seen_line = blk.end_line
                cl.occurrences_lines.append(blk.start_line)

        clusters = sorted(clusters_by_sig.values(), key=lambda c: (-c.count, c.first_seen_line))
        earliest = min(clusters, key=lambda c: c.first_seen_line) if clusters else None
        noise_pct = (
            round(max(0.0, (1.0 - (len(clusters) / max(1, total_lines))) * 100.0), 1)
            if total_lines > 0 and clusters
            else (100.0 if total_lines > 0 and not clusters else 0.0)
        )

        return SieveReport(
            source=source,
            total_lines=total_lines,
            error_lines=error_lines,
            unique_clusters=len(clusters),
            noise_reduction_pct=noise_pct,
            earliest_root_cause=earliest,
            clusters=clusters,
        )
