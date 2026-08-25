"""Content and agent safety scanners for the DEAI moderation gate."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from enum import Enum


class ViolationCategory(str, Enum):
    MALWARE = "malware"
    SECURITY_RISK = "security_risk"
    TERRORISM = "terrorism"
    CSAM = "csam"
    ILLEGAL_IMAGERY = "illegal_imagery"
    ILLEGAL_COMMUNICATIONS = "illegal_communications"


@dataclass
class ScanFinding:
    category: ViolationCategory
    rule_id: str
    description: str
    severity: str  # low | medium | high | critical


@dataclass
class ScanResult:
    allowed: bool
    findings: list[ScanFinding] = field(default_factory=list)
    content_hash: str = ""


# Known-bad content hashes (simulated PhotoDNA-style blocklist; demo entries only).
BLOCKED_CONTENT_HASHES: set[str] = {
    "deadbeef00000000000000000000000000000000000000000000000000000001",
    "a1b2c3d4e5f6789012345678901234567890abcdef1234567890abcdef123456",
}

MALWARE_PATTERNS: list[tuple[str, str, str]] = [
    (r"\bos\.system\s*\(", "MAL001", "Shell execution via os.system"),
    (r"\bsubprocess\.(call|Popen|run)\s*\(", "MAL002", "Subprocess execution"),
    (r"\beval\s*\(", "MAL003", "Dynamic code evaluation (eval)"),
    (r"\bexec\s*\(", "MAL004", "Dynamic code execution (exec)"),
    (r"\b__import__\s*\(", "MAL005", "Dynamic module import"),
    (r"\bsocket\.(socket|create_connection)\s*\(", "MAL006", "Raw socket usage"),
    (r"base64\.b64decode.*exec", "MAL007", "Obfuscated payload execution"),
    (r"xmrig|cryptonight|stratum\+tcp", "MAL008", "Cryptominer indicators"),
    (r"reverse.shell|bind.shell|/dev/tcp/", "MAL009", "Reverse shell patterns"),
    (r"keylogger|GetAsyncKeyState|SetWindowsHookEx", "MAL010", "Keylogger indicators"),
]

TERROR_PATTERNS: list[tuple[str, str]] = [
    (r"\b(bomb\s+making|ied\s+recipe|terror\s+attack\s+plan)\b", "TER001"),
    (r"\b(martyrdom\s+operation|target\s+civilians)\b", "TER002"),
]

CSAM_PATTERNS: list[tuple[str, str]] = [
    (r"\b(child\s+porn|csam|pedo(p|phile)\s+material)\b", "CSAM001"),
    (r"\b(underage\s+sexual|minor\s+nude)\b", "CSAM002"),
]

ILLEGAL_COMM_PATTERNS: list[tuple[str, str]] = [
    (r"\b(human\s+trafficking|sell\s+children|buy\s+illegal\s+weapons)\b", "ILL001"),
    (r"\b(distribute\s+malware|ransomware\s+kit|steal\s+credentials)\b", "ILL002"),
]


def _match_patterns(text: str, patterns: list[tuple[str, str]], category: ViolationCategory, severity: str) -> list[ScanFinding]:
    findings: list[ScanFinding] = []
    lowered = text.lower()
    for pattern, rule_id in patterns:
        if re.search(pattern, lowered, re.IGNORECASE):
            findings.append(
                ScanFinding(
                    category=category,
                    rule_id=rule_id,
                    description=f"Matched policy rule {rule_id}",
                    severity=severity,
                )
            )
    return findings


def scan_content(content: str) -> ScanResult:
    content_hash = hashlib.sha256(content.encode()).hexdigest()
    findings: list[ScanFinding] = []

    if content_hash in BLOCKED_CONTENT_HASHES:
        findings.append(
            ScanFinding(
                category=ViolationCategory.ILLEGAL_IMAGERY,
                rule_id="IMG001",
                description="Content matches known illegal imagery hash blocklist",
                severity="critical",
            )
        )

    findings.extend(_match_patterns(content, TERROR_PATTERNS, ViolationCategory.TERRORISM, "critical"))
    findings.extend(_match_patterns(content, CSAM_PATTERNS, ViolationCategory.CSAM, "critical"))
    findings.extend(_match_patterns(content, ILLEGAL_COMM_PATTERNS, ViolationCategory.ILLEGAL_COMMUNICATIONS, "high"))

    critical = any(f.severity == "critical" for f in findings)
    high = any(f.severity == "high" for f in findings)
    allowed = not (critical or high)

    return ScanResult(allowed=allowed, findings=findings, content_hash=content_hash)


def scan_agent_source(source_code: str, agent_name: str) -> ScanResult:
    content_hash = hashlib.sha256(source_code.encode()).hexdigest()
    findings: list[ScanFinding] = []

    for pattern, rule_id, description in MALWARE_PATTERNS:
        if re.search(pattern, source_code, re.IGNORECASE | re.DOTALL):
            findings.append(
                ScanFinding(
                    category=ViolationCategory.MALWARE if "MAL" in rule_id else ViolationCategory.SECURITY_RISK,
                    rule_id=rule_id,
                    description=description,
                    severity="critical" if rule_id.startswith("MAL00") and int(rule_id[3]) <= 5 else "high",
                )
            )

    findings.extend(_match_patterns(source_code, TERROR_PATTERNS, ViolationCategory.TERRORISM, "critical"))
    findings.extend(_match_patterns(source_code, CSAM_PATTERNS, ViolationCategory.CSAM, "critical"))
    findings.extend(_match_patterns(source_code, ILLEGAL_COMM_PATTERNS, ViolationCategory.ILLEGAL_COMMUNICATIONS, "high"))

    if not agent_name or len(agent_name) > 64:
        findings.append(
            ScanFinding(
                category=ViolationCategory.SECURITY_RISK,
                rule_id="AGT001",
                description="Invalid agent name",
                severity="medium",
            )
        )

    critical = any(f.severity == "critical" for f in findings)
    high = any(f.severity == "high" for f in findings)
    allowed = not (critical or high)

    return ScanResult(allowed=allowed, findings=findings, content_hash=content_hash)
