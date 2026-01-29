#!/usr/bin/env python3
"""
Evaluation script for generated projects.

Usage:
  python agent_eval.py --output-file queries_example_2_output.txt --query "user query" --url http://localhost:3000
  python agent_eval.py --output-file queries_example_2_output.txt --csv queries.csv --index 2 --url http://localhost:3000
"""

import argparse
import csv
import json
import logging
import os
import re
import sys
from pathlib import Path
from typing import Optional
from dotenv import load_dotenv
from aworld.utils.usage_tracker import set_context, get_and_reset

try:
    from aworld.config.conf import AgentConfig, TaskConfig
    from aworld.core.agent.base import Agent
    from aworld.core.task import Task
    from aworld.runner import Runners
    AWORLD_AVAILABLE = True
except ImportError:
    AWORLD_AVAILABLE = False
    print("Warning: aworld module not installed, evaluation will be unavailable", file=sys.stderr)


def setup_logging(log_file: Optional[str] = None):
    """Setup logging configuration."""
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)

    if log_file:
        file_handler = logging.FileHandler(log_file, mode="a", encoding="utf-8")
        file_handler.setLevel(logging.INFO)
        formatter = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        )
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)


def read_query_from_csv(csv_file: Path, index: int) -> str:
    """
    Read query from CSV file by index.
    Index starts from 1 (first query corresponds to index 1).
    Automatically skips header row if first row is "query" or "Query".
    """
    if not csv_file.exists():
        raise FileNotFoundError(f"CSV file does not exist: {csv_file}")
    
    queries = []
    with open(csv_file, 'r', encoding='utf-8') as f:
        reader = csv.reader(f)
        first_row = True
        for row in reader:
            if row and row[0].strip():
                query = row[0].strip()
                if first_row and query.lower() in ['query', 'queries']:
                    first_row = False
                    continue
                first_row = False
                queries.append(query)
    
    if index < 1:
        raise ValueError(f"Index {index} is invalid, index must start from 1")
    
    internal_index = index - 1
    if internal_index < 0 or internal_index >= len(queries):
        raise ValueError(f"Index {index} out of range, CSV file has {len(queries)} queries (range: 1-{len(queries)})")
    
    return queries[internal_index]


def read_code_from_output(output_file: Path) -> str:
    """Extract code snippets from model output file."""
    if not output_file.exists():
        logging.warning(f"Output file does not exist: {output_file}")
        return ""
    
    if output_file.is_dir():
        logging.error(f"Output path is a directory, not a file: {output_file}")
        logging.error("Please ensure --output-file points to a file, not a directory")
        return ""
    
    try:
        content = output_file.read_text(encoding='utf-8')
        logging.info(f"Successfully read output file, size: {len(content)} characters")
        
        html_code = ""
        js_code = ""
        
        html_patterns = [
            r'####\s*`[^`]*index\.html`.*?```(?:html)?\s*\n(.*?)```',
            r'```(?:html)?\s*\n(.*?<html.*?</html>.*?)```',
            r'<html.*?</html>',
            r'####\s*index\.html.*?\n```(?:html)?\s*\n(.*?)```',
        ]
        
        for pattern in html_patterns:
            html_match = re.search(pattern, content, re.DOTALL | re.IGNORECASE)
            if html_match:
                html_code = html_match.group(1).strip()
                logging.info(f"Successfully extracted HTML code, length: {len(html_code)} characters")
                break
        
        js_patterns = [
            r'####\s*`[^`]*(?:App\.tsx|app\.js|script\.js|index\.js)`.*?```(?:tsx|javascript|js)?\s*\n(.*?)```',
            r'```(?:tsx|javascript|js)?\s*\n(.*?(?:function|const|let|var|class|export).*?)```',
            r'####\s*(?:App\.tsx|app\.js).*?\n```(?:tsx|javascript|js)?\s*\n(.*?)```',
            r'<script[^>]*>(.*?)</script>',
        ]
        
        for pattern in js_patterns:
            js_match = re.search(pattern, content, re.DOTALL | re.IGNORECASE)
            if js_match:
                js_code = js_match.group(1).strip()
                logging.info(f"Successfully extracted JS/TSX code, length: {len(js_code)} characters")
                break
        
        if not html_code and not js_code:
            logging.warning("No matching code blocks found, attempting to extract all code blocks...")
            all_code_blocks = re.findall(r'```(?:html|tsx|javascript|js)?\s*\n(.*?)```', content, re.DOTALL)
            if all_code_blocks:
                for block in all_code_blocks:
                    block = block.strip()
                    if not block:
                        continue
                    if re.search(r'<html|<head|<body|<div|<button|<input', block, re.IGNORECASE):
                        if not html_code:
                            html_code = block
                            logging.info(f"Extracted HTML code via generic matching, length: {len(html_code)} characters")
                    elif re.search(r'(?:function|const|let|var|class|export|import|addEventListener|querySelector)', block, re.IGNORECASE):
                        if not js_code:
                            js_code = block
                            logging.info(f"Extracted JS code via generic matching, length: {len(js_code)} characters")
        
        if html_code or js_code:
            result = f"""The HTML and JS code provided to you:

======= index.html =======
{html_code if html_code else "(HTML code not found)"}
======= app.js / App.tsx =======
{js_code if js_code else "(JS code not found)"}
"""
            logging.info(f"Code snippet extraction successful, total length: {len(result)} characters")
            return result
        else:
            logging.warning("Failed to extract any code snippets from output file")
            logging.debug(f"First 500 characters of file content: {content[:500]}")
            return ""
    except Exception as e:
        logging.error(f"Failed to read code file: {e}")
        import traceback
        logging.error(traceback.format_exc())
        return ""


def run_evaluation(
    user_query: str,
    html_url: Optional[str] = None,
    code_snippet: str = "",
    enable_code: bool = False,
    rubric: Optional[str] = None,
    code_only: bool = False
) -> dict:
    """
    Run evaluation.
    
    Args:
        user_query: User requirement/query
        html_url: Web page URL (optional, not needed in code_only mode)
        code_snippet: Code snippet (optional)
        enable_code: Whether to enable code analysis
        rubric: Evaluation rubric (optional)
        code_only: Whether to evaluate based on code only (without URL)
    
    Returns:
        Evaluation result dictionary
    """
    if not AWORLD_AVAILABLE:
        raise RuntimeError("aworld module not installed, cannot run evaluation")
    
    example_output = {
        "intention": {
            "score": 0.2,
            "reason": "The page title and main header content are highly relevant to user requirements, but the anti-aging application the user wants needs to be in the form of a knowledge guide, rather than just showing the aging process through button and page changes."
        },
        "static": {
            "score": 0.2,
            "reason": "The incident angle position label on the page is not the angle between the incident light and the normal."
        },
        "dynamic": {
            "score": 0.4,
            "reason": "Some core operation buttons (such as 'Submit', 'Next' or 'Confirm') cannot be clicked normally during actual interaction, causing process interruption. Some interactive components did not produce expected responses. For example, clicking the 'Submit' button has no response, or data cannot be submitted normally after input in the form. Some popups or dropdown selections are stuck, affecting subsequent interaction steps, but basic click operations are still partially available."
        }
    }
    
    example_json_str = json.dumps(example_output, indent=2, ensure_ascii=False)
    
    if code_only:
        task_description = """For each task, you will receive a **User Query** and HTML/JS code snippets (Code Snippet).
You need to analyze the code to determine if the application meets user requirements. Please carefully analyze:
- Whether the HTML structure contains key elements required (such as buttons, forms, input fields, etc.)
- Whether the JavaScript code implements the interactive functions required
- Whether the code logic is complete and can implement the core functions of user requirements
- Whether the code quality and structure are reasonable"""
    elif not enable_code:
        task_description = """For each task, you will receive a **User Query** and a **Target URL**."""
    else:
        task_description = """For each task, you will receive a **User Query**, a **Target URL**, and HTML/JS code snippets (Code Snippet).
When you have the user's code, you can refer to variable names in the JS code to write JS code to get page information; you can also combine the provided code to judge the rationality and aesthetics of the application implementation."""
    
    rubric_note = ""
    if rubric:
        rubric_note = f"""
# Evaluation Rubric
Please evaluate and score according to the following Rubric, but pay special attention: the rubric may have requirements that are not in the query, especially for certain static elements. For example, if the query does not require displaying current-voltage relationships but the rubric does, then the query takes precedence:
{rubric}
"""
    
    if code_only:
        search_sys_prompt = f"""
# Role Description
You are a professional code review and web usability evaluation expert. You need to analyze HTML and JavaScript code to determine if the application meets the requirements in the "User Query".

# Task Description
{task_description}
{rubric_note}

# Important Restrictions
- **Do not use any browser or web access tools**: This is code-only mode. You cannot access actual web pages, nor can you use any playwright or browser-related tools (such as mcp__ms-playwright__browser_evaluate, browser_navigate, browser_click, etc.).
- **Code analysis only**: You can only analyze the provided HTML and JavaScript code, you cannot execute code or access web pages.
- **Do not attempt to access URLs**: Even if the code contains URLs or links, you cannot attempt to access them.

You need to evaluate in three steps:

1. **Code and User Requirement Consistency:**
- First, determine if the code can solve the user's core requirements and truly help users solve problems.
- Second, analyze whether the title (title) and main Header content in the HTML code show the key information and functions needed to complete user tasks. Focus on checking the consistency between the core intent reflected in the code and user requirements. For example, whether page titles, main content areas, and important function menus directly respond to user target requirements.

2. **Code Structure and Element Coverage:**
- Based on HTML code structure, analyze page layout rationality (such as element nesting, semantic tag usage) and whether it has basic UI elements related to requirements (such as text, forms, buttons, etc.).
- Count whether the code contains key elements that should be in the requirements, and point out missing parts.
- Analyze whether CSS style definitions (inline styles or style tags) are reasonable, and whether color matching and layout are standardized.

3. **Interactive Function Implementation:**
- Analyze whether the interactive functions in the requirements are implemented in the JavaScript code.
- Check whether event listeners and function definitions are complete and logic is correct.
- Determine whether the code logic can achieve expected interactive effects, and whether there are obvious logic errors or omissions.
- Note: Since code cannot be actually run, reasoning judgment needs to be based on code logic.

# Scoring Dimensions and Standards

Please score from the following three aspects, score strictly, and output reasons:

- **Intention (Intent Achievement, scored by range):** Whether the title and main Header in the code reflect the core intent of user requirements.
    - 0.8~1.0: The title and core areas in the code are highly relevant, functional flows can be clearly found in the code, and code content closely matches user requirements.
    - 0.5~0.7: The title and core areas in the code are partially relevant, functional flows can basically be found in the code, but there are certain mismatches or incomplete coverage.
    - 0.0~0.4: The code is irrelevant to requirements, or main content is missing or core areas are completely irrelevant.

- **Static (Static Element Coverage and Aesthetics Comprehensive Score):** When scoring statically, strictly measure the UI aesthetics reflected in the code and the coverage completeness of requirement-related elements/modules.
    - Must carefully check aesthetic indicators such as layout rationality, visual hierarchy, color matching, and text/component typography standardization in the code, and check item by item whether all core elements related to user requirements (such as forms, buttons, input fields, lists, titles, etc.) exist comprehensively in the code, without omission;
    - Only when the aesthetics reflected in the code are excellent and all required elements are complete can high scores (0.8-1.0) be given; if only some required elements are missing (e.g., 2 out of 3 required elements found, or obvious layout confusion), or aesthetics are average, scoring should be strictly controlled (0.5-0.8); if many elements are missing, structure is severely chaotic, or aesthetics do not meet standards, low scores or 0 should be given;
    - Must clearly point out all missing or poorly performing specific elements or areas, and explain in detail the deficiencies in aesthetics and structure based on code conditions. Scoring is not allowed to be lenient or general, and must have detailed basis.

- **Dynamic (Dynamic Interaction Capability):**
    - 0.8~1.0: All key interactive functions are implemented in the code, event listeners and function definitions are complete, logic is correct, and expected interactive effects can be achieved.
    - 0.5~0.7: Most main interactive functions are implemented in the code, but some functions are incompletely implemented or have logic problems.
    - 0.0~0.4: Required interactive function implementations are missing in the code, or there are serious logic errors, making the main task flow impossible to implement.

# Special Notes
- **Strictly prohibit using any browser tools**: Prohibited from using any playwright or browser-related tools or commands.
- **Code reasoning only**: Can only judge function implementation by analyzing code structure and logic, cannot actually run or test.
- **Code completeness analysis**: Focus on whether the code contains key elements and logic needed to implement requirements, rather than actual running effects.

# Output Format
Only output a single JSON object wrapped in <answer>```json```</answer> (in the following example format), do not output any additional analysis logs or prompts. Your reason should be as detailed as possible. When outputting, do not include any characters that would affect JSON extraction, such as \\n, \\t, \\r, \\f, \\b, \\0, \\x00, \\u0000, etc. Output plain text only. Output in English.

Example:
<answer>```json
{example_json_str}
```</answer>
"""
    else:
        search_sys_prompt = f"""
# Role Description
You are a professional QA automation engineer and web usability evaluation expert. You need to determine whether the aesthetics, elements, and interaction capabilities of the given "Target URL" page meet the requirements in the "User Query".

# Task Description
{task_description}
{rubric_note}

You need to evaluate in three steps:

1. **Page and User Requirement Consistency:**
- First, determine whether the currently generated flash application can solve the user's core requirements and truly help users solve problems.
- Second, determine whether the page title (title) and main Header content show the key information and functions needed to complete user tasks. Focus on checking the consistency between the page's core intent and user requirements. For example, whether page titles, main content areas, and important function menus directly respond to user target requirements.

2. **Page Aesthetics and Element Coverage:**
- Based on the webpage snapshot (HTML structure, DOM elements and their content), analyze page aesthetics (such as color matching, typography, visual hierarchy) and whether it has basic UI elements related to requirements (such as text, forms, buttons, etc.).
- You can use the `mcp__ms-playwright__browser_evaluate` tool to execute JavaScript code to obtain and analyze page CSS styles, color matching and other information. Count whether the page has key elements that should be in the requirements, and point out missing parts.
- Only analyze DOM structure and text information, do not and cannot refer to screenshots or visual rendering effects. Prohibited from using any "screenshot"-related tools (e.g., mcp__ms-playwright__browser_take_screenshot).

3. **Interactive Function Usability:**
- Only judge operation return results and DOM state changes. Strictly prohibit subjective assumptions about whether interactions are available. Must be based on actual operations.
- For game applications such as fireworks and shooting, prioritize using the `mcp__ms-playwright__browser_evaluate` tool for rapid function detection; if more reliable waiting and retry mechanisms are needed, you can combine using `mcp__ms-playwright__browser_run_code` to execute interactive operations, and use `mcp__ms-playwright__browser_evaluate` to check whether DOM state, attribute changes, or page logic after interaction are effective.
- Prohibited from using `browser_take_screenshot` and any screenshot or visual recognition commands.

# Scoring Dimensions and Standards

Please score from the following three aspects, score strictly, and output reasons:

- **Intention (Intent Achievement, scored by range):** Whether the webpage title and main Header reflect the core intent of user requirements.
    - 0.8~1.0: Title and core areas are highly relevant, functional flows can be clearly found in the DOM, and page content closely matches user requirements.
    - 0.5~0.7: Title and core areas are partially relevant, functional flows can basically be found in the DOM, but there are certain mismatches or incomplete coverage.
    - 0.0~0.4: Page is irrelevant to requirements, or major exceptions occur (such as 404, 500), main content is missing or core areas are completely irrelevant.

- **Static (Static Element Coverage and Aesthetics Comprehensive Score):** When scoring statically, strictly measure page UI aesthetics and coverage completeness of requirement-related elements/modules, and strictly evaluate the static quality of the page.
    - Must carefully check aesthetic indicators such as layout rationality, visual hierarchy, color matching, and text/component typography standardization, and check item by item whether all core elements related to user requirements (such as forms, buttons, input fields, lists, titles, etc.) exist comprehensively in the DOM structure, without omission;
    - Only when page aesthetics are excellent and all required elements are complete can high scores (0.8-1.0) be given; if only some required elements are missing (e.g., 2 out of 3 required elements found, or obvious layout confusion), or aesthetics are average, scoring should be strictly controlled (0.5-0.8); if many elements are missing, structure is severely chaotic, or aesthetics do not meet standards, low scores or 0 should be given;
    - Must clearly point out all missing or poorly performing specific elements or areas, and explain in detail the deficiencies in aesthetics and structure based on actual page conditions. Scoring is not allowed to be lenient or general, and must have detailed basis.

- **Dynamic (Dynamic Interaction Capability):**
    - 0.8~1.0: All key interaction steps have been verified through actual operations and are fully executable. After operations, page DOM, data state, and function flow accurately implement expected business logic, achieving task closure. If operations are smooth without exceptions and interaction experience is good, high scores (0.9-1.0) can be given; if there are only very minor negligible issues or occasional small bugs, 0.8-0.9 can be given as appropriate.
    - 0.5~0.7: Most main interactive operations can be executed, but some operations have abnormal feedback (such as no obvious response to clicks, page changes not meeting expectations, no feedback after form submission, process not fully closed, etc.), or some interactions are stuck, have bugs, DOM not refreshed as expected, only partially completing core tasks. Subdivide according to problem severity and impact scope (e.g., if only a few minor processes have problems, 0.7 can be given; if there are more obvious obstacles, it can be as low as 0.5).
    - 0.0~0.4: As long as any required interactive operation cannot be completed (such as buttons cannot be clicked, forms cannot be input/submitted, page stuck without response after operations, etc.), or interaction capability is severely lacking, making the main task flow unable to proceed, this score should be below 0.5, and according to actual usability, distinguish between no interaction available (0.0), or only very few operations available/severely damaged (0.1-0.4).

# Special Notes
- Do not allow or need to use "browser_take_screenshot" or any screenshot/visual screenshot-related tools or requests. Only analyze based on DOM structure, attributes, and operation feedback, do not refer to screenshots or visual effects.
- Encourage obtaining real capability feedback through operation steps (such as whether click/fill returns errors, DOM changes after operations), do not just "assume" interaction capabilities.
- If it is found that certain expected elements are missing in DOM/Snapshot, or interactive operations cannot be completed, clearly point out the reason.
- Due to context length limitations, complete the evaluation with as few operation steps as possible.

# Output Format
Only output a single JSON object wrapped in <answer>```json```</answer> (in the following example format), do not output any additional playwright code, analysis logs, or prompts. Your reason should be as detailed as possible. When outputting, do not include any characters that would affect JSON extraction, such as \\n, \\t, \\r, \\f, \\b, \\0, \\x00, \\u0000, etc. Output plain text only. Output in English.

Example:
<answer>```json
{example_json_str}
```</answer>

{code_snippet}
"""

    rubric_in_question = f"""
**Evaluation Rubric:**
{rubric}
""" if rubric else ""

    if code_only:
        if not code_snippet:
            logging.warning("Code snippet not provided in code-only mode, evaluation may not proceed normally")
        question = f"""
# Input Data

**User Query:**
{user_query}
{rubric_in_question}

{code_snippet if code_snippet else "**Warning: Code snippet not provided, cannot perform code analysis.**"}
"""
    else:
        question = f"""
# Input Data

**User Query:**
{user_query}

**Target URL:**
{html_url}
{rubric_in_question}
"""

    agent_config = AgentConfig(
        llm_provider="openai",
        llm_model_name=os.getenv("LLM_MODEL_NAME", "gemini3-pro-preview"),
        llm_api_key=os.getenv("LLM_API_KEY", "your_openai_api_key"), 
        llm_base_url=os.getenv("LLM_BASE_URL", "your_openai_base_url"),
    )

    logging.info(f"Question Final: {question}")
    
    mcp_servers = [] if code_only else ["ms-playwright"]
    if code_only:
        logging.info("Code-only mode: Playwright MCP server disabled, analyzing based on code only")
    else:
        logging.info(f"Using Playwright MCP server: {mcp_servers}")
    
    super_agent = Agent(
        conf=agent_config,
        name="super_agent",
        system_prompt=search_sys_prompt,
        mcp_servers=mcp_servers,
        history_messages=100,
    )

    result = Runners.sync_run_task(
        task=Task(input=question, agent=super_agent, conf=TaskConfig(max_steps=100))
    )
    
    answer = result["task_0"]["answer"]
    match = re.search(r'<answer>(.*?)</answer>', answer, re.DOTALL)
    if match:
        json_str = match.group(1).strip()
        json_str = re.sub(r'^```json\s*', '', json_str, flags=re.IGNORECASE)
        json_str = re.sub(r'^```\s*', '', json_str)
        json_str = re.sub(r'```\s*$', '', json_str)
        
        try:
            eval_result = json.loads(json_str)
        except json.JSONDecodeError as e:
            logging.error(f"Failed to parse evaluation result JSON: {e}")
            logging.error(f"Raw JSON string (first 500 chars): {json_str[:500]}")
            return {
                "success": False,
                "error": f"JSON parsing failed: {e}",
                "raw_answer": answer
            }
        
        return {
            "success": True,
            "result": eval_result,
            "raw_answer": answer
        }
    else:
        logging.warning("No <answer> tag found wrapping the result")
        return {
            "success": False,
            "error": "Evaluation result not found",
            "raw_answer": answer
        }


def main():
    parser = argparse.ArgumentParser(
        description='Evaluate generated projects',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Usage examples:
  # Directly specify query and URL
  python eval1.py --query "user query" --url http://localhost:3000
  
  # Read query from CSV
  python eval1.py --csv queries.csv --index 2 --url http://localhost:3000
  
  # Include code analysis
  python eval1.py --output-file queries_example_2_output.txt --query "user query" --url http://localhost:3000 --enable-code
  
  # Evaluate based on code only (without URL)
  python eval1.py --output-file queries_example_2_output.txt --query "user query" --code-only
        """
    )
    parser.add_argument(
        '--query',
        type=str,
        help='User requirement/query (mutually exclusive with --csv)'
    )
    parser.add_argument(
        '--csv',
        type=Path,
        help='CSV file path (mutually exclusive with --query)'
    )
    parser.add_argument(
        '--index',
        type=int,
        help='Query index in CSV file (used with --csv)'
    )
    parser.add_argument(
        '--url',
        type=str,
        required=False,
        help='Web page URL (e.g., http://localhost:3000), not needed in code-only mode'
    )
    parser.add_argument(
        '--code-only',
        action='store_true',
        help='Evaluate based on code only (without URL, requires --output-file)'
    )
    parser.add_argument(
        '--output-file',
        type=Path,
        help='Model output file path (for extracting code snippets)'
    )
    parser.add_argument(
        '--enable-code',
        action='store_true',
        help='Enable code analysis (requires --output-file)'
    )
    parser.add_argument(
        '--rubric',
        type=str,
        help='Optional evaluation rubric (JSON text string)'
    )
    parser.add_argument(
        '--log-file',
        type=str,
        default='evaluation.log',
        help='Log file path (default: evaluation.log)'
    )
    
    args = parser.parse_args()
    
    if not AWORLD_AVAILABLE:
        print("Error: aworld module not installed, cannot run evaluation", file=sys.stderr)
        print("Please install aworld module: pip install aworld", file=sys.stderr)
        sys.exit(1)
    
    load_dotenv()
    setup_logging(args.log_file)

    dataset = os.getenv("TIME_TOKEN_DATASET")
    idx_env = os.getenv("TIME_TOKEN_INDEX")
    if args.csv and not dataset:
        dataset = Path(args.csv).stem
    if not dataset:
        dataset = "unknown_dataset"
    internal_index = None
    if idx_env is not None:
        try:
            internal_index = int(idx_env)
        except Exception:
            internal_index = None
    if internal_index is None and args.index is not None:
        internal_index = max(args.index - 1, 0)
    if internal_index is None:
        internal_index = -1
    set_context(f"evaluate:{dataset}:{internal_index}")
    
    if args.query:
        user_query = args.query
    elif args.csv and args.index is not None:
        user_query = read_query_from_csv(args.csv, args.index)
    else:
        parser.error("Must provide --query or --csv + --index")
    
    if args.code_only:
        if not args.output_file:
            parser.error("--code-only mode requires --output-file")
    else:
        if not args.url:
            parser.error("Non-code-only mode requires --url")
    
    code_snippet = ""
    if args.enable_code or args.code_only:
        if args.output_file:
            code_snippet = read_code_from_output(args.output_file)
            if not code_snippet and args.code_only:
                parser.error("--code-only mode requires code extraction from --output-file, but extraction failed")
        else:
            if args.code_only:
                parser.error("--code-only mode must provide --output-file")
            else:
                logging.warning("--enable-code specified but --output-file not provided, code analysis will not be used")
    
    logging.info(f"Starting evaluation:")
    logging.info(f"  User query: {user_query}")
    if args.url:
        logging.info(f"  Target URL: {args.url}")
    else:
        logging.info(f"  Target URL: None (code-only mode)")
    logging.info(f"  Code analysis: {'Enabled' if code_snippet else 'Disabled'}")
    if code_snippet:
        logging.info(f"  Code snippet length: {len(code_snippet)} characters")
    elif args.code_only:
        logging.error("  Warning: No code snippet extracted in code-only mode!")
    logging.info(f"  Mode: {'code-only' if args.code_only else os.getenv('EVAL_MODE', 'react')}")
    if args.rubric:
        logging.info("  Rubric: Provided")
    
    try:
        result = run_evaluation(
            user_query=user_query,
            html_url=args.url,
            code_snippet=code_snippet,
            enable_code=bool(code_snippet),
            rubric=args.rubric,
            code_only=args.code_only
        )

        if result["success"]:
            print("\n" + "="*50)
            print("Evaluation Result:")
            print("="*50)
            print(json.dumps(result["result"], indent=2, ensure_ascii=False))
            print("="*50)
        else:
            print(f"\nEvaluation failed: {result.get('error', 'Unknown error')}")
            print(f"Raw answer: {result.get('raw_answer', '')}")
            sys.exit(1)
            
    except Exception as e:
        logging.error(f"Error during evaluation: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()
