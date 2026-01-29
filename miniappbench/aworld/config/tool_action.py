# coding: utf-8

from aworld.core.common import ToolActionInfo, ParamInfo
from aworld.core.envs.action import ToolAction


class ChatAction(ToolAction):
    """chat between agents """
    TASK_DONE = ToolActionInfo(name="TASK_DONE",
                               desc="Complete task - with return text and if the task is finished (success=True) or not yet  completly finished (success=False), because last step is reached")


class SearchAction(ToolAction):
    """Info search actions."""
    WIKI = ToolActionInfo(name="wiki",
                          input_params={"query": ParamInfo(name="query",
                                                           type="str",
                                                           required=True,
                                                           desc="wiki search query input.")},
                          desc="Search the entity in WikiPedia and return the summary of the required page, containing factual information about the given entity.")
    DUCK_GO = ToolActionInfo(name="duck_go",
                             input_params={"query": ParamInfo(name="query",
                                                              type="str",
                                                              required=True,
                                                              desc="duckduckgo search query input"),
                                           "source": ParamInfo(name="source",
                                                               type="str",
                                                               required=False,
                                                               desc="duckduckgo search query input.",
                                                               default_value="text"),
                                           "max_results": ParamInfo(name="max_results",
                                                                    type="str",
                                                                    required=False,
                                                                    desc="duckduckgo search query input.",
                                                                    default_value=5)},
                             desc="Use DuckDuckGo search engine to search information for the given query")
    GOOGLE = ToolActionInfo(name="google",
                            input_params={"query": ParamInfo(name="query",
                                                             type="str",
                                                             required=True,
                                                             desc="google search query input."),
                                          "num_result_pages": ParamInfo(name="num_result_pages",
                                                                        type="str",
                                                                        required=False,
                                                                        desc="google search query input.",
                                                                        default_value=5)},
                            desc="Use Google search engine to search information for the given query.")
    BAIDU = ToolActionInfo(name="baidu",
                           input_params={"query": ParamInfo(name="query",
                                                            type="str",
                                                            required=True,
                                                            desc="baidu search query input."),
                                         "num_results": ParamInfo(name="num_results",
                                                                  type="str",
                                                                  required=False,
                                                                  desc="baidu search number of results.",
                                                                  default_value=5)},
                           desc="Use Baidu search engine to search information for the given query.")


class FileAction(ToolAction):
    """Definition of file supported action."""
    OPEN = ToolActionInfo(name="open",
                          input_params={},
                          desc="")


class ImageAnalysisAction(ToolAction):
    """Definition of image analysis supported action."""
    ANALYSIS = ToolActionInfo(name="analysis",
                              input_params={},
                              desc="")


class CodeExecuteAction(ToolAction):
    """Definition of code execute supported action."""
    EXECUTE_CODE = ToolActionInfo(
        name="execute_code",
        input_params={"code": ParamInfo(name="code",
                                        type="str",
                                        required=True,
                                        desc="The input code to execute. Codes should be complete and runnable (like running a script), and need to explicitly use the print statement to get the output.")},
        desc="Execute the given codes. Codes should be complete and runnable (like running a script), and need to explicitly use the print statement to get the output.")


class ShellAction(ToolAction):
    """Definition of shell execute supported action."""
    EXECUTE_SCRIPT = ToolActionInfo(
        name="execute_script",
        input_params={"script": ParamInfo(name="script",
                                          type="str",
                                          required=True,
                                          desc="The input script to execute. Script should be complete and runnable, and need to explicitly use the print statement to get the output.")},
        desc="Execute the given script, need to explicitly use the print statement to get the output.")


class DocumentExecuteAction(ToolAction):
    """Definition of Document execute supported action."""
    DOCUMENT_ANALYSIS = ToolActionInfo(
        name="document_analysis",
        input_params={"document_path": ParamInfo(name="document_path",
                                                 type="str",
                                                 required=True,
                                                 desc="The path of the document to be processed, either a local path or a URL. It can process image, video, audio, ppt, docx, pdf, doc, xls, xlsx and xml, etc.")},
        desc="Extract the content of a given document (or url) and return the processed text. It can process image, video, audio, ppt, docx, pdf, doc, xls, xlsx and xml, etc. It may filter out some information, resulting in inaccurate content.")


class PythonToolAction(ToolAction):
    """Definition of python code execute supported action."""
    EXECUTE = ToolActionInfo(
        name="execute",
        input_params={"code": ParamInfo(name="code",
                                        type="str",
                                        required=True,
                                        desc="The input python code to execute. Python codes should be complete and runnable (like running a script), and need to explicitly use the print statement to get the output.")},
        desc="Execute the given python codes. Codes should be complete and runnable (like running a script), and need to explicitly use the print statement to get the output.")


class WriteAction(ToolAction):
    """Info Write actions."""
    WRITE_HTML = ToolActionInfo(name="write_html",
                                input_params={"goal": ParamInfo(name="goal",
                                                                type="str",
                                                                required=True,
                                                                desc="the write goal, about theme, requirements for writing html file."),
                                              "information": ParamInfo(name="information",
                                                                       type="str",
                                                                       required=True,
                                                                       desc="the related information for writing html file. lengths should less than 6000 words."
                                                                       )
                                              },
                                desc="write the html file about `goal` based on `information`.")
