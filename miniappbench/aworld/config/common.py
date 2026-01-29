# coding: utf-8
from enum import Enum


class Tools(Enum):
    """Tool list supported in the framework, pre-defined to avoid spelling errors."""
    SEARCH_API = "search_api"
    SHELL = "shell"
    PYTHON_EXECUTE = "python_execute"
    CODE_EXECUTE = "code_execute"
    FILE = "file"
    IMAGE_ANALYSIS = "image_analysis"
    DOCUMENT_ANALYSIS = "document_analysis"
    HTML = "html"
    MCP = "mcp"


class Agents(Enum):
    """Agent supported in the framework, pre-defined to avoid spelling errors."""
    SEARCH = "search_agent"
    CODE_EXECUTE = "code_execute_agent"
    FILE = "file_agent"
    IMAGE_ANALYSIS = "image_analysis_agent"
    SHELL = "shell_agent"
    DOCUMENT = "document_agent"
    SUMMARY = "summary_agent"
