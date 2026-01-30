#!/usr/bin/env python3
"""
Extract all unique classes from JSON file and generate a report.
"""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path


def extract_classes(json_file: Path, output_file: Path = None):
    """Extract all unique classes from JSON file."""
    with open(json_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    classes = [item.get('class', '') for item in data if 'class' in item]
    unique_classes = sorted(set(classes))
    class_counts = Counter(classes)
    
    # Group items by class
    items_by_class = defaultdict(list)
    for item in data:
        cls = item.get('class', '')
        if cls:
            items_by_class[cls].append(item)
    
    # Print report
    print("=" * 60)
    print("Class Extraction Report")
    print("=" * 60)
    print(f"\nTotal records: {len(data)}")
    print(f"Unique classes: {len(unique_classes)}\n")
    
    print("Class Distribution:")
    print("-" * 60)
    for cls in unique_classes:
        count = class_counts[cls]
        percentage = (count / len(data)) * 100
        print(f"  {cls:25s}: {count:3d} ({percentage:5.1f}%)")
    
    print("\n" + "=" * 60)
    print("All Unique Classes:")
    print("=" * 60)
    for cls in unique_classes:
        print(f"  - {cls}")
    
    # Save to file if specified
    if output_file:
        output_file.parent.mkdir(parents=True, exist_ok=True)
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump({
                "total_records": len(data),
                "unique_classes": unique_classes,
                "class_distribution": dict(class_counts),
                "classes": unique_classes
            }, f, indent=2, ensure_ascii=False)
        print(f"\n✓ Results saved to: {output_file}")
    
    return unique_classes, class_counts


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage: python extract_classes.py <json_file> [output_file]")
        sys.exit(1)
    
    json_file = Path(sys.argv[1])
    output_file = Path(sys.argv[2]) if len(sys.argv) > 2 else None
    
    extract_classes(json_file, output_file)
