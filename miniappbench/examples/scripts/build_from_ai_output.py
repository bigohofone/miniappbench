#!/usr/bin/env python3
"""
Extract file names and code blocks from LLM descriptions/outputs, generating
corresponding project files.

Input format convention (compatible with previous output style):
- Lines starting with "#### `path/to/file`" mark that the next code block belongs to that file.
- Code blocks are wrapped in triple backticks ```, content is written to file as-is (fences removed).
- A single output can contain multiple files, generated in order of appearance.

Usage:
  python -m examples.scripts.build_from_ai_output -i ai_output.txt -o /target/dir
  # Or read from stdin
  python -m examples.scripts.build_from_ai_output -o /target/dir < ai_output.txt

The script will:
- Automatically create necessary subdirectories
- If file already exists, automatically adjust filename (add numeric suffix, e.g., file_1.txt, file_2.txt)
- Print generated file list to stdout
"""

import argparse
import re
import sys
import shutil
from pathlib import Path
from typing import Optional


def extract_path_from_line(line: str) -> Optional[str]:
    """
    Extract file path from a line of text, supporting multiple formats (in priority order):
    1. **path/to/file** - Markdown bold
    2. *path/to/file* - Markdown italic (note: avoid false matches with regular text)
    3. `path/to/file` - Backtick wrapped
    4. #### `path/to/file` - Heading + backtick
    5. ##/###/#### path/to/file - Markdown heading (2-6 #)
    6. path/to/file - Direct path (if it looks like a file path)
    """
    stripped = line.strip()
    if not stripped or stripped.startswith('```'):
        return None
    
    # Format 1: **path/to/file** - Markdown bold (most common)
    if stripped.startswith('**') and stripped.endswith('**') and len(stripped) > 4:
        path = stripped[2:-2].strip()
        # Skip URLs
        if path and not path.startswith(('http://', 'https://', 'file://')):
            if '/' in path or '.' in path:
                return path
    
    # Format 2: `path/to/file` - Backtick wrapped (prioritized over italic to avoid false matches)
    # But avoid matching template strings in code, such as `${variable}` or `text`
    # Real file paths usually contain `/` or file extensions (e.g., `.tsx`, `.js`, `.css`)
    if stripped.startswith('`') and stripped.endswith('`') and len(stripped) > 2:
        path = stripped[1:-1].strip()
        # Skip URLs
        if path and not path.startswith(('http://', 'https://', 'file://')):
            # Stricter check: must contain path separator or look like a file extension
            if '/' in path or ('.' in path and any(path.endswith(ext) for ext in ['.tsx', '.ts', '.js', '.jsx', '.css', '.html', '.json', '.md', '.vue', '.svelte'])):
                # Exclude template string format (e.g., `${variable}`)
                if not (path.startswith('${') and path.endswith('}')):
                    return path
    
    # Format 3: #### `path/to/file` - Heading + backtick
    if '`' in stripped and stripped.count('`') >= 2:
        # Extract content between backticks
        parts = stripped.split('`')
        for i in range(len(parts) - 1):
            if i % 2 == 1:  # Odd indices are content inside backticks
                path = parts[i].strip()
                # Skip URLs
                if path and not path.startswith(('http://', 'https://', 'file://')):
                    if '/' in path or '.' in path:
                        return path
    
    # Format 4: ##/###/#### path/to/file - Markdown heading (2-6 #)
    if stripped.startswith('#'):
        hash_count = 0
        for char in stripped:
            if char == '#':
                hash_count += 1
            else:
                break
        
        if 2 <= hash_count <= 6:  # Support ## to ######
            path = stripped[hash_count:].strip()
            # Remove possible backticks
            if path.startswith('`') and path.endswith('`'):
                path = path[1:-1].strip()
            # Remove possible bold/italic markers
            if path.startswith('**') and path.endswith('**'):
                path = path[2:-2].strip()
            elif path.startswith('*') and path.endswith('*') and len(path) > 2:
                path = path[1:-1].strip()
            
            # Skip URLs
            if path and not path.startswith(('http://', 'https://', 'file://')):
                # Skip numbered list items or titles (e.g., "1. Setup & Run:", "2. Usage:")
                if not re.match(r'^\d+\.\s+.*:', path):
                    if '/' in path or '.' in path:
                        return path
    
    # Format 5: *path/to/file* - Markdown italic (checked last to avoid false matches)
    if stripped.startswith('*') and stripped.endswith('*') and len(stripped) > 2:
        # Ensure it's not a bold marker
        if not (stripped.startswith('**') and stripped.endswith('**')):
            path = stripped[1:-1].strip()
            # Skip URLs and numbered list items
            if path and not path.startswith(('http://', 'https://', 'file://')):
                if not re.match(r'^\d+\.\s+.*:', path):
                    if ('/' in path or '.' in path) and not path.startswith('*'):
                        return path
    
    return None


def parse_blocks(text: str):
    """
    Parse text, extracting file paths and code blocks.
    
    Supports multiple formats, automatically recognizes:
    - **path/to/file** - Markdown bold
    - *path/to/file* - Markdown italic
    - `path/to/file` - Backtick
    - #### `path/to/file` - Heading + backtick
    - ##/###/#### path/to/file - Markdown heading
    - path/to/file - Direct path (if next line is a code block)
    """
    current_path = None
    in_code = False
    buffer = []
    lines = text.splitlines()
    
    for i, line in enumerate(lines):
        stripped = line.strip()
        
        # Skip empty lines and code block markers
        if not stripped or stripped.startswith('```'):
            # Handle code block start/end
            if stripped.startswith('```'):
                if not in_code:
                    # Enter code block
                    in_code = True
                    buffer = []
                    # If current line is code block start and next line might be a path, check first
                    if i + 1 < len(lines):
                        next_line = lines[i + 1].strip()
                        if next_line and not next_line.startswith('```'):
                            # Next line might be a path, skip for now
                            pass
                    continue
                else:
                    # End code block
                    if current_path:
                        yield current_path, "\n".join(buffer) + "\n"
                    current_path = None
                    in_code = False
                    buffer = []
                    continue
            # Empty lines are preserved in code blocks
            if in_code:
                buffer.append(line)
            continue
        
        # Try to extract path from current line (but not inside code blocks to avoid false matches with template strings)
        # Only extract when outside code blocks or when it's an explicit file path marker (e.g., #### `path`)
        extracted_path = None
        if not in_code:
            # Not in code block, can try to extract path
            extracted_path = extract_path_from_line(line)
        elif stripped.startswith('####') or stripped.startswith('###') or stripped.startswith('##'):
            # In code block, but if it's an explicit Markdown heading format, might be a new file path marker
            # In this case, end current code block first
            extracted_path = extract_path_from_line(line)
            if extracted_path:
                # If path extracted, save current code block first
                if current_path:
                    yield current_path, "\n".join(buffer) + "\n"
                buffer = []
                current_path = extracted_path
                in_code = False
                continue
        
        if extracted_path and not in_code:
            # If there was an incomplete code block before, save it first
            if current_path:
                yield current_path, "\n".join(buffer) + "\n"
                buffer = []
            current_path = extracted_path
            in_code = False
            continue
        
        # If not in code block and next line is a code block, current line might be a path
        if not in_code and i + 1 < len(lines):
            next_line = lines[i + 1].strip()
            if next_line.startswith('```'):
                # Check if current line looks like a file path
                if '/' in stripped or ('.' in stripped and len(stripped) < 100):
                    # Might be a file path
                    if current_path:
                        # If path already exists, save previous one first
                        pass
                    current_path = stripped
                    continue
        
        # Content in code block
        if in_code:
            buffer.append(line)
    
    # Handle incomplete code block at end of file
    if in_code and current_path and buffer:
        yield current_path, "\n".join(buffer) + "\n"


def extract_project_info(text: str) -> Optional[str]:
    """
    Extract project introduction and operation guide from text.
    
    Look for format:
    ## Project Introduction
    [content]
    
    ## Operation Guide
    [content]
    
    Also supports legacy Chinese format for backward compatibility.
    
    Returns extracted content, or None if not found.
    """
    lines = text.splitlines()
    info_lines = []
    in_info_section = False
    found_intro = False
    found_guide = False
    start_index = -1
    
    # First find the start position of project introduction or operation guide
    for i, line in enumerate(lines):
        stripped = line.strip()
        
        # Check if entering project introduction section (support both English and Chinese)
        if (stripped == '## Project Introduction' or stripped.startswith('## Project Introduction') or
            stripped == '## 项目简介' or stripped.startswith('## 项目简介')):
            in_info_section = True
            found_intro = True
            start_index = i
            info_lines.append(line)
            continue
        
        # Check if entering operation guide section (support both English and Chinese)
        if (stripped == '## Operation Guide' or stripped.startswith('## Operation Guide') or
            stripped == '## 操作指南' or stripped.startswith('## 操作指南')):
            if not in_info_section:
                # If haven't started collecting, start now
                in_info_section = True
                start_index = i
            found_guide = True
            info_lines.append(line)
            continue
        
        # If already in info section
        if in_info_section:
            # If encounter file path marker (indicates end of project info section), stop collecting
            extracted_path = extract_path_from_line(line)
            if extracted_path:
                # Encountered file path, stop collecting
                break
            
            # If encounter code block start, also stop (project info should be before code blocks)
            if stripped.startswith('```'):
                break
            
            # If encounter other level-2 headings (but not project introduction or operation guide), also stop
            if (stripped.startswith('##') and 
                not (stripped.startswith('## Project Introduction') or stripped.startswith('## Operation Guide') or
                     stripped.startswith('## 项目简介') or stripped.startswith('## 操作指南'))):
                # Might be other section, stop collecting
                break
            
            info_lines.append(line)
    
    # If found project introduction or operation guide, return content
    if found_intro or found_guide:
        result = '\n'.join(info_lines).strip()
        if result:
            return result
    
    return None


def get_unique_output_dir(base_dir: Path) -> Path:
    """
    If output directory already exists, automatically create a new directory (add numeric suffix).
    Example: template -> template1 -> template2
    
    Ensures directories are always created under the specified parent directory,
    never in the parent's parent directory.
    """
    # Ensure parent directory exists
    parent = base_dir.parent
    parent.mkdir(parents=True, exist_ok=True)
    
    # If base directory doesn't exist, return directly
    if not base_dir.exists():
        return base_dir
    
    # Get directory name (e.g., template)
    dir_name = base_dir.name
    
    # Try adding numeric suffix under the same parent directory (template1, template2, etc.)
    counter = 1
    while True:
        new_name = f"{dir_name}{counter}"
        new_path = parent / new_name
        if not new_path.exists():
            return new_path
        counter += 1


def main():
    parser = argparse.ArgumentParser(
        description='Build project files from model output',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Usage examples:
  # Read from file
  python -m examples.scripts.build_from_ai_output -i ai_output.txt -o /target/dir
  
  # Read from stdin
  python -m examples.scripts.build_from_ai_output -o /target/dir < ai_output.txt
  
  # Use default output directory
  python -m examples.scripts.build_from_ai_output -i ai_output.txt
        """
    )
    parser.add_argument(
        '-i', '--input',
        type=Path,
        required=True,
        help='Input file path (contains AI output text file)'
    )
    parser.add_argument(
        '-o',
        '--output',
        default=None,
        help='Target root directory (default: relative to project root)',
    )
    args = parser.parse_args()

    # Read input file
    input_file = Path(args.input)
    if not input_file.exists():
        print(f'Error: Input file does not exist: {input_file}', file=sys.stderr)
        sys.exit(1)
    
    try:
        text = input_file.read_text(encoding='utf-8')
    except Exception as e:
        print(f'Error: Failed to read input file: {e}', file=sys.stderr)
        sys.exit(1)
    
    # Resolve output directory - if not specified, use project root / web / claude / template
    if args.output is None:
        project_root = Path(__file__).resolve().parent.parent.parent
        base_output = project_root / "web" / "claude" / "template"
    else:
        base_output = Path(args.output).expanduser()
    
    out_root = base_output
    
    # If output directory exists, change to "overwrite" strategy: delete entirely then rebuild
    if out_root.exists():
        print(f'Output directory exists, will be overwritten: {out_root}')
        shutil.rmtree(out_root)
    else:
        print(f'Using output directory: {out_root}')
    
    out_root.mkdir(parents=True, exist_ok=True)

    # Extract project introduction and operation guide
    project_info = extract_project_info(text)
    if project_info:
        info_file = out_root / 'PROJECT_INFO.md'
        info_file.write_text(project_info, encoding='utf-8')
        print(f'✓ Extracted project introduction and operation guide: {info_file}')
    else:
        print('⚠️  Project introduction and operation guide not found (format: ## Project Introduction / ## Operation Guide)')

    created = []
    
    for rel_path, content in parse_blocks(text):
        # Remove template/ prefix from path (if exists)
        # Because output directory itself is already template/template1/template2 etc.
        # Support both Unix and Windows path formats
        if rel_path.startswith('template/'):
            rel_path = rel_path[len('template/'):]
        elif rel_path.startswith('template\\'):
            rel_path = rel_path[len('template\\'):]
        
        # Uniformly convert Windows path separators to Unix format
        rel_path = rel_path.replace('\\', '/').strip()

        # Defensive handling: skip obviously invalid / directory-like "paths" to avoid write_text on directories
        # 1. Empty string / "." / "./"
        if not rel_path or rel_path in ('.', './'):
            print(f"⚠️  Skipping invalid path: {repr(rel_path)}", file=sys.stderr)
            continue
        # 2. Pure directory ending (e.g., "foo/bar/") - remove trailing "/"
        if rel_path.endswith('/'):
            rel_path = rel_path.rstrip('/')
            # Verify again to prevent becoming empty
            if not rel_path:
                print(f"⚠️  Skipping invalid path: {repr(rel_path)}", file=sys.stderr)
                continue
        
        target = out_root / rel_path

        # If target is already a directory, also skip (prevent IsADirectoryError)
        if target.is_dir():
            print(f"⚠️  Detected directory path, skipping file write: {target}", file=sys.stderr)
            continue

        target.parent.mkdir(parents=True, exist_ok=True)
        
        # Write directly, overwrite if file exists (since we're already in a new directory)
        target.write_text(content, encoding='utf-8')
        created.append(str(target))

    if not created:
        print('No file definitions matching the format detected (need format like "#### `path`" + code block)', file=sys.stderr)
        sys.exit(1)

    print(f'\nGeneration complete ({len(created)} files):')
    for p in created:
        print(f'  ✓ {p}')
    
    print(f'\nProject directory: {out_root}')


if __name__ == '__main__':
    main()
