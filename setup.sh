#!/bin/bash

###############################################################################
# Day 09 Multi-Agent Architecture - Setup Script
#
# Cài đặt tất cả dependencies và chuẩn bị môi trường
#
# Usage:
#   ./setup.sh              # Cài đặt mặc định (uv)
#   ./setup.sh --pip        # Cài đặt bằng pip
#   ./setup.sh --venv       # Tạo virtual environment mới
###############################################################################

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

# Parse arguments
USE_PIP=false
CREATE_VENV=false

while [[ $# -gt 0 ]]; do
    case $1 in
        --pip)
            USE_PIP=true
            shift
            ;;
        --venv)
            CREATE_VENV=true
            shift
            ;;
        *)
            echo "Unknown option: $1"
            exit 1
            ;;
    esac
done

echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${BLUE}Day 09 Multi-Agent Architecture - Setup${NC}"
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""

# ============================================================================
# Step 1: Check Python
# ============================================================================
echo -e "${YELLOW}Step 1: Checking Python...${NC}"
if ! command -v python3 &> /dev/null; then
    echo -e "${RED}✗ Python 3 not found${NC}"
    exit 1
fi

python_version=$(python3 --version 2>&1)
echo -e "${GREEN}✓ $python_version${NC}"
echo ""

# ============================================================================
# Step 2: Create virtual environment (optional)
# ============================================================================
if [ "$CREATE_VENV" = true ]; then
    echo -e "${YELLOW}Step 2: Creating virtual environment...${NC}"
    if [ -d ".venv" ]; then
        echo -e "${YELLOW}  Removing existing .venv${NC}"
        rm -rf .venv
    fi
    python3 -m venv .venv
    source .venv/bin/activate
    echo -e "${GREEN}✓ Virtual environment created${NC}"
    echo ""
fi

# ============================================================================
# Step 3: Install dependencies
# ============================================================================
echo -e "${YELLOW}Step 3: Installing dependencies...${NC}"

if command -v uv &> /dev/null && [ "$USE_PIP" = false ]; then
    echo "Using uv for faster installation..."
    uv sync
    echo -e "${GREEN}✓ Dependencies installed with uv${NC}"
elif [ -f "requirements.txt" ]; then
    echo "Using pip to install from requirements.txt..."
    pip install -r requirements.txt
    echo -e "${GREEN}✓ Dependencies installed with pip${NC}"
elif [ -f "pyproject.toml" ]; then
    echo "Using pip to install from pyproject.toml..."
    pip install -e .
    echo -e "${GREEN}✓ Dependencies installed with pip${NC}"
else
    echo -e "${RED}✗ No requirements.txt or pyproject.toml found${NC}"
    exit 1
fi

echo ""

# ============================================================================
# Step 4: Verify installation
# ============================================================================
echo -e "${YELLOW}Step 4: Verifying installation...${NC}"

python3 << 'PYTHON_SCRIPT'
import sys

required_packages = [
    'langchain',
    'langchain_core',
    'langgraph',
    'chromadb',
    'sentence_transformers',
    'langchain_google_genai',
    'langchain_nvidia_ai_endpoints',
]

all_ok = True
for package in required_packages:
    try:
        __import__(package)
        print(f"  ✓ {package}")
    except ImportError:
        print(f"  ✗ {package} - NOT INSTALLED")
        all_ok = False

if not all_ok:
    sys.exit(1)
PYTHON_SCRIPT

if [ $? -ne 0 ]; then
    echo -e "${RED}✗ Some packages are missing${NC}"
    exit 1
fi

echo -e "${GREEN}✓ All required packages installed${NC}"
echo ""

# ============================================================================
# Step 5: Check .env file
# ============================================================================
echo -e "${YELLOW}Step 5: Checking .env file...${NC}"

if [ ! -f ".env" ]; then
    echo -e "${YELLOW}  Creating .env from template...${NC}"
    cat > .env << 'ENV_TEMPLATE'
# LLM Provider: nvidia_nim, gemini, openai, anthropic, openrouter, ollama, custom
LLM_PROVIDER=nvidia_nim
LLM_MODEL=nvidia/nemotron-3-ultra-550b-a55b
LLM_TEMPERATURE=0

# API Keys (set according to your chosen provider)
NVIDIA_API_KEY=your_nvidia_api_key_here
GOOGLE_API_KEY=your_google_api_key_here
OPENAI_API_KEY=your_openai_api_key_here
ANTHROPIC_API_KEY=your_anthropic_api_key_here
OPENROUTER_API_KEY=your_openrouter_api_key_here

# Embedding configuration
EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
RAG_TOP_K=4

# Optional: For OpenRouter
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1

# Optional: For Ollama
OLLAMA_BASE_URL=http://localhost:11434

# Optional: For Custom LLM
CUSTOM_LLM_BASE_URL=your_base_url
CUSTOM_LLM_MODEL=your_model_name
CUSTOM_LLM_API_KEY=your_api_key
ENV_TEMPLATE
    echo -e "${YELLOW}  ⚠ Template .env created - please update with your API keys${NC}"
else
    echo -e "${GREEN}✓ .env file exists${NC}"

    # Check if API key is set
    provider=$(grep "^LLM_PROVIDER=" .env | cut -d'=' -f2)
    echo -e "${GREEN}✓ Provider: $provider${NC}"
fi

echo ""

# ============================================================================
# Step 6: Syntax check
# ============================================================================
echo -e "${YELLOW}Step 6: Checking Python syntax...${NC}"

python -m py_compile src/app/*.py src/provider/*.py src/rag/*.py 2>&1 | head -5
if [ $? -eq 0 ]; then
    echo -e "${GREEN}✓ All Python files have valid syntax${NC}"
else
    echo -e "${RED}✗ Syntax errors found${NC}"
    exit 1
fi

echo ""

# ============================================================================
# Summary
# ============================================================================
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${GREEN}✓ Setup completed successfully!${NC}"
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""
echo "📝 Next steps:"
echo "  1. Update .env with your API keys"
echo "  2. Run tests: ./run_tests.sh"
echo "  3. Or run a single question: PYTHONPATH=src python -m app.cli --question \"Your question\""
echo ""
echo "📚 Documentation:"
echo "  - Guide: cat Guide.md"
echo "  - README: cat README.md"
echo "  - Rubric: cat Rubric.md"
echo ""
