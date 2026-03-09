# Pipeline Usage Guide

Complete pipeline for code generation, compilation, and evaluation of MiniApp projects.

## Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
playwright install chromium
```

### 2. Configure LLM Settings

Create a `.env` file in `miniappbench/examples/`:

```bash
cp miniappbench/examples/env.example miniappbench/examples/.env
```

Edit `.env` and add your API keys:

```bash
# Generation LLM Configuration
GEN_LLM_BASE_URL=https://api.openai.com/v1
GEN_LLM_API_KEY=sk-your-generation-api-key-here
GEN_LLM_MODEL_NAME=gemini-3-pro-preview

# Evaluation LLM Configuration
EVAL_LLM_BASE_URL=https://api.openai.com/v1
EVAL_LLM_API_KEY=sk-your-evaluation-api-key-here
EVAL_LLM_MODEL_NAME=gemini-3-pro-preview
```

**Alternative**: Set environment variables directly:
```bash
export GEN_LLM_API_KEY=sk-your-generation-key
export EVAL_LLM_API_KEY=sk-your-evaluation-key
```

**Note**: If you want to use the same LLM for both stages, you can use unified variables:
```bash
export LLM_API_KEY=sk-your-api-key
export LLM_MODEL_NAME=gemini-3-pro-preview
```

### 3. Run Pipeline

**Method 1: Using Python module (run from `miniappbench` directory)**

```bash
# Navigate to miniappbench directory
cd miniappbench

# Single evaluation
python -m examples.pipeline --query-file data/query_validation_100.json --index 1

# HTML mode (instead of React)
python -m examples.pipeline --query-file data/query_validation_100.json --index 1 --html

# Batch evaluation (indices 1-5)
python -m examples.pipeline --query-file data/query_validation_100.json --batch "1-5"

# Parallel batch processing (faster for multiple tasks)
python -m examples.pipeline --query-file data/query_validation_100.json --batch "1-5" --parallel --concurrency 3

# Code-only evaluation (no URL needed)
python -m examples.pipeline --query-file data/query_validation_100.json --index 1 --code-only
```

**Method 2: Using shell script (run from project root directory)**

The shell script automatically switches to the `miniappbench` directory, so you can run it from anywhere:

```bash
# From project root directory (MiniAppBench/)
bash miniappbench/examples/run_pipeline.sh --query-file data/query_validation_100.json --index 1
```

**Note**: Paths like `data/query_validation_100.json` are automatically resolved relative to the project root, regardless of which method you use.

## Pipeline Overview

The pipeline consists of three main steps:

```
┌─────────────────────────────────────────┐
│  Step 1: Code Generation               │
│  - Read query from file (CSV/JSON)      │
│  - Call LLM API to generate code        │
│  - Save raw output to raw_web/          │
└─────────────────────────────────────────┘
                  ↓
┌─────────────────────────────────────────┐
│  Step 2: Compilation                   │
│  - Assemble source code into artifacts  │
│  - React mode: Build React project      │
│  - HTML mode: Extract HTML page         │
│  - Save to output/react_{index}/ or    │
│    output/html_{index}/                │
└─────────────────────────────────────────┘
                  ↓
┌─────────────────────────────────────────┐
│  Step 3: Evaluation                     │
│  - Run in Chromium (Playwright) sandbox │
│  - Agent-based automated evaluation      │
│  - Score: Intention, Static, Dynamic   │
│  - Save results to results/             │
└─────────────────────────────────────────┘
```

## Command Line Options

### Required Arguments

- `--query-file`: Path to query file (CSV or JSON format)
- `--index` or `--batch`: Query index(es) to process

### Common Options

- `--html`: Generate HTML+JS page instead of React project
- `--code-only`: Evaluate based on code only (no URL needed)
- `--model`: LLM model name (overrides GEN_LLM_MODEL_NAME)
- `--max-tokens`: Maximum tokens for generation (default: 64000)
- `--parallel`: Enable parallel processing for batch indices (uses multiple processes)
- `--concurrency`: Max parallel workers when --parallel is enabled (default: 1)

### Step Control

- `--skip-generate`: Skip code generation step
- `--skip-compile`: Skip compilation step
- `--skip-eval`: Skip evaluation step

### Directory Configuration

- `--output-dir`: Output directory for compiled artifacts (default: examples/output)
- `--raw-web-dir`: Directory for raw LLM outputs (default: examples/raw_web)
- `--results-dir`: Directory for evaluation results (default: examples/results)
- `--log-file`: Log file path (optional)

## Examples

### Example 1: Basic Usage

```bash
cd miniappbench
python -m examples.pipeline \
    --query-file data/query_validation_100.json \
    --index 1
```

This will:
1. Generate code for query at index 1
2. Compile code to `examples/output/react_1/`
3. Evaluate the project

### Example 2: HTML Mode

```bash
python -m examples.pipeline \
    --query-file data/query_validation_100.json \
    --index 1 \
    --html
```

### Example 3: Batch Processing

```bash
python -m examples.pipeline \
    --query-file data/query_validation_100.json \
    --batch "1-5"
```

Processes queries at indices 1, 2, 3, 4, 5.

### Example 3b: Parallel Batch Processing

```bash
python -m examples.pipeline \
    --query-file data/query_validation_100.json \
    --batch "1-5" \
    --parallel \
    --concurrency 3
```

Processes queries in parallel using 3 worker processes. This is much faster for batch processing but requires more system resources. Each task uses a different port (starting from `--port`) to avoid conflicts.

### Example 4: Skip Steps

```bash
# Only generate code
python -m examples.pipeline \
    --query-file data/query_validation_100.json \
    --index 1 \
    --skip-compile \
    --skip-eval

# Only evaluate existing project
python -m examples.pipeline \
    --query-file data/query_validation_100.json \
    --index 1 \
    --skip-generate \
    --skip-compile
```

### Example 5: Parallel vs Sequential Processing

**Sequential (default):**
```bash
python -m examples.pipeline --query-file data/query_validation_100.json --batch "1-10"
```
Processes tasks one by one. Slower but uses less resources and easier to debug.

**Parallel:**
```bash
python -m examples.pipeline --query-file data/query_validation_100.json --batch "1-10" --parallel --concurrency 4
```
Processes multiple tasks simultaneously using 4 worker processes. Much faster for batch processing, but:
- Requires more CPU and memory
- Each React project uses a different port (port_base + position) to avoid conflicts
- Environment variables are isolated per process

## Output Structure

```
examples/
├── raw_web/                    # Raw LLM outputs
│   └── {query_file_stem}_{index}_output.txt
├── output/                     # Compiled artifacts
│   ├── react_{index}/         # Compiled React projects
│   └── html_{index}/          # Compiled HTML projects
├── results/                    # Evaluation results
│   └── pipeline_summary_{timestamp}.json
└── logs/                       # Log files (if --log-file specified)
```

## Evaluation Results

Results include three dimensions (each scored 0.0-1.0):

- **Intention**: Intent achievement score
- **Static**: Static element coverage and aesthetics score
- **Dynamic**: Dynamic interaction capability score

Results are saved in JSON format with detailed reasoning for each dimension.

## Environment Variables

### Variable Priority

1. **Stage-specific variables** (`GEN_*` or `EVAL_*`)
2. **Unified variables** (`LLM_*`)
3. **Default values**

### Generation Stage Variables

| Variable | Description | Required | Default |
|----------|-------------|----------|---------|
| `GEN_LLM_BASE_URL` | API base URL for code generation | No | `https://api.openai.com/v1` |
| `GEN_LLM_API_KEY` | API key for code generation | Yes | None |
| `GEN_LLM_MODEL_NAME` | Model name for code generation | No | `gemini-3-pro-preview` |

### Evaluation Stage Variables

| Variable | Description | Required | Default |
|----------|-------------|----------|---------|
| `EVAL_LLM_BASE_URL` | API base URL for evaluation | No | `https://api.openai.com/v1` |
| `EVAL_LLM_API_KEY` | API key for evaluation | Yes | None |
| `EVAL_LLM_MODEL_NAME` | Model name for evaluation | No | `gemini-3-pro-preview` |

### Unified Variables (Fallback)

| Variable | Description | Required | Default |
|----------|-------------|----------|---------|
| `LLM_BASE_URL` | API base URL (used if stage-specific not set) | No | `https://api.openai.com/v1` |
| `LLM_API_KEY` | API key (used if stage-specific not set) | Yes | None |
| `LLM_MODEL_NAME` | Model name (used if stage-specific not set) | No | `gemini-3-pro-preview` |

## Troubleshooting

### Missing API Key Error

**Problem**: API key is not set or not found.

**Solution**: 
1. Check that `.env` file exists and contains the API key
2. Verify the variable name is correct (`GEN_LLM_API_KEY` or `LLM_API_KEY`)
3. Make sure you're running from the correct directory

### Import Errors

**Problem**: Cannot import `aworld` module.

**Solution**: Make sure you're running from the `miniappbench` directory:
```bash
cd /path/to/MiniAppBench/miniappbench
python -m examples.pipeline --help
```

### Playwright Not Found

**Problem**: Playwright browser not installed.

**Solution**:
```bash
playwright install chromium
```

### Path Resolution Issues

**Problem**: Cannot find `data/query_validation_100.json` when running from `miniappbench` directory.

**Solution**: The pipeline automatically resolves relative paths relative to the project root. Use paths like `data/query_validation_100.json` (not `../../data/query_validation_100.json`).

### Different Models Not Working

**Problem**: Both stages are using the same model even though different ones are configured.

**Solution**:
1. Make sure you're using stage-specific variables (`GEN_*` and `EVAL_*`)
2. Check that unified variables (`LLM_*`) are not overriding stage-specific ones
3. Verify the `.env` file is being loaded correctly

## Integration with Existing Scripts

The pipeline integrates functionality from:

- `scripts/generate_project.py`: Code generation
- `scripts/build_from_ai_output.py`: React project compilation
- `scripts/extract_html_js.py`: HTML compilation
- `scripts/agent_eval.py`: Evaluation execution

All these scripts are still available for standalone use if needed.

## Security Notes

- **Never commit `.env` files to version control**
- The `.env` file is already in `.gitignore`
- Use environment variables in CI/CD systems instead of `.env` files
- Rotate API keys regularly
- Use different API keys for different stages if possible
