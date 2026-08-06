"""
Slop Governance Module for Hermes Agent

This module provides a lightweight, non-blocking quality gate for:
1. New Genes (AI-learned knowledge) - text quality scanning
2. Generated Code - structural quality scanning (LDR, AST, etc.)

Designed to be integrated at key points in Hermes Agent's main loop:
- When new skills/genes are learned (curator.py, learning_graph.py)
- When code is written via tools (tool_guardrails.py, tool_executor.py)

Usage:
    from agent.slop_governance import check_gene_quality, check_code_quality
    
    result = check_gene_quality("my_new_gene", "Strategy: ...")
    if result.is_blocked:
        # Handle rejection
        pass

    result = check_code_quality("app/main.py", source_code)
    if result.is_blocked:
        # Handle rejection
        pass
"""

from __future__ import annotations

import ast
import re
import threading
from dataclasses import dataclass, field
from enum import Enum
from typing import Callable, Optional

# ==========================================
# Data Structures
# ==========================================

class Severity(Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

@dataclass
class SlopFinding:
    pattern_name: str
    severity: Severity
    matched_text: str

@dataclass
class GovernanceResult:
    """Result of a governance check."""
    status: str  # "PASSED", "WARNED", "BLOCKED"
    is_blocked: bool
    reason: str
    execution_time_ms: float
    degraded: bool = False  # True if governance was skipped due to timeout


# ==========================================
# Text Scanner (For Genes/Knowledge)
# ==========================================

class _SlopTextScanner:
    """
    Scans text for AI-generated "slop" patterns.
    Supports both English and Chinese patterns.
    """
    
    SLOP_PATTERNS = [
        # --- English Patterns ---
        ("apologetic", Severity.MEDIUM, [
            r"i (?:apologize|sorry|regret)",
            r"(?:please )?(?:excuse|forgive) (?:me|the )?(?:trouble|inconvenience|confusion)",
            r"my (?:apologies|bad)",
        ]),
        ("hedging", Severity.LOW, [
            r"\bmight (?:be|have|want|need)\b",
            r"\bpossibly\b",
            r"\bi think\b",
            r"\bit is (?:worth noting|important to note)\b",
            r"(?:it|this) (?:might|may) (?:be|not)? (?:the)? (?:best|only) (?:approach|way|method)",
            r"\bconsider (?:using|that|this)\b",
        ]),
        ("overconfident", Severity.HIGH, [
            r"\bthis is the (?:only|best|correct)\b",
            r"\bguarantees? (?:perfect|100%|seamless)\b",
            r"\bstate[- ]of[- ]the[- ]art\b",
            r"\bindustry[- ]leading\b",
            r"\bcutting[- ]edge\b",
        ]),
        ("buzzwords", Severity.LOW, [
            r"\bleverage (?:synergies|leverage)\b",
            r"\bend[- ]to[- ]end\b",
            r"\bholistic (?:approach|solution)\b",
            r"\brobust\b",
            r"\bscalable\b",
        ]),
        # --- Chinese Patterns ---
        ("chinese_overconfident", Severity.HIGH, [
            r"(?:最|极)(?:前沿|先进|佳|完美)[的得]",
            r"行业(?:领先|一流|标杆)",
            r"(?:唯一|仅有的)正确(?:方法|途径|方式)",
        ]),
        ("chinese_apologetic", Severity.MEDIUM, [
            r"非常(?:抱歉|遗憾|抱歉)",
            r"请(?:原谅|谅解|宽恕)",
            r"(?:这是|我的)(?:失误|过失|问题)",
        ]),
        ("chinese_hedging", Severity.LOW, [
            r"可能(?:需要|是|考虑)",
            r"我认为",
            r"也许",
        ]),
    ]

    def scan(self, text: str) -> list[SlopFinding]:
        """Scan text for slop patterns."""
        findings = []
        for pattern_name, severity, regexes in self.SLOP_PATTERNS:
            for regex in regexes:
                matches = re.findall(regex, text, re.IGNORECASE)
                if matches:
                    for match in matches[:2]:  # Limit to 2 examples per pattern
                        findings.append(SlopFinding(
                            pattern_name=pattern_name,
                            severity=severity,
                            matched_text=match
                        ))
        return findings


# ==========================================
# Code Scanner (For Generated Code)
# ==========================================

class _SlopCodeScanner:
    """
    Evaluates generated Python code for structural "slop".
    Uses:
    - Logic Density Ratio (LDR) with dynamic thresholds
    - AST analysis for semantically empty code
    - Placeholder/empty comment detection
    """
    
    # File patterns that are allowed to have lower logic density
    LOW_LDR_FILE_PATTERNS = [
        "config", "settings", "schema", "model", "database",
        "constant", "variable", "environ", "env"
    ]

    def __init__(self):
        self.default_ldr_threshold = 0.6
        self.min_ldr_threshold = 0.15  # Absolute minimum for config files

    def _get_dynamic_ldr_threshold(self, filename: str) -> float:
        """Returns adjusted LDR threshold based on file type."""
        filename_lower = filename.lower()
        for pattern in self.LOW_LDR_FILE_PATTERNS:
            if pattern in filename_lower:
                return self.min_ldr_threshold
        return self.default_ldr_threshold

    def _detect_semantic_slop(self, code: str) -> dict:
        """
        Uses AST to detect semantically meaningless code:
        - Self-assignments (e.g., x = x)
        - Empty loops (for/while with only pass)
        """
        findings = {"self_assignments": 0, "empty_loops": 0}
        try:
            tree = ast.parse(code)
            for node in ast.walk(tree):
                # Detect self-assignment
                if isinstance(node, ast.Assign) and len(node.targets) == 1:
                    target = node.targets[0]
                    if isinstance(target, ast.Name) and isinstance(node.value, ast.Name):
                        if target.id == node.value.id:
                            findings["self_assignments"] += 1
                
                # Detect empty loops
                if isinstance(node, (ast.For, ast.While)):
                    if len(node.body) == 1 and isinstance(node.body[0], ast.Pass):
                        findings["empty_loops"] += 1
        except SyntaxError:
            pass  # Don't block on syntax errors; handled elsewhere
        return findings

    def scan(self, code: str, filename: str = "") -> dict:
        """Scan code for structural slop."""
        lines = code.split('\n')
        total_lines = len(lines)
        if total_lines == 0:
            return {"ldr_score": 0.0, "findings": ["Empty code!"]}

        logic_lines = 0
        empty_comment_count = 0
        placeholder_count = 0
        
        for line in lines:
            stripped = line.strip()
            if not stripped:
                pass  # Empty line
            elif stripped.startswith('#'):
                if len(stripped) <= 5 or stripped == '#':
                    empty_comment_count += 1
                if re.search(r'(?:pass|todo|implement|fixme)', stripped, re.IGNORECASE):
                    placeholder_count += 1
            else:
                logic_lines += 1

        ldr_score = logic_lines / total_lines if total_lines > 0 else 0.0
        ldr_threshold = self._get_dynamic_ldr_threshold(filename)
        semantic_slop = self._detect_semantic_slop(code)

        findings = []
        if ldr_score < ldr_threshold:
            findings.append(f"LOW_LDR: {ldr_score:.2f} < {ldr_threshold:.2f}")
        if empty_comment_count > 5:
            findings.append(f"INFLATION: {empty_comment_count} empty comments")
        if placeholder_count > 0:
            findings.append(f"PLACEHOLDER: {placeholder_count} TODOs")
        if semantic_slop["self_assignments"] > 0:
            findings.append(f"SEMANTIC_SLOP: {semantic_slop['self_assignments']} self-assignments")
        if semantic_slop["empty_loops"] > 0:
            findings.append(f"SEMANTIC_SLOP: {semantic_slop['empty_loops']} empty loops")

        return {
            "ldr_score": ldr_score,
            "ldr_threshold": ldr_threshold,
            "semantic_slop": semantic_slop,
            "placeholder_count": placeholder_count,
            "findings": findings,
            "line_count": total_lines
        }


# ==========================================
# Governance Service (Main Entry Point)
# ==========================================

class _SlopGovernanceService:
    """
    The main governance service with timeout/degradation protection.
    This is the class that Hermes Agent should instantiate and call.
    
    Configuration is read from ~/.hermes/config.yaml under the 
    'slop_governance' section. If not configured, defaults are used.
    
    Example config.yaml section:
        slop_governance:
            enabled: true
            timeout_ms: 500
            linkage_threshold: 3
            block_on_high_severity: true
            degrade_on_timeout: true
            large_file_threshold: 2000
            default_ldr_threshold: 0.6
            min_ldr_threshold: 0.15
    """
    
    DEFAULT_TIMEOUT_MS = 500  # 500ms timeout
    LARGE_FILE_LINES_THRESHOLD = 2000  # Degrade for very large files
    LINKAGE_BLOCK_THRESHOLD = 3  # Multi-issue linkage threshold

    def __init__(self, timeout_ms: int = None):
        self.text_scanner = _SlopTextScanner()
        self.code_scanner = _SlopCodeScanner()
        
        # Try to load config from Hermes config.yaml
        self._load_config()
        
        # Use config value or provided override or default
        self.timeout_ms = timeout_ms or self.config.get("timeout_ms", self.DEFAULT_TIMEOUT_MS)
        self.LINKAGE_BLOCK_THRESHOLD = self.config.get("linkage_threshold", self.LINKAGE_BLOCK_THRESHOLD)
        self.LARGE_FILE_LINES_THRESHOLD = self.config.get("large_file_threshold", self.LARGE_FILE_LINES_THRESHOLD)
        
        # Update code scanner thresholds from config
        if "default_ldr_threshold" in self.config:
            self.code_scanner.default_ldr_threshold = self.config["default_ldr_threshold"]
        if "min_ldr_threshold" in self.config:
            self.code_scanner.min_ldr_threshold = self.config["min_ldr_threshold"]
    
    def _load_config(self) -> None:
        """Load slop governance configuration from Hermes config.yaml."""
        self.config = {
            "enabled": True,
            "timeout_ms": self.DEFAULT_TIMEOUT_MS,
            "linkage_threshold": self.LINKAGE_BLOCK_THRESHOLD,
            "block_on_high_severity": True,
            "degrade_on_timeout": True,
            "large_file_threshold": self.LARGE_FILE_LINES_THRESHOLD,
            "default_ldr_threshold": 0.6,
            "min_ldr_threshold": 0.15,
        }
        
        try:
            # Try to import Hermes config loader
            from hermes_cli.config import load_config, cfg_get
            cfg = load_config()
            
            # Read slop_governance section
            slop_cfg = cfg_get(cfg, "slop_governance")
            if isinstance(slop_cfg, dict):
                # Update defaults with config values
                for key in self.config:
                    if key in slop_cfg:
                        self.config[key] = slop_cfg[key]
        except ImportError:
            pass  # Hermes config not available, use defaults
        except Exception:
            pass  # Config loading failed, use defaults
    
    def is_enabled(self) -> bool:
        """Check if slop governance is enabled."""
        return self.config.get("enabled", True)

    def _execute_with_timeout(self, func: Callable, *args, **kwargs) -> dict:
        """Execute a function with true timeout via threading."""
        result_container = {"result": None, "error": None, "completed": False}
        start_time = __import__('time').perf_counter()

        def target():
            try:
                result_container["result"] = func(*args, **kwargs)
            except Exception as e:
                result_container["error"] = str(e)
            finally:
                result_container["completed"] = True

        thread = threading.Thread(target=target, daemon=True)
        thread.start()
        thread.join(timeout=self.timeout_ms / 1000.0)

        elapsed_ms = (__import__('time').perf_counter() - start_time) * 1000

        if not result_container["completed"]:
            return {
                "status": "TIMEOUT",
                "result": None,
                "elapsed_ms": elapsed_ms,
                "degraded": True,
                "error": f"Governance check exceeded {self.timeout_ms}ms budget"
            }
        
        if result_container["error"]:
            return {
                "status": "ERROR",
                "result": None,
                "elapsed_ms": elapsed_ms,
                "degraded": True,
                "error": result_container["error"]
            }
        
        return {
            "status": "OK",
            "result": result_container["result"],
            "elapsed_ms": elapsed_ms,
            "degraded": False
        }

    def check_gene_quality(self, gene_id: str, content: str) -> GovernanceResult:
        """
        Check the quality of a new gene (AI-learned knowledge).
        Uses multi-layer text scanning with timeout protection.
        """
        def _do_check():
            findings = self.text_scanner.scan(content)
            total_findings = len(findings)
            high_findings = [f for f in findings if f.severity.value in ("high", "critical")]
            
            if high_findings:
                return "QUARANTINED", True, f"High-severity slop: {[f.pattern_name for f in high_findings]}"
            elif total_findings >= self.LINKAGE_BLOCK_THRESHOLD:
                return "QUARANTINED", True, f"Multi-issue linkage ({total_findings} issues >= {self.LINKAGE_BLOCK_THRESHOLD} threshold)"
            elif findings:
                return "WARNED", False, f"Minor slop: {total_findings} issues"
            else:
                return "PASSED", False, "Clean"

        outcome = self._execute_with_timeout(_do_check)
        
        if outcome["degraded"]:
            # On timeout/error, allow the gene but flag it
            return GovernanceResult(
                status="WARNED",
                is_blocked=False,
                reason=f"Governance degraded: {outcome.get('error', 'timeout')}. Gene allowed with warning.",
                execution_time_ms=outcome["elapsed_ms"],
                degraded=True
            )
        
        status, is_blocked, reason = outcome["result"]
        return GovernanceResult(
            status=status,
            is_blocked=is_blocked,
            reason=reason,
            execution_time_ms=outcome["elapsed_ms"]
        )

    def check_code_quality(self, filename: str, code: str) -> GovernanceResult:
        """
        Check the quality of generated code.
        Uses AST analysis and multi-layer scanning with timeout protection.
        For very large files, auto-degrades to lightweight checking.
        """
        lines = code.split('\n')
        line_count = len(lines)
        
        def _do_check():
            # Smart degradation for very large files
            if line_count > self.LARGE_FILE_LINES_THRESHOLD:
                # Check only first 500 lines for large files
                code_sample = '\n'.join(lines[:500])
                results = self.code_scanner.scan(code_sample, filename)
                results["findings"].append(
                    f"LARGE_FILE_DEGRADED: Full AST analysis skipped for {line_count}-line file. "
                    "Only first 500 lines checked."
                )
            else:
                results = self.code_scanner.scan(code, filename)
            
            is_blocked = False
            reasons = []
            
            # Check individual metrics
            if results["ldr_score"] < results["ldr_threshold"]:
                is_blocked = True
                reasons.append(f"LDR {results['ldr_score']:.2f} < {results['ldr_threshold']:.2f}")
            if results["placeholder_count"] > 0:
                is_blocked = True
                reasons.append(f"Placeholders: {results['placeholder_count']}")
            if results["semantic_slop"]["self_assignments"] > 0:
                is_blocked = True
                reasons.append(f"Self-assignments: {results['semantic_slop']['self_assignments']}")
            if results["semantic_slop"]["empty_loops"] > 0:
                is_blocked = True
                reasons.append(f"Empty loops: {results['semantic_slop']['empty_loops']}")
            
            # Multi-issue linkage
            total_issues = len(results["findings"])
            if not is_blocked and total_issues >= self.LINKAGE_BLOCK_THRESHOLD:
                is_blocked = True
                reasons.append(f"Multi-issue linkage ({total_issues} issues)")

            if is_blocked:
                return "BLOCKED", True, "; ".join(reasons)
            else:
                return "PASSED", False, "Quality OK"

        outcome = self._execute_with_timeout(_do_check)
        
        if outcome["degraded"]:
            # On timeout/error, allow the code but flag it
            return GovernanceResult(
                status="WARNED",
                is_blocked=False,
                reason=f"Governance degraded: {outcome.get('error', 'timeout')}. Code allowed with warning.",
                execution_time_ms=outcome["elapsed_ms"],
                degraded=True
            )
        
        status, is_blocked, reason = outcome["result"]
        return GovernanceResult(
            status=status,
            is_blocked=is_blocked,
            reason=reason,
            execution_time_ms=outcome["elapsed_ms"]
        )


# ==========================================
# Module-Level Singleton & Public API
# ==========================================

# Create a default instance
_default_service = _SlopGovernanceService()


def get_governance_service(timeout_ms: int = None) -> _SlopGovernanceService:
    """
    Get the governance service instance.
    Returns a default instance or creates a new one with custom timeout.
    """
    if timeout_ms is None:
        return _default_service
    return _SlopGovernanceService(timeout_ms=timeout_ms)


def check_gene_quality(gene_id: str, content: str) -> GovernanceResult:
    """
    Public API: Check the quality of a gene/skill (AI-learned knowledge).
    
    Args:
        gene_id: Unique identifier for the gene/skill
        content: The text content of the gene/skill
        
    Returns:
        GovernanceResult with status and metrics
    """
    return _default_service.check_gene_quality(gene_id, content)


def check_code_quality(filename: str, code: str) -> GovernanceResult:
    """
    Public API: Check the quality of generated code.
    
    Args:
        filename: The target file path (used for dynamic thresholding)
        code: The source code content
        
    Returns:
        GovernanceResult with status and metrics
    """
    return _default_service.check_code_quality(filename, code)


# ==========================================
# Example Usage (for reference)
# ==========================================

if __name__ == "__main__":
    # Example: Check a gene
    result = check_gene_quality(
        "test_gene",
        "Strategy: This is the ONLY way to do industry-leading REST APIs. "
        "My apologies for any confusion. Please excuse the trouble."
    )
    print(f"Gene Check: {result.status} ({result.reason})")
    print(f"Time: {result.execution_time_ms:.2f}ms, Degraded: {result.degraded}")
    
    # Example: Check code
    result = check_code_quality(
        "app/test.py",
        """
        # TODO: implement this
        # FIXME: fix this
        pass
        
        def do_nothing(x):
            x = x  # self-assignment
            while True:
                pass  # empty loop
        """
    )
    print(f"\nCode Check: {result.status} ({result.reason})")
    print(f"Time: {result.execution_time_ms:.2f}ms, Degraded: {result.degraded}")