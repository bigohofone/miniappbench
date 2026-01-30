#!/bin/bash
# Quick start script for the pipeline

# Get the script directory
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
MINIAPPBENCH_DIR="$( cd "$SCRIPT_DIR/.." && pwd )"

# Change to miniappbench directory (required to find aworld module)
cd "$MINIAPPBENCH_DIR"

# Run the pipeline
python -m examples.pipeline "$@"
