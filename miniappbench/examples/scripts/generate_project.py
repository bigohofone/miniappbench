"""
Read requirements from Query file (supports CSV or JSON with rubric), combine with
system prompt to form complete prompt, call API to generate React + TypeScript +
Vite project code, and save to txt file.

CSV file format: One query per line, select specific line via --index parameter (1-indexed)
JSON file format: Top-level array, each object contains "query" field (optional rubric and other fields)
"""

import argparse
import csv
import json
import time
from pathlib import Path
import openai
import os

# ==================== Configuration Area ====================
# You can modify default parameters here and run the script without arguments

# CSV file path (default) - relative to project root
DEFAULT_CSV_FILE = Path("../../data/query_validation_100.json")

# Default query index (1-indexed, single index mode)
DEFAULT_INDEX = 1

# Default range (range mode: [start_index, end_index], inclusive, 1-indexed)
# Example [1, 3] means process indices 1, 2, 3
# If set to None, use single index mode
DEFAULT_RANGE = [1, 1]  # Set to None to use single index mode

# Default output file path (None means use auto-generated filename)
DEFAULT_OUTPUT = None

# Default model
DEFAULT_MODEL = "gemini-3-pro-preview"

# Default max_tokens (None means use API default)
# For claude-sonnet-4-20250514, maximum output token limit is 64000
# If set to None, API will use default value (usually smaller, may truncate)
# If set to 64000, use model maximum limit
DEFAULT_MAX_TOKENS = 64000  # Or set to None to use default

# Whether to list all queries (True means only list, don't generate)
DEFAULT_LIST_MODE = False

# ==================================================

def _get_client():
    """
    LLM configuration for generation phase is read from environment variables
    (injected by quick_start, or user exports):
      - GEN_LLM_BASE_URL (or LLM_BASE_URL as fallback)
      - GEN_LLM_API_KEY (or LLM_API_KEY as fallback)
      - GEN_LLM_TIMEOUT (or LLM_TIMEOUT as fallback, default: 180 seconds)
      - GEN_LLM_MAX_RETRIES (or LLM_MAX_RETRIES as fallback, default: 0 to disable SDK retries, use manual retry instead)
    """
    # Support GEN_* prefix for generation stage, fallback to LLM_*
    base_url = os.getenv("GEN_LLM_BASE_URL", os.getenv("LLM_BASE_URL", "https://your-llm-endpoint.example.com/v1"))
    api_key = os.getenv("GEN_LLM_API_KEY", os.getenv("LLM_API_KEY", None))
    if not api_key:
        raise ValueError("Missing GEN_LLM_API_KEY or LLM_API_KEY (please set via environment variable or quick_start model config)")
    
    # Get timeout from environment variable, default to 180 seconds
    timeout = int(os.getenv("GEN_LLM_TIMEOUT", os.getenv("LLM_TIMEOUT", "180")))
    
    # Get max_retries from environment variable, default to 0 (disable SDK retries, use manual retry instead)
    max_retries = int(os.getenv("GEN_LLM_MAX_RETRIES", os.getenv("LLM_MAX_RETRIES", "0")))
    
    return openai.OpenAI(
        base_url=base_url,
        api_key=api_key,
        timeout=timeout,
        max_retries=max_retries
    )


def _extract_usage(usage_obj, *names):
    """Extract fields from usage object/dict by priority"""
    for name in names:
        if isinstance(usage_obj, dict):
            if name in usage_obj:
                return usage_obj.get(name)
        else:
            if hasattr(usage_obj, name):
                return getattr(usage_obj, name, None)
    return None


def _write_time_token_usage(kind: str, dataset: str, index: int, model: str, usage: dict, extra: dict = None):
    """
    Write usage to logs/time_token (or directory specified by TIME_TOKEN_DIR env var)
    kind: "generate" | "evaluate"
    usage: {"prompt_tokens":..,"completion_tokens":..,"total_tokens":..}
    """
    # Use project root as base (miniappbench/examples/scripts -> ../../../)
    base_dir = Path(__file__).resolve().parent.parent.parent.parent
    default_time_token_dir = base_dir / "generated_miniapps" / "logs" / "time_token"
    out_dir = Path(os.getenv("TIME_TOKEN_DIR", str(default_time_token_dir))).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "kind": kind,
        "dataset": dataset,
        "index": index,
        "model": model,
        "usage": {
            "prompt_tokens": int(usage.get("prompt_tokens") or 0),
            "completion_tokens": int(usage.get("completion_tokens") or 0),
            "total_tokens": int(usage.get("total_tokens") or 0),
        },
        "mode": os.getenv("GEN_MODE", "react"),
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime()),
    }
    if extra:
        payload["extra"] = extra
    out_path = out_dir / f"{kind}_usage_{dataset}_{index}.json"
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

# System prompt template - React mode
SYSTEM_PROMPT_REACT = """You are an excellent web application designer and developer engineer.

<role>
- You are an excellent web application designer and developer engineer, helping users complete web application development.
</role>

<goal>
The applications you develop aim to provide users with immersive experiences and help them acquire information and knowledge more efficiently through **interactive** web applications.
**Important: Interactive means supporting users to actively change variables with corresponding result changes, not just simple content folding (like navigation bars) or content pagination.**
</goal>

Your current task is: Generate a runnable React + TypeScript + Vite project, output in plain text format. The directory structure must strictly follow the format below, and only these files can be generated:

template/
│
├── src/
│   ├── App.tsx          # Main page component (business code goes here)
│   ├── main.tsx         # React entry point, mount to #root
│   ├── index.css        # Global styles (plain CSS)
│   ├── base.js          
│   └── global.d.ts      # Global type definitions (provide basic declarations)
│
├── index.html           # HTML entry point, contains <div id="root">
├── package.json         # Dependencies + scripts: dev/build/preview
│                        # Note: If postcss.config.js is used, must include "autoprefixer" and "postcss" in devDependencies
├── vite.config.ts       # Vite configuration (React plugin + base.js entry)
├── tsconfig.json        # TypeScript configuration (if using project references, must include references)
├── tsconfig.node.json   # TypeScript Node configuration (for vite.config.ts, must be generated if tsconfig.json has references)
└── postcss.config.js    # PostCSS configuration (if using autoprefixer, package.json must include autoprefixer and postcss dependencies)

Important notes:
1. If postcss.config.js uses autoprefixer, package.json's devDependencies must include:
   "autoprefixer": "^10.4.14",
   "postcss": "^8.4.31"

2. If tsconfig.json uses "references" field to reference tsconfig.node.json, must generate tsconfig.node.json file, example content:
   {{
     "compilerOptions": {{
       "composite": true,
       "skipLibCheck": true,
       "module": "ESNext",
       "moduleResolution": "bundler",
       "allowSyntheticDefaultImports": true,
       "strict": true
     }},
     "include": ["vite.config.ts"]
   }}

3. **Interactivity requirements**:
   - Application must support users actively changing variables with corresponding result changes
   - Avoid implementing only simple content folding, navigation bar switching, or content pagination
   - Ensure the application provides true interactive experience, e.g., calculation results change after user input, interface state changes after user operations

4. **Technical constraints**:
   - **Absolutely prohibit using fonts.googleapis.com, not accessible in some networks**
   - If fonts are needed, use local font files or accessible CDNs
   - Use semantic HTML tags
   - Ensure responsive design, adapt to different screen sizes (desktop and mobile)

5. **Functionality implementation constraints**:
   - **Pure frontend implementation**: All functionality must be implemented in the frontend, no backend API or external service calls
   - **Self-contained**: Application must be self-contained, not dependent on external services or APIs
   - **Data storage**: If data persistence is needed, only use browser native storage (localStorage or sessionStorage)
   - **Media processing**: If audio/video functionality is needed, only use browser native APIs (Web Audio API, MediaDevices API, etc.)
   - **Data acquisition**:
     - Allow users to provide data through file upload (FileReader API) and other methods
     - **Must provide mock data option**, ensure the application can run and demonstrate normally without user data
     - Can use static data or mock data as default data source
     - Not allowed to call external APIs to get data (network requests, third-party data services, etc.)
   - **AI functionality**: Do not use any AI API or LLM calls, all functionality based on frontend logic

Output format requirements:
1. First output project introduction and operation guide (use the following format):
   ## Project Introduction
   [Brief description of project functionality, purpose, and features]
   
   ## Operation Guide
   [Instructions on how to run the project, usage of main features, notes, etc.]
   
2. Then output project files (according to the directory structure above):
   - Each file uses "#### `file_path`" marker
   - Followed by code block (wrapped in ```)

Please generate a project according to the above constraints: {}"""

# System prompt template - HTML+JS mode
SYSTEM_PROMPT_HTML = """You are an excellent web application designer and developer engineer.

<role>
- You are an excellent web application designer and developer engineer, helping users complete web application development.
</role>

<goal>
The applications you develop aim to provide users with immersive experiences and help them acquire information and knowledge more efficiently through **interactive** web applications.
**Important: Interactive means supporting users to actively change variables with corresponding result changes, not just simple content folding (like navigation bars) or content pagination.**
</goal>

Your current task is: Generate a runnable pure HTML + JavaScript page, output in plain text format.

Output format requirements:
Output complete HTML page code:
   - Use "#### `index.html`" marker
   - Followed by complete HTML code block (wrapped in ```html)
   - HTML code must include complete <!DOCTYPE html>, <html>, <head>, <body> tags
   - All CSS styles can be inline in <style> tag, or use external CSS (need to provide complete CSS code)
   - All JavaScript code can be inline in <script> tag, or use external JS (need to provide complete JS code)
   - Ensure the page is self-contained and can be opened directly in a browser to run

Important notes:
- HTML code must be complete and independently runnable page
- All functionality should be implemented in a single HTML file, or provide all necessary CSS and JS files
- Ensure code can run normally in modern browsers
- Use semantic HTML tags
- Ensure responsive design, adapt to different screen sizes (desktop and mobile)

- **Interactivity requirements**:
  - Application must support users actively changing variables with corresponding result changes
  - Avoid implementing only simple content folding, navigation bar switching, or content pagination
  - Ensure the application provides true interactive experience, e.g., calculation results change after user input, interface state changes after user operations

- **Technical constraints**:
  - **Absolutely prohibit using fonts.googleapis.com, not accessible in some networks**
  - If fonts are needed, use local font files or accessible CDNs

- **Functionality implementation constraints**:
  - **Pure frontend implementation**: All functionality must be implemented in the frontend, no backend API or external service calls
  - **Self-contained**: Application must be self-contained, not dependent on external services or APIs
  - **Data storage**: If data persistence is needed, only use browser native storage (localStorage or sessionStorage)
  - **Media processing**: If audio/video functionality is needed, only use browser native APIs (Web Audio API, MediaDevices API, etc.)
  - **Data acquisition**:
    - Allow users to provide data through file upload (FileReader API) and other methods
    - **Must provide mock data option**, ensure the application can run and demonstrate normally without user data
    - Can use static data or mock data as default data source
    - Not allowed to call external APIs to get data (network requests, third-party data services, etc.)
  - **AI functionality**: Do not use any AI API or LLM calls, all functionality based on frontend logic

Please generate an HTML page according to the above constraints: {}"""


def read_queries_from_csv(csv_file: Path) -> list[str]:
    """Read all queries from CSV file (one query per line)"""
    if not csv_file.exists():
        raise FileNotFoundError(f"CSV file does not exist: {csv_file}")
    
    queries = []
    try:
        with open(csv_file, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            first_row = True
            for row in reader:
                if row and row[0].strip():  # Skip empty lines
                    query = row[0].strip()
                    # Skip header row (if first row is "query" or "Query")
                    if first_row and query.lower() in ['query', 'queries']:
                        first_row = False
                        continue
                    first_row = False
                    if query:
                        queries.append(query)
    except Exception as e:
        raise ValueError(f"Failed to read CSV file: {e}")
    
    return queries


def read_queries_from_json(json_file: Path) -> list[str]:
    """Read all queries from JSON file, format reference: query_new_with_llm_rubric.json"""
    if not json_file.exists():
        raise FileNotFoundError(f"JSON file does not exist: {json_file}")
    
    try:
        data = json.loads(json_file.read_text(encoding='utf-8'))
    except Exception as e:
        raise ValueError(f"Failed to read JSON file: {e}")
    
    if not isinstance(data, list):
        raise ValueError("JSON file format error, top level should be an array")
    
    queries: list[str] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        query = str(item.get("query", "")).strip()
        if query:
            queries.append(query)
    return queries


def read_queries_from_source(query_file: Path) -> list[str]:
    """Read query based on file type, supports CSV or JSON (with rubric)"""
    suffix = query_file.suffix.lower()
    if suffix == ".json":
        return read_queries_from_json(query_file)
    return read_queries_from_csv(query_file)


def get_query(query_file: Path, index: int) -> tuple[str, int]:
    """
    Read query at specified index from file, supports CSV / JSON.
    The external index is 1-indexed (first query is index 1).
    
    Returns:
        tuple: (query content, actual external index used)
    """
    queries = read_queries_from_source(query_file)
    if not queries:
        raise ValueError(f"No valid query in file: {query_file}")
    
    if index < 1 or index > len(queries):
        raise ValueError(
            f"Index {index} out of range, file has {len(queries)} queries (index range: 1-{len(queries)})"
        )
    
    internal_index = index - 1
    return queries[internal_index], index


def generate_project(query: str, model: str = "claude-sonnet-4-20250514", max_tokens: int | None = None, html_mode: bool = False) -> str:
    """Call API to generate project code"""
    # Select different prompt based on mode
    if html_mode:
        full_prompt = SYSTEM_PROMPT_HTML.format(query)
    else:
        full_prompt = SYSTEM_PROMPT_REACT.format(query)
    
    print(f"Calling API to generate project...")
    print(f"Model: {model}")
    print(f"Query: {query[:100]}..." if len(query) > 100 else f"Query: {query}")
    print("-" * 50)
    
    start_time = time.time()
    
    try:
        # Build API call parameters
        api_params = {
            "model": model,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": full_prompt
                        }
                    ]
                }
            ]
        }
        
        # If max_tokens is specified, add the parameter
        # If not specified, API will use default value (may be smaller, causing truncation)
        if max_tokens is not None:
            api_params["max_tokens"] = max_tokens
            print(f"Using max_tokens: {max_tokens}")
        else:
            print("Using API default max_tokens (may be smaller)")
        
        # Retry configuration
        max_retries = 3
        retry_delay = 5  # Initial delay (seconds)
        retry_backoff = 2  # Exponential backoff multiplier
        
        last_error = None
        for attempt in range(max_retries):
            try:
                print(
                    f"[generate_project] Calling API attempt {attempt + 1}/{max_retries}...",
                    file=__import__("sys").stderr,
                )
                client = _get_client()
                response = client.chat.completions.create(**api_params)
                # Success, break retry loop
                break
            except (openai.APIConnectionError, openai.APITimeoutError) as api_error:
                # Network connection error or timeout, can retry
                last_error = api_error
                error_msg = str(api_error)
                error_type = type(api_error).__name__

                # Output underlying exception chain for debugging (httpx/httpcore)
                root = getattr(api_error, "__cause__", None) or getattr(api_error, "__context__", None)
                if root is not None:
                    print(
                        f"   Underlying exception type: {type(root).__name__}",
                        file=__import__("sys").stderr,
                    )
                    print(
                        f"   Underlying exception info: {root}",
                        file=__import__("sys").stderr,
                    )

                if attempt < max_retries - 1:
                    # Still have retry chances
                    wait_time = retry_delay * (retry_backoff ** attempt)
                    print(
                        f"⚠️  API call failed ({error_type}): {error_msg}",
                        file=__import__("sys").stderr,
                    )
                    print(
                        f"   Will retry after {wait_time} seconds ({attempt + 1}/{max_retries})...",
                        file=__import__("sys").stderr,
                    )
                    time.sleep(wait_time)
                else:
                    # Last attempt also failed
                    print(
                        f"✗  API call failed ({error_type}): {error_msg}",
                        file=__import__("sys").stderr,
                    )
                    # Output underlying exception again for easy viewing of last failure reason in logs
                    if root is not None:
                        print(
                            f"   Last underlying exception type: {type(root).__name__}",
                            file=__import__("sys").stderr,
                        )
                        print(
                            f"   Last underlying exception info: {root}",
                            file=__import__("sys").stderr,
                        )
                    print(
                        f"   Retried {max_retries} times, still failed",
                        file=__import__("sys").stderr,
                    )
            except openai.RateLimitError as api_error:
                # Rate limit error, can retry with longer delay
                last_error = api_error
                error_msg = str(api_error)
                error_type = type(api_error).__name__
                
                if attempt < max_retries - 1:
                    # Rate limit errors need longer wait time
                    wait_time = retry_delay * (retry_backoff ** attempt) * 2  # Double the wait time for rate limits
                    print(
                        f"⚠️  Rate limit error ({error_type}): {error_msg}",
                        file=__import__("sys").stderr,
                    )
                    print(
                        f"   Will retry after {wait_time} seconds ({attempt + 1}/{max_retries})...",
                        file=__import__("sys").stderr,
                    )
                    time.sleep(wait_time)
                else:
                    print(
                        f"✗  Rate limit error after {max_retries} retries ({error_type}): {error_msg}",
                        file=__import__("sys").stderr,
                    )
            except openai.APIError as api_error:
                # Generic API error, check if it's a retryable server error (5xx)
                last_error = api_error
                error_msg = str(api_error)
                error_type = type(api_error).__name__
                
                # Check if it's a server error (5xx) that can be retried
                is_retryable = False
                status_code = None
                if hasattr(api_error, 'status_code'):
                    status_code = api_error.status_code
                    # Retry on 5xx server errors
                    if status_code and 500 <= status_code < 600:
                        is_retryable = True
                
                if is_retryable and attempt < max_retries - 1:
                    wait_time = retry_delay * (retry_backoff ** attempt)
                    print(
                        f"⚠️  Server error ({error_type}, status {status_code}): {error_msg}",
                        file=__import__("sys").stderr,
                    )
                    print(
                        f"   Will retry after {wait_time} seconds ({attempt + 1}/{max_retries})...",
                        file=__import__("sys").stderr,
                    )
                    time.sleep(wait_time)
                else:
                    # Non-retryable error or last attempt
                    print(f"API call error type: {error_type}", file=__import__('sys').stderr)
                    print(f"API call error info: {error_msg}", file=__import__('sys').stderr)
                    if status_code:
                        print(f"HTTP status code: {status_code}", file=__import__('sys').stderr)
                    
                    # Try to get more error details
                    if hasattr(api_error, 'response'):
                        try:
                            if hasattr(api_error.response, 'json'):
                                error_detail = api_error.response.json()
                                print(f"API error details: {error_detail}", file=__import__('sys').stderr)
                            elif hasattr(api_error.response, 'text'):
                                print(f"API response text: {api_error.response.text}", file=__import__('sys').stderr)
                        except Exception as detail_error:
                            print(f"Failed to parse error details: {detail_error}", file=__import__('sys').stderr)
                    
                    # If not retryable or last attempt, raise immediately
                    if not is_retryable:
                        raise
            except Exception as api_error:
                # Other types of errors (e.g., auth error, parameter error), don't retry
                error_msg = str(api_error)
                error_type = type(api_error).__name__
                print(f"API call error type: {error_type}", file=__import__('sys').stderr)
                print(f"API call error info: {error_msg}", file=__import__('sys').stderr)
                
                # Try to get more error details
                if hasattr(api_error, 'response'):
                    try:
                        if hasattr(api_error.response, 'json'):
                            error_detail = api_error.response.json()
                            print(f"API error details: {error_detail}", file=__import__('sys').stderr)
                        elif hasattr(api_error.response, 'text'):
                            print(f"API response text: {api_error.response.text}", file=__import__('sys').stderr)
                    except Exception as detail_error:
                        print(f"Failed to parse error details: {detail_error}", file=__import__('sys').stderr)
                
                raise
        
        # If all retries failed, raise the last error
        if last_error is not None:
            raise last_error
        
        end_time = time.time()
        elapsed = end_time - start_time
        
        choice = response.choices[0]
        content = choice.message.content
        
        # Check if truncated
        finish_reason = getattr(choice, 'finish_reason', None)
        if finish_reason:
            print(f"Finish reason: {finish_reason}")
            if finish_reason == 'length':
                print("⚠️  Warning: Response truncated due to reaching maximum length limit!", file=__import__('sys').stderr)
        
        # Check content length
        content_length = len(content) if content else 0
        print(f"Generation complete, elapsed: {elapsed:.2f} seconds, content length: {content_length} characters")

        # Record token usage (compatible with different field naming)
        usage = getattr(response, "usage", None)
        if usage:
            prompt_tokens = _extract_usage(usage, "prompt_tokens", "input_tokens")
            completion_tokens = _extract_usage(usage, "completion_tokens", "output_tokens")
            total_tokens = _extract_usage(usage, "total_tokens")
            cache_write = _extract_usage(usage, "cache_creation_input_tokens")
            cache_read = _extract_usage(usage, "cache_read_input_tokens")

            usage_parts = []
            if prompt_tokens is not None:
                usage_parts.append(f"prompt={prompt_tokens}")
            if completion_tokens is not None:
                usage_parts.append(f"completion={completion_tokens}")
            if total_tokens is not None:
                usage_parts.append(f"total={total_tokens}")
            if cache_write is not None:
                usage_parts.append(f"cache_write={cache_write}")
            if cache_read is not None:
                usage_parts.append(f"cache_read={cache_read}")

            if usage_parts:
                print("Token usage: " + ", ".join(usage_parts))
            else:
                print("Token usage: Detailed fields not provided")

            # Write time_token usage file (dataset/index passed by quick_start via env vars; otherwise try fallback)
            try:
                dataset_env = os.getenv("TIME_TOKEN_DATASET")
                index_env = os.getenv("TIME_TOKEN_INDEX")
                dataset = dataset_env or "unknown_dataset"
                index = int(index_env) if index_env is not None else -1
                _write_time_token_usage(
                    kind="generate",
                    dataset=dataset,
                    index=index,
                    model=model,
                    usage={
                        "prompt_tokens": prompt_tokens or 0,
                        "completion_tokens": completion_tokens or 0,
                        "total_tokens": total_tokens or 0,
                    },
                    extra={
                        "finish_reason": finish_reason,
                        "elapsed_sec": elapsed,
                        "cache_creation_input_tokens": cache_write,
                        "cache_read_input_tokens": cache_read,
                    },
                )
            except Exception:
                pass
        else:
            print("Token usage: Response did not return usage info")
        
        # Check if response is complete (check last few characters)
        if content:
            last_chars = content[-100:] if len(content) > 100 else content
            if not content.rstrip().endswith('```') and '```' in content:
                print("⚠️  Warning: Content may be incomplete (not ending with code block)", file=__import__('sys').stderr)
                print(f"Last 100 characters: ...{last_chars}", file=__import__('sys').stderr)
        
        return content
        
    except Exception as e:
        # Provide more detailed error information
        error_type = type(e).__name__
        error_msg = str(e)
        print(f"Error type: {error_type}", file=__import__('sys').stderr)
        print(f"Error info: {error_msg}", file=__import__('sys').stderr)
        
        # If it's an OpenAI API error, try to get more information
        if hasattr(e, 'response'):
            try:
                if hasattr(e.response, 'json'):
                    error_detail = e.response.json()
                    print(f"API error details: {error_detail}", file=__import__('sys').stderr)
                elif hasattr(e.response, 'text'):
                    print(f"API response text: {e.response.text}", file=__import__('sys').stderr)
            except:
                pass
        
        raise


def save_output(content: str, output_file: Path):
    """Save output to file"""
    output_file.parent.mkdir(parents=True, exist_ok=True)
    output_file.write_text(content, encoding='utf-8')
    print(f"Output saved to: {output_file}")


def main():
    parser = argparse.ArgumentParser(
        description='Read query from Query file (CSV/JSON), generate React + TypeScript + Vite project code',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Usage examples (indices are 1-indexed):
  # List all available query indices
  python -m examples.scripts.generate_project -q ../../data/query_validation_100.json --list
  
  # Process single index (row 1)
  python -m examples.scripts.generate_project -q ../../data/query_validation_100.json --index 1
  
  # Process range (indices 1-3, i.e., process 1,2,3)
  python -m examples.scripts.generate_project -q ../../data/query_validation_100.json --range 1-3
  
  # Process single index, specify output file
  python -m examples.scripts.generate_project -q ../../data/query_validation_100.json --index 5 -o output_5.txt
        """
    )
    parser.add_argument(
        '-q', '--query',
        type=Path,
        default=None,
        help=f'Query file path (supports CSV or JSON, default: {DEFAULT_CSV_FILE})'
    )
    parser.add_argument(
        '-i', '--index',
        type=int,
        default=None,
        help=f'Selected row index (1-indexed, default: {DEFAULT_INDEX}, mutually exclusive with --range)'
    )
    parser.add_argument(
        '-r', '--range',
        type=str,
        default=None,
        help='Specify range, format: start-end (1-indexed, inclusive; e.g., 1-3 means process indices 1,2,3; mutually exclusive with --index)'
    )
    parser.add_argument(
        '-o', '--output',
        type=Path,
        default=None,
        help='Output file path (default: query_filename_index_output.txt)'
    )
    parser.add_argument(
        '-m', '--model',
        type=str,
        default=None,
        help=f'Model to use (default: {DEFAULT_MODEL})'
    )
    parser.add_argument(
        '--max-tokens',
        type=int,
        default=None,
        help=f'Maximum token count (default: {DEFAULT_MAX_TOKENS}, set to 0 to use API default)'
    )
    parser.add_argument(
        '--list',
        action='store_true',
        help='List all available query indices and content preview'
    )
    parser.add_argument(
        '--html',
        action='store_true',
        help='Generate HTML+JS page (instead of React project)'
    )
    args = parser.parse_args()
    
    # Use command line arguments or default configuration
    csv_file = args.query if args.query is not None else DEFAULT_CSV_FILE
    # Resolve relative paths relative to project root
    if not csv_file.is_absolute():
        # Resolve relative to project root (miniappbench/examples -> ../../)
        project_root = Path(__file__).resolve().parent.parent.parent
        csv_file = (project_root / csv_file).resolve()
    
    model = args.model if args.model is not None else DEFAULT_MODEL
    
    # Handle max_tokens: 0 means use API default (None)
    if args.max_tokens is not None:
        max_tokens = args.max_tokens if args.max_tokens > 0 else None
    else:
        max_tokens = DEFAULT_MAX_TOKENS if DEFAULT_MAX_TOKENS is not None and DEFAULT_MAX_TOKENS > 0 else None
    
    list_mode = args.list if args.list else DEFAULT_LIST_MODE
    
    # List all queries
    if list_mode:
        queries = read_queries_from_source(csv_file)
        print(f"File contains {len(queries)} queries (1-indexed):\n")
        for i, q in enumerate(queries, start=1):
            preview = q[:80] + "..." if len(q) > 80 else q
            print(f"  [{i}] {preview}")
        return
    
    # Parse range or index (both 1-indexed)
    if args.range:
        # Range mode (1-indexed, inclusive)
        try:
            start, end = map(int, args.range.split('-'))
            if start > end:
                raise ValueError("Start index cannot be greater than end index")
            indices = list(range(start, end + 1))
        except ValueError as e:
            print(f"Error: Invalid range format '{args.range}', should be 'start-end' (e.g., 1-3)", file=__import__('sys').stderr)
            __import__('sys').exit(1)
    elif args.index is not None:
        # Single index mode (command line specified)
        indices = [args.index]
    elif DEFAULT_RANGE is not None:
        # Use default range
        start, end = DEFAULT_RANGE
        indices = list(range(start, end + 1))
    else:
        # Use default single index
        indices = [DEFAULT_INDEX]
    
    # Read all queries
    try:
        all_queries = read_queries_from_source(csv_file)
    except Exception as e:
        print(f"Error: {e}", file=__import__('sys').stderr)
        __import__('sys').exit(1)
    
    # Validate index range (1-indexed)
    max_index = len(all_queries)
    invalid_indices = [i for i in indices if i < 1 or i > max_index]
    if invalid_indices:
        print(
            f"Error: Indices {invalid_indices} out of range, file has {len(all_queries)} queries "
            f"(index range: 1-{max_index})",
            file=__import__('sys').stderr,
        )
        __import__('sys').exit(1)
    
    # Batch processing
    print(f"Will process {len(indices)} queries: {indices}\n")
    success_count = 0
    fail_count = 0
    
    for idx, query_index in enumerate(indices):
        print(f"\n{'='*60}")
        print(f"Processing progress: [{idx+1}/{len(indices)}] Index {query_index}")
        print(f"{'='*60}")
        
        try:
            # External index is 1-based, convert to internal 0-based
            query = all_queries[query_index - 1]
            
            # Generate project code
            html_mode = getattr(args, 'html', False)
            output_content = generate_project(query, model, max_tokens, html_mode=html_mode)
            
            # Determine output file path
            if args.output and len(indices) == 1:
                # Single index and output file specified
                output_file = args.output
            else:
                # Default output filename: query_filename_index_output.txt
                # Use project root for raw_web directory (miniappbench/examples -> ../../)
                project_root = Path(__file__).resolve().parent.parent.parent
                output_dir = project_root / "raw_web"
                output_dir.mkdir(parents=True, exist_ok=True)
                output_file = output_dir / f"{csv_file.stem}_{query_index}_output.txt"
            
            # Save output
            save_output(output_content, output_file)
            success_count += 1
            print(f"✓ Index {query_index} processing complete")
            
        except Exception as e:
            fail_count += 1
            import traceback
            error_type = type(e).__name__
            error_msg = str(e)
            print(f"✗ Index {query_index} processing failed", file=__import__('sys').stderr)
            print(f"  Error type: {error_type}", file=__import__('sys').stderr)
            print(f"  Error info: {error_msg}", file=__import__('sys').stderr)
            print(f"  Full stack:", file=__import__('sys').stderr)
            traceback.print_exc(file=__import__('sys').stderr)
            continue
    
    print(f"\n{'='*60}")
    print(f"Batch processing complete! Success: {success_count}, Failed: {fail_count}")
    print(f"{'='*60}")


if __name__ == '__main__':
    main()
