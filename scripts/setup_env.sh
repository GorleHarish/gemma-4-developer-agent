#!/usr/bin/env bash
set -e

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

echo "=== Gemma 4 Developer Agent Environment Setup ==="

# 1. Virtual Environment
if [ ! -d "venv" ]; then
    echo "Creating virtual environment in ./venv..."
    python3 -m venv venv
fi

echo "Activating virtual environment..."
source venv/bin/activate

# 2. Upgrade pip and install requirements
echo "Installing project dependencies..."
pip install --upgrade pip
pip install -r requirements.txt
pip install kaggle

# 3. Kaggle API token check
if [ ! -f "$HOME/.kaggle/kaggle.json" ]; then
    echo ""
    echo "⚠️  Note: Kaggle API credentials not found at ~/.kaggle/kaggle.json"
    echo "   To enable automatic kernel & dataset downloads:"
    echo "   1. Go to https://www.kaggle.com/settings -> API -> Create New Token"
    echo "   2. Place the downloaded 'kaggle.json' into ~/.kaggle/kaggle.json"
    echo "   3. Run: chmod 600 ~/.kaggle/kaggle.json"
else
    echo "✅ Kaggle API credentials verified at ~/.kaggle/kaggle.json"
fi

echo ""
echo "=== Setup complete! Run 'source venv/bin/activate' to start working. ==="
