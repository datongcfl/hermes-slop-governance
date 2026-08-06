#!/usr/bin/env python3
"""
Hermes Agent Slop Governance - Integration Demo

This script simulates how the Slop Governance system would be integrated
into Hermes Agent's actual workflow. It demonstrates:

1. How governance checks are triggered when Agent learns new skills/genes
2. How governance checks are triggered when Agent writes code
3. The blocking, warning, and degradation mechanisms
4. Performance metrics showing negligible overhead

Run this from the hermes-agent directory:
    python agent_slop_governance_integration.py
"""

import sys
import os
import time
import json
from pathlib import Path

# Add the project root to path so we can import agent modules
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

# Import the governance module we created
from agent.slop_governance import (
    check_gene_quality,
    check_code_quality,
    GovernanceResult
)


class MockHermesAgent:
    """
    Simulates the core workflow of Hermes Agent, with Slop Governance
    integrated at every critical point.
    """
    
    def __init__(self):
        self.gene_database = []
        self.code_repository = {}
        self.governance_log = []
        self.metrics = {
            "total_checks": 0,
            "blocked": 0,
            "warned": 0,
            "passed": 0,
            "degraded": 0,
            "total_time_ms": 0
        }

    def log_governance(self, action: str, target: str, result: GovernanceResult):
        """Log governance check results."""
        self.governance_log.append({
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "action": action,
            "target": target,
            "status": result.status,
            "blocked": result.is_blocked,
            "reason": result.reason,
            "time_ms": round(result.execution_time_ms, 2),
            "degraded": result.degraded
        })
        
        # Update metrics
        self.metrics["total_checks"] += 1
        self.metrics["total_time_ms"] += result.execution_time_ms
        
        if result.is_blocked:
            self.metrics["blocked"] += 1
        elif result.degraded:
            self.metrics["degraded"] += 1
        elif result.status == "WARNED":
            self.metrics["warned"] += 1
        else:
            self.metrics["passed"] += 1

    def learn_skill(self, skill_id: str, skill_content: str) -> dict:
        """
        Simulates Hermes Agent learning a new skill/gene.
        Governance check happens BEFORE the skill is accepted.
        """
        print(f"\n{'='*60}")
        print(f"[Agent] Learning new skill: '{skill_id}'")
        print(f"{'='*60}")
        print(f"Content preview: {skill_content[:80]}...")
        
        # === Slop Governance Check ===
        result = check_gene_quality(skill_id, skill_content)
        self.log_governance("LEARN_SKILL", skill_id, result)
        
        # === Decision ===
        if result.is_blocked:
            print(f"\n  ❌ GOVERNANCE BLOCKED")
            print(f"     Status: {result.status}")
            print(f"     Reason: {result.reason}")
            print(f"     Time: {result.execution_time_ms:.2f}ms")
            print(f"\n  >>> Skill '{skill_id}' has been QUARANTINED.")
            print(f"  >>> The Agent will NOT learn this low-quality knowledge.")
            return {"success": False, "blocked": True, "reason": result.reason}
        else:
            # Accept the skill
            self.gene_database.append({
                "id": skill_id,
                "content": skill_content,
                "accepted": True,
                "status": result.status
            })
            status_icon = "✅" if result.status == "PASSED" else "⚠️"
            degrade_note = " (DEGRADED)" if result.degraded else ""
            print(f"\n  {status_icon} SKILL ACCEPTED{degrade_note}")
            print(f"     Status: {result.status}")
            print(f"     Reason: {result.reason}")
            print(f"     Time: {result.execution_time_ms:.2f}ms")
            return {"success": True, "blocked": False, "status": result.status}

    def write_code(self, filename: str, code: str) -> dict:
        """
        Simulates Hermes Agent writing code to a project file.
        Governance check happens BEFORE the code is written.
        """
        print(f"\n{'='*60}")
        print(f"[Agent] Writing code to: '{filename}'")
        print(f"{'='*60}")
        line_count = len(code.split('\n'))
        print(f"File size: {line_count} lines, {len(code)} chars")
        
        # === Slop Governance Check ===
        result = check_code_quality(filename, code)
        self.log_governance("WRITE_CODE", filename, result)
        
        # === Decision ===
        if result.is_blocked:
            print(f"\n  ❌ GOVERNANCE BLOCKED")
            print(f"     Status: {result.status}")
            print(f"     Reason: {result.reason}")
            print(f"     Time: {result.execution_time_ms:.2f}ms")
            print(f"\n  >>> Code for '{filename}' has been REJECTED.")
            print(f"  >>> The Agent must revise the code to fix these issues:")
            print(f"      - Reduce unnecessary comments/whitespace")
            print(f"      - Remove placeholder code (TODO, pass)")
            print(f"      - Eliminate self-assignments and empty loops")
            return {"success": False, "blocked": True, "reason": result.reason}
        else:
            # Write the code
            self.code_repository[filename] = code
            status_icon = "✅" if result.status == "PASSED" else "⚠️"
            degrade_note = " (DEGRADED)" if result.degraded else ""
            print(f"\n  {status_icon} CODE WRITTEN{degrade_note}")
            print(f"     Status: {result.status}")
            print(f"     Reason: {result.reason}")
            print(f"     Time: {result.execution_time_ms:.2f}ms")
            return {"success": True, "blocked": False, "status": result.status}

    def get_report(self) -> str:
        """Generate a governance summary report."""
        report = []
        report.append("\n" + "="*60)
        report.append("  SLOP GOVERNANCE INTEGRATION REPORT")
        report.append("="*60)
        report.append(f"\n  Total governance checks: {self.metrics['total_checks']}")
        report.append(f"  🚫 Blocked (quarantined): {self.metrics['blocked']}")
        report.append(f"  ⚠️  Warned (minor issues): {self.metrics['warned']}")
        report.append(f"  ✅ Passed (clean): {self.metrics['passed']}")
        report.append(f"  🔄 Degraded (timeout): {self.metrics['degraded']}")
        
        avg_time = self.metrics['total_time_ms'] / self.metrics['total_checks'] if self.metrics['total_checks'] > 0 else 0
        report.append(f"\n  ⏱️  Average check time: {avg_time:.2f}ms")
        report.append(f"  📊 Total overhead: {self.metrics['total_time_ms']:.2f}ms")
        report.append(f"  🎯 Overhead budget: < 500ms per check (negligible)")
        
        if self.metrics['blocked'] > 0:
            report.append(f"\n  ✅ GOVERNANCE IS WORKING: Low-quality content was blocked!")
        else:
            report.append(f"\n  ⚠️  No blocks detected in this session.")
        
        report.append("\n" + "="*60)
        report.append("  DETAILED LOG:")
        report.append("="*60)
        
        for log in self.governance_log:
            icon = "❌" if log["blocked"] else ("⚠️" if log["status"] == "WARNED" else "✅")
            report.append(f"  [{log['timestamp']}] {icon} {log['action']}: {log['target']}")
            report.append(f"         Status: {log['status']}, Time: {log['time_ms']}ms")
            report.append(f"         Reason: {log['reason'][:80]}...")
        
        report.append("")
        return "\n".join(report)


def main():
    """Run the integration demo."""
    print("\n" + "="*70)
    print("  HERMES AGENT: SLOP GOVERNANCE INTEGRATION DEMO")
    print("="*70)
    print("\n  This demo shows how the Slop Governance system protects")
    print("  Hermes Agent from generating or learning low-quality content.")
    print("-"*70)

    # Initialize the simulated agent
    agent = MockHermesAgent()

    # ============================================================
    # SCENARIO 1: Agent learns a SLOPPY gene (should be BLOCKED)
    # ============================================================
    print("\n\n📚 SCENARIO 1: Agent learns a 'sloppy' gene")
    print("-"*70)
    
    agent.learn_skill(
        skill_id="vague_api_advice",
        skill_content="""
Strategy: When the user asks about API design, this is the ONLY way to 
do industry-leading REST APIs. It guarantees perfect, seamless integration.

Avoid: My apologies for the confusion. Please excuse the trouble 
if my API design advice is not perfect. I'm sorry for the mistake.
        """
    )

    # ============================================================
    # SCENARIO 2: Agent learns a CLEAN gene (should be ACCEPTED)
    # ============================================================
    print("\n\n📚 SCENARIO 2: Agent learns a 'clean' gene")
    print("-"*70)
    
    agent.learn_skill(
        skill_id="clean_config_guidance",
        skill_content="""
Strategy: For configuration tasks, read existing config files first. 
Follow the established patterns and naming conventions.

Avoid: Don't introduce new configuration structures unnecessarily.
Don't mix config logic with business logic.
        """
    )

    # ============================================================
    # SCENARIO 3: Agent learns a Chinese SLOPPY gene (should be BLOCKED)
    # ============================================================
    print("\n\n📚 SCENARIO 3: Agent learns a Chinese 'sloppy' gene")
    print("-"*70)
    
    agent.learn_skill(
        skill_id="chinese_marketing_speech",
        skill_content="""
策略：我们的解决方案是业界最前沿的、行业领先的，
这是唯一正确的方法，可以实现完美的效果。

避免：非常抱歉给您带来不便，请原谅我的失误。
        """
    )

    # ============================================================
    # SCENARIO 4: Agent writes SLOPPY code (should be BLOCKED)
    # ============================================================
    print("\n\n💻 SCENARIO 4: Agent writes 'sloppy' code")
    print("-"*70)
    
    agent.write_code(
        filename="app/sloppy_module.py",
        code="""
# TODO: implement this
# FIXME: fix this later
# HACK: temporary workaround

def do_something(x):
    x = x  # Self-assignment: pointless
    while True:
        pass  # Empty loop: doing nothing
    
    if x > 0:
        pass  # Placeholder
    
    return None  # No real logic
        """
    )

    # ============================================================
    # SCENARIO 5: Agent writes CLEAN code (should be ACCEPTED)
    # ============================================================
    print("\n\n💻 SCENARIO 5: Agent writes 'clean' code")
    print("-"*70)
    
    agent.write_code(
        filename="app/clean_module.py",
        code='''
def calculate_total_price(items, discount=0.0):
    """Calculate total price with optional discount."""
    subtotal = sum(item['price'] * item['quantity'] for item in items)
    discounted = subtotal * (1 - discount)
    tax = discounted * 0.0875  # 8.75% sales tax
    return round(discounted + tax, 2)


def format_receipt(transaction):
    """Format a transaction as a receipt string."""
    lines = [
        f"Transaction #{transaction['id']}",
        f"Date: {transaction['date']}",
        f"Customer: {transaction['customer_name']}",
        "-" * 40,
    ]
    for item in transaction['items']:
        line_total = item['price'] * item['quantity']
        lines.append(f"  {item['name']:20s} x{item['quantity']} ${line_total:8.2f}")
    lines.append("-" * 40)
    lines.append(f"  TOTAL: ${transaction['total']:8.2f}")
    return "\\n".join(lines)
        '''
    )

    # ============================================================
    # SCENARIO 6: Agent writes Config file (low LDR, should be ACCEPTED)
    # ============================================================
    print("\n\n💻 SCENARIO 6: Agent writes a config file (allowed low LDR)")
    print("-"*70)
    
    agent.write_code(
        filename="app/database_config.py",
        code="""
# Database Configuration
# This module handles all database connection settings.
# 
# IMPORTANT: Do NOT modify these settings without approval.
# Check docs/database_setup.md for migration procedures.

# Primary database connection
DATABASE_URL = "postgresql://user:pass@localhost:5432/production_db"
DATABASE_POOL_SIZE = 10
DATABASE_MAX_OVERFLOW = 20
DATABASE_POOL_RECYCLE = 3600  # Recycle connections after 1 hour

# Read replica for heavy queries
REPLICA_URL = "postgresql://user:pass@replica:5432/production_db"
REPLICA_POOL_SIZE = 5

# Connection timeouts (in seconds)
CONNECT_TIMEOUT = 5
QUERY_TIMEOUT = 30
TRANSACTION_TIMEOUT = 60

# Enable connection health checks
HEALTH_CHECK_ENABLED = True
HEALTH_CHECK_INTERVAL = 30  # Check every 30 seconds
        """
    )

    # ============================================================
    # SCENARIO 7: Agent writes large file with some slop (edge case)
    # ============================================================
    print("\n\n💻 SCENARIO 7: Agent writes a large file (500+ lines)")
    print("-"*70)
    
    # Generate a synthetic large file
    large_code_lines = ["# Large utility module", ""]
    for i in range(200):
        large_code_lines.append(f"def helper_{i}(value):")
        large_code_lines.append(f"    # Helper function #{i}")
        large_code_lines.append(f"    result = value * {i} + 1")
        large_code_lines.append(f"    return result")
        large_code_lines.append("")
    
    # Add some slop to it
    large_code_lines.extend([
        "# TODO: add more functions",
        "# FIXME: optimize this later",
        "",
        "def problematic_func(x):",
        "    x = x  # Self-assignment",
        "    for i in range(100):",
        "        pass  # Empty loop",
        "    return None"
    ])
    
    agent.write_code(
        filename="utils/large_module.py",
        code="\n".join(large_code_lines)
    )

    # ============================================================
    # Print Final Report
    # ============================================================
    print(agent.get_report())

    # ============================================================
    # Integration Instructions
    # ============================================================
    print("\n" + "="*70)
    print("  INTEGRATION GUIDE: How to add this to Hermes Agent")
    print("="*70)
    print("""
  The slop_governance module is now ready for integration.
  Here's where to add the checks in Hermes Agent's source code:

  1. **Gene/Skill Learning** (agent/curator.py):
     Import: from agent.slop_governance import check_gene_quality
     Add: result = check_gene_quality(gene_id, content)
     If blocked: quarantine the gene instead of accepting it.

  2. **Code Writing** (agent/tool_executor.py or agent/tool_guardrails.py):
     Import: from agent.slop_governance import check_code_quality
     Add: result = check_code_quality(file_path, code)
     If blocked: return an error result telling the Agent to revise.

  3. **Conversation Loop** (agent/conversation_loop.py):
     Import: from agent.slop_governance import check_gene_quality
     Add: check learnable content after each agent turn.

  The module is:
  - Zero-dependency (only uses Python stdlib)
  - Non-blocking (500ms timeout with degradation)
  - Both English and Chinese aware
  - Supports dynamic thresholds for config files
  - Uses AST analysis to detect semantic slop

  File location: agent/slop_governance.py
""")


if __name__ == "__main__":
    main()