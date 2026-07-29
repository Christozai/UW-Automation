#!/bin/bash

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

echo "Removing old venv..."
rm -rf .venv

echo "Creating Python 3.13 virtual environment..."
py -3.13 -m venv .venv

echo "Checking Python version..."
./.venv/Scripts/python.exe --version

ls dist13

./dist13/bootstrap_env.exe

source .venv/Scripts/activate

python -m pip install --no-index UW-Automation/modules13/pywin32-311-cp313-cp313-win_amd64.whl
python -m pip install --no-index UW-Automation/modules13/xlwings-0.33.16-cp313-cp313-win_amd64.whl
python -m pip install --no-index UW-Automation/modules13/scipy-1.18.0-cp313-cp313-win_amd64.whl
python -m pip install --no-index UW-Automation/modules13/joblib-1.5.3-py3-none-any.whl
python -m pip install --no-index UW-Automation/modules13/threadpoolctl-3.6.0-py3-none-any.whl
python -m pip install --no-index UW-Automation/modules13/narwhals-2.24.0-py3-none-any.whl
python -m pip install --no-index UW-Automation/modules13/scikit_learn-1.9.0-cp313-cp313-win_amd64.whl

echo "Setup complete!"