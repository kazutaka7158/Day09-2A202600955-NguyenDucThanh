#!/bin/bash

###############################################################################
# Day 09 Multi-Agent Architecture - Test Runner Script
#
# Chạy tất cả các tests cho hệ thống shopping assistant multi-agent
#
# Usage:
#   ./run_tests.sh              # Chạy tất cả tests
#   ./run_tests.sh --help       # Hiển thị help
#   ./run_tests.sh --single     # Chỉ chạy single tests (không batch)
#   ./run_tests.sh --batch      # Chỉ chạy batch test
###############################################################################

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
PYTHONPATH="src"
export PYTHONPATH

# Parse arguments
RUN_SINGLE=true
RUN_BATCH=true

while [[ $# -gt 0 ]]; do
    case $1 in
        --help)
            echo "Usage: $0 [OPTIONS]"
            echo ""
            echo "Options:"
            echo "  --help          Show this help message"
            echo "  --single        Only run single question tests"
            echo "  --batch         Only run batch test"
            echo "  --check-only    Only check syntax and imports"
            exit 0
            ;;
        --single)
            RUN_BATCH=false
            shift
            ;;
        --batch)
            RUN_SINGLE=false
            shift
            ;;
        --check-only)
            RUN_SINGLE=false
            RUN_BATCH=false
            shift
            ;;
        *)
            echo "Unknown option: $1"
            exit 1
            ;;
    esac
done

# ============================================================================
# Step 0: Check dependencies
# ============================================================================
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${BLUE}Step 0: Checking environment${NC}"
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"

if ! command -v python3 &> /dev/null; then
    echo -e "${RED}✗ Python 3 not found${NC}"
    exit 1
fi
echo -e "${GREEN}✓ Python 3 found${NC}"

python_version=$(python3 --version 2>&1 | awk '{print $2}')
echo -e "${GREEN}✓ Python version: $python_version${NC}"

if [ ! -f ".env" ]; then
    echo -e "${RED}✗ .env file not found${NC}"
    exit 1
fi
echo -e "${GREEN}✓ .env file found${NC}"

# ============================================================================
# Step 1: Check syntax
# ============================================================================
echo ""
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${BLUE}Step 1: Checking Python syntax${NC}"
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"

uv run python -m py_compile src/app/*.py src/provider/*.py src/rag/*.py 2>&1
if [ $? -eq 0 ]; then
    echo -e "${GREEN}✓ All Python files have valid syntax${NC}"
else
    echo -e "${RED}✗ Syntax check failed${NC}"
    exit 1
fi

# Exit early if only checking syntax
if [ "$RUN_SINGLE" = false ] && [ "$RUN_BATCH" = false ]; then
    echo -e "${GREEN}✓ Syntax check passed${NC}"
    exit 0
fi

# ============================================================================
# Step 2: Create artifacts directory
# ============================================================================
echo ""
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${BLUE}Step 2: Creating artifacts directory${NC}"
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"

mkdir -p src/artifacts/traces
echo -e "${GREEN}✓ Artifacts directory ready${NC}"

# ============================================================================
# Step 3: Run single question tests
# ============================================================================
if [ "$RUN_SINGLE" = true ]; then
    echo ""
    echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
    echo -e "${BLUE}Step 3: Running single question tests${NC}"
    echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"

    # Test 1: Policy question
    echo ""
    echo -e "${YELLOW}Test Q01: Policy question${NC}"
    echo "Question: Chính sách hoàn trả hàng ra sao?"
    uv run python -m app.cli --question "Chính sách hoàn trả hàng ra sao?" \
        --trace-file src/artifacts/traces/q01_policy.json 2>/dev/null || true
    if [ -f src/artifacts/traces/q01_policy.json ]; then
        echo -e "${GREEN}✓ Q01 trace saved${NC}"
    fi
    echo ""

    # Test 2: Data question
    echo -e "${YELLOW}Test Q02: Data question (order lookup)${NC}"
    echo "Question: Đơn hàng 1971 bao giờ được giao?"
    uv run python -m app.cli --question "Đơn hàng 1971 bao giờ được giao?" \
        --trace-file src/artifacts/traces/q02_data.json 2>/dev/null || true
    if [ -f src/artifacts/traces/q02_data.json ]; then
        echo -e "${GREEN}✓ Q02 trace saved${NC}"
    fi
    echo ""

    # Test 3: Mixed question
    echo -e "${YELLOW}Test Q03: Mixed question (policy + data)${NC}"
    echo "Question: Đơn hàng 1971 có được hoàn trả không?"
    uv run python -m app.cli --question "Đơn hàng 1971 có được hoàn trả không?" \
        --trace-file src/artifacts/traces/q03_mixed.json 2>/dev/null || true
    if [ -f src/artifacts/traces/q03_mixed.json ]; then
        echo -e "${GREEN}✓ Q03 trace saved${NC}"
    fi
    echo ""

    # Test 4: Clarification needed
    echo -e "${YELLOW}Test Q04: Clarification needed${NC}"
    echo "Question: Voucher của tôi còn dùng được không?"
    uv run python -m app.cli --question "Voucher của tôi còn dùng được không?" \
        --trace-file src/artifacts/traces/q04_clarification.json 2>/dev/null || true
    if [ -f src/artifacts/traces/q04_clarification.json ]; then
        echo -e "${GREEN}✓ Q04 trace saved${NC}"
    fi
    echo ""

    # Test 5: Not found
    echo -e "${YELLOW}Test Q05: Not found${NC}"
    echo "Question: Kiểm tra đơn hàng 9999 giúp tôi"
    uv run python -m app.cli --question "Kiểm tra đơn hàng 9999 giúp tôi" \
        --trace-file src/artifacts/traces/q05_not_found.json 2>/dev/null || true
    if [ -f src/artifacts/traces/q05_not_found.json ]; then
        echo -e "${GREEN}✓ Q05 trace saved${NC}"
    fi
fi

# ============================================================================
# Step 4: Run batch test
# ============================================================================
if [ "$RUN_BATCH" = true ]; then
    echo ""
    echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
    echo -e "${BLUE}Step 4: Running batch test (22 test cases)${NC}"
    echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
    echo ""

    uv run python -m app.cli --batch --test-file data/test.json 2>&1 || true

    echo ""
    if [ -f src/artifacts/traces/summary.json ]; then
        echo -e "${GREEN}✓ Batch test summary:${NC}"
        uv run python << 'PYTHON_SCRIPT'
import json
with open("src/artifacts/traces/summary.json") as f:
    summary = json.load(f)
    passed = sum(1 for case in summary if case.get("passed", False))
    total = len(summary)
    print(f"  Passed: {passed}/{total}")
    print(f"  Pass rate: {passed/total*100:.1f}%")

    # Show failed cases
    failed = [case for case in summary if not case.get("passed", False)]
    if failed:
        print(f"\n  Failed cases:")
        for case in failed[:5]:
            print(f"    - {case['case_id']}: {case['question'][:50]}...")
PYTHON_SCRIPT
    fi
fi

# ============================================================================
# Step 5: Summary
# ============================================================================
echo ""
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${GREEN}✓ All tests completed!${NC}"
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""
echo "📁 Artifacts location: src/artifacts/traces/"
echo ""
echo "📊 Available traces:"
ls -1 src/artifacts/traces/ | grep -E "\.json$" | sed 's/^/  - /'
echo ""
echo "📝 Next steps:"
echo "  1. Review traces: cat src/artifacts/traces/q01_policy.json"
echo "  2. Check summary: cat src/artifacts/traces/summary.json"
echo "  3. View logs: tail -100 src/artifacts/traces/*.json"
echo ""
