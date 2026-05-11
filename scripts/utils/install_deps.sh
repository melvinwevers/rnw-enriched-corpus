#!/bin/bash
# Install Radio Flow dependencies

echo "Installing Radio Flow dependencies..."

# Try uv first (fastest)
if command -v uv &> /dev/null; then
    echo "Using uv..."
    uv pip install pandas numpy scipy scikit-learn pyyaml pyarrow
elif command -v conda &> /dev/null; then
    echo "Using conda..."
    conda install -y pandas numpy scipy scikit-learn pyyaml pyarrow -c conda-forge
elif command -v pip3 &> /dev/null; then
    echo "Using pip3..."
    pip3 install --user pandas numpy scipy scikit-learn pyyaml pyarrow
else
    echo "ERROR: No package manager found (uv, conda, or pip3)"
    exit 1
fi

echo ""
echo "✅ Dependencies installed!"
echo "Test with: python3 -c 'import pandas; print(\"Success!\")'"
