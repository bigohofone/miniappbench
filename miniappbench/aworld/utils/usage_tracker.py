# coding: utf-8
"""
Usage tracker for token counting and context tracking.
"""

_context = None


def set_context(context: str):
    """Set the current context for usage tracking."""
    global _context
    _context = context


def get_and_reset():
    """Get and reset the current context."""
    global _context
    result = _context
    _context = None
    return result
