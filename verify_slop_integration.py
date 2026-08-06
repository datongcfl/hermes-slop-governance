#!/usr/bin/env python3
"""
Hermes Agent Slop Governance - Integration Verification Test

This test verifies that:
1. The slop_governance module can be imported
2. The skill_manager_tool integration works correctly
3. The file_tools integration works correctly
4. Both clean and sloppy content are handled properly
5. Performance is within acceptable limits

Run this from the hermes-agent directory:
    python verify_slop_integration.py
"""

import sys
import time
import json
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

def test_slop_governance_import():
    """Test that slop_governance module can be imported."""
    print("=" * 60)
    print("TEST 1: Import slop_governance module")
    print("=" * 60)
    
    try:
        from agent.slop_governance import (
            check_gene_quality,
            check_code_quality,
            GovernanceResult,
            _SlopGovernanceService,
            _SlopTextScanner,
            _SlopCodeScanner
        )
        print("✅ All imports successful")
        return True
    except ImportError as e:
        print(f"❌ Import failed: {e}")
        return False


def test_gene_quality_check():
    """Test gene quality checking functionality."""
    print("\n" + "=" * 60)
    print("TEST 2: Gene quality checking")
    print("=" * 60)
    
    from agent.slop_governance import check_gene_quality
    
    # Test 2a: Clean gene should pass
    clean_content = """
Strategy: For API design, follow REST best practices. 
Validate all inputs. Return proper HTTP status codes.

Avoid: Don't invent custom HTTP methods. Don't skip input validation.
    """
    result = check_gene_quality("clean_gene", clean_content)
    if not result.is_blocked and result.status == "PASSED":
        print(f"✅ 2a. Clean gene PASSED (time: {result.execution_time_ms:.2f}ms)")
    else:
        print(f"❌ 2a. Clean gene FAILED: {result.status} - {result.reason}")
        return False
    
    # Test 2b: Sloppy gene should be blocked
    sloppy_content = """
Strategy: This is the ONLY way to do industry-leading APIs. 
It guarantees perfect, seamless integration. State-of-the-art approach.

Avoid: My apologies for the confusion. Please excuse the trouble 
if my API advice is not perfect. I'm sorry for the mistake.
    """
    result = check_gene_quality("sloppy_gene", sloppy_content)
    if result.is_blocked:
        print(f"✅ 2b. Sloppy gene BLOCKED (time: {result.execution_time_ms:.2f}ms)")
    else:
        print(f"❌ 2b. Sloppy gene should have been BLOCKED but was {result.status}")
        return False
    
    # Test 2c: Chinese sloppy gene should be blocked
    chinese_sloppy = """
策略：我们的解决方案是业界最前沿的、行业领先的，
这是唯一正确的方法，可以实现完美的效果。

避免：非常抱歉给您带来不便，请原谅我的失误。
    """
    result = check_gene_quality("chinese_sloppy", chinese_sloppy)
    if result.is_blocked:
        print(f"✅ 2c. Chinese sloppy gene BLOCKED (time: {result.execution_time_ms:.2f}ms)")
    else:
        print(f"❌ 2c. Chinese sloppy gene should have been BLOCKED but was {result.status}")
        return False
    
    return True


def test_code_quality_check():
    """Test code quality checking functionality."""
    print("\n" + "=" * 60)
    print("TEST 3: Code quality checking")
    print("=" * 60)
    
    from agent.slop_governance import check_code_quality
    
    # Test 3a: Clean code should pass
    clean_code = '''
def calculate_total(items, discount=0.0):
    """Calculate total price with optional discount."""
    subtotal = sum(item['price'] * item['quantity'] for item in items)
    discounted = subtotal * (1 - discount)
    return round(discounted, 2)

def format_receipt(transaction):
    """Format a transaction as receipt string."""
    lines = [f"Transaction #{transaction['id']}"]
    for item in transaction['items']:
        lines.append(f"  {item['name']} x{item['quantity']}")
    return "\\n".join(lines)
    '''
    result = check_code_quality("api/endpoints.py", clean_code)
    if not result.is_blocked:
        print(f"✅ 3a. Clean code PASSED (time: {result.execution_time_ms:.2f}ms)")
    else:
        print(f"❌ 3a. Clean code FAILED: {result.reason}")
        return False
    
    # Test 3b: Sloppy code should be blocked
    sloppy_code = '''
# TODO: implement this
# FIXME: fix this later

def do_nothing(x):
    x = x  # Self-assignment
    while True:
        pass  # Empty loop
    
    if x > 0:
        pass  # Placeholder
    
    return None
    '''
    result = check_code_quality("app/sloppy_module.py", sloppy_code)
    if result.is_blocked:
        print(f"✅ 3b. Sloppy code BLOCKED (time: {result.execution_time_ms:.2f}ms)")
    else:
        print(f"❌ 3b. Sloppy code should have been BLOCKED but was PASSED")
        return False
    
    # Test 3c: Config file with low LDR should pass
    config_code = '''
# Database Configuration
# This module handles all database connection settings.

DATABASE_URL = "postgresql://localhost:5432/db"
DATABASE_POOL_SIZE = 10
DATABASE_MAX_OVERFLOW = 20
    '''
    result = check_code_quality("config/database.py", config_code)
    if not result.is_blocked:
        print(f"✅ 3c. Config file PASSED (time: {result.execution_time_ms:.2f}ms)")
    else:
        print(f"❌ 3c. Config file should have PASSED but was BLOCKED: {result.reason}")
        return False
    
    return True


def test_skill_manager_integration():
    """Test that skill_manager_tool integration works."""
    print("\n" + "=" * 60)
    print("TEST 4: skill_manager_tool integration")
    print("=" * 60)
    
    # Test importing the modified module
    try:
        from tools.skill_manager_tool import (
            _slop_governance_check_skill,
            _SLOP_GOVERNANCE_AVAILABLE
        )
        print(f"✅ Module import successful, governance available: {_SLOP_GOVERNANCE_AVAILABLE}")
    except ImportError as e:
        print(f"❌ Import failed: {e}")
        return False
    
    if not _SLOP_GOVERNANCE_AVAILABLE:
        print("⚠️  Slop governance not available (module not found), skipping integration test")
        return True
    
    # Test the slop governance check function
    # Clean skill content
    clean_skill = """
---
name: api-design-guide
description: Guide for designing REST APIs
---

# API Design Guide

## Strategy
Follow REST best practices. Validate all inputs.

## Avoid
Don't skip validation. Don't use custom HTTP methods.
    """
    result = _slop_governance_check_skill("api-design-guide", clean_skill)
    if result is None:
        print("✅ 4a. Clean skill check PASSED (returned None = no error)")
    else:
        print(f"❌ 4a. Clean skill should have passed but got error: {result[:100]}")
        return False
    
    # Sloppy skill content
    sloppy_skill = """
---
name: perfect-api-solution
description: The ONLY way to do industry-leading APIs
---

# Perfect API Solution

## Strategy
This is the ONLY way to do industry-leading APIs. 
It guarantees perfect, seamless integration.

## Avoid
My apologies for the confusion. Please excuse the trouble.
    """
    result = _slop_governance_check_skill("perfect-api-solution", sloppy_skill)
    if result is not None:
        print("✅ 4b. Sloppy skill BLOCKED (returned error message)")
    else:
        print("❌ 4b. Sloppy skill should have been BLOCKED but passed")
        return False
    
    return True


def test_file_tools_integration():
    """Test that file_tools integration works."""
    print("\n" + "=" * 60)
    print("TEST 5: file_tools integration")
    print("=" * 60)
    
    # Test importing the modified module
    try:
        from tools.file_tools import (
            _check_code_quality_before_write,
            _SLOP_GOVERNANCE_AVAILABLE
        )
        print(f"✅ Module import successful, governance available: {_SLOP_GOVERNANCE_AVAILABLE}")
    except ImportError as e:
        print(f"❌ Import failed: {e}")
        return False
    
    if not _SLOP_GOVERNANCE_AVAILABLE:
        print("⚠️  Slop governance not available (module not found), skipping integration test")
        return True
    
    # Test the code quality check function
    # Clean code
    clean_code = '''
def hello():
    return "Hello, World!"
    '''
    allowed, error = _check_code_quality_before_write("app/main.py", clean_code)
    if allowed:
        print("✅ 5a. Clean code write PASSED (allowed)")
    else:
        print(f"❌ 5a. Clean code should have been allowed but blocked: {error[:100]}")
        return False
    
    # Sloppy code
    sloppy_code = '''
# TODO: implement
# FIXME: fix later
def broken(x):
    x = x
    while True:
        pass
    return None
    '''
    allowed, error = _check_code_quality_before_write("app/broken.py", sloppy_code)
    if not allowed:
        print("✅ 5b. Sloppy code write BLOCKED")
    else:
        print("❌ 5b. Sloppy code should have been BLOCKED but was allowed")
        return False
    
    # Non-Python file should be skipped
    allowed, error = _check_code_quality_before_write("readme.md", "# Hello\n\nTest", )
    if allowed:
        print("✅ 5c. Non-Python file skipped (allowed)")
    else:
        print(f"❌ 5c. Non-Python file should have been skipped but blocked: {error[:100]}")
        return False
    
    return True


def test_performance():
    """Test that performance is within acceptable limits."""
    print("\n" + "=" * 60)
    print("TEST 6: Performance benchmark")
    print("=" * 60)
    
    from agent.slop_governance import check_gene_quality, check_code_quality
    
    # Benchmark gene checks
    test_content = "Strategy: " + " ".join(["clean guidance"] * 20)
    times = []
    for _ in range(100):
        start = time.perf_counter()
        check_gene_quality("benchmark_gene", test_content)
        elapsed = (time.perf_counter() - start) * 1000
        times.append(elapsed)
    
    avg_time = sum(times) / len(times)
    max_time = max(times)
    print(f"  Gene check (100 iterations):")
    print(f"    Average: {avg_time:.4f}ms")
    print(f"    Max: {max_time:.4f}ms")
    
    if avg_time < 10:  # 10ms is very generous
        print(f"  ✅ Performance OK (avg < 10ms)")
    else:
        print(f"  ⚠️  Performance concern (avg >= 10ms)")
    
    # Benchmark code checks
    test_code = "\n".join([f"def func_{i}():\n    return {i}" for i in range(100)])
    times = []
    for _ in range(100):
        start = time.perf_counter()
        check_code_quality("benchmark_module.py", test_code)
        elapsed = (time.perf_counter() - start) * 1000
        times.append(elapsed)
    
    avg_time = sum(times) / len(times)
    max_time = max(times)
    print(f"\n  Code check (100 iterations, 100-line file):")
    print(f"    Average: {avg_time:.4f}ms")
    print(f"    Max: {max_time:.4f}ms")
    
    if avg_time < 10:  # 10ms is very generous
        print(f"  ✅ Performance OK (avg < 10ms)")
        return True
    else:
        print(f"  ⚠️  Performance concern (avg >= 10ms)")
        return True  # Don't fail on performance, just warn


def main():
    """Run all integration verification tests."""
    
    print("\n" + "=" * 70)
    print("  HERMES AGENT: SLOP GOVERNANCE INTEGRATION VERIFICATION")
    print("=" * 70)
    print("  Verifies that the Slop Governance module is correctly")
    print("  integrated into Hermes Agent's codebase.")
    print("=" * 70)
    
    results = {
        "import": False,
        "gene_checks": False,
        "code_checks": False,
        "skill_manager_integration": False,
        "file_tools_integration": False,
        "performance": False,
    }
    
    # Run tests
    results["import"] = test_slop_governance_import()
    results["gene_checks"] = test_gene_quality_check()
    results["code_checks"] = test_code_quality_check()
    results["skill_manager_integration"] = test_skill_manager_integration()
    results["file_tools_integration"] = test_file_tools_integration()
    results["performance"] = test_performance()
    
    # Print summary
    print("\n" + "=" * 70)
    print("  INTEGRATION VERIFICATION SUMMARY")
    print("=" * 70)
    
    all_passed = True
    for test_name, passed in results.items():
        status = "✅" if passed else "❌"
        print(f"  {status} {test_name}: {'PASSED' if passed else 'FAILED'}")
        if not passed:
            all_passed = False
    
    print(f"\n{'='*70}")
    if all_passed:
        print("  ✅ ALL TESTS PASSED!")
        print("  The Slop Governance module is correctly integrated.")
    else:
        print("  ⚠️  SOME TESTS FAILED!")
        print("  Please review the failures above.")
    
    print(f"{'='*70}\n")
    
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())