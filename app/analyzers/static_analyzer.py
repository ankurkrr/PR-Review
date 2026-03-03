import ast
import httpx
import logging
import google.generativeai as genai
from app.config import settings

logger = logging.getLogger(__name__)

if settings.GEMINI_API_KEY:
    genai.configure(api_key=settings.GEMINI_API_KEY)
    model = genai.GenerativeModel('gemini-2.5-flash')
else:
    model = None

async def analyze_file_ast(raw_url: str, filename: str, valid_lines: list[int]) -> list[dict]:
    """
    Fetches the raw file content and uses AST to find issues like missing docstrings
    on newly added or modified functions.
    """
    issues = []

    try:
        async with httpx.AsyncClient(follow_redirects=True) as client_http:
            resp = await client_http.get(raw_url)
            resp.raise_for_status()
            content = resp.text
            
        tree = ast.parse(content, filename=filename)
        
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                if node.lineno in valid_lines:
                    if not ast.get_docstring(node):
                        type_name = "Class" if isinstance(node, ast.ClassDef) else "Function"
                        base_comment = f"Static Analysis: {type_name} `{node.name}` is missing a docstring."
                        
                        suggestion = ""
                        logger.info(f"Missing docstring detected for {node.name}. Client loaded: {bool(client)}")
                        if client:
                            try:
                                code_segment = ast.get_source_segment(content, node)
                                logger.info(f"Code segment extraction for {node.name}: {bool(code_segment)}")
                                if code_segment:
                                    prompt = ("Analyze the following Python code and return a single, properly "
                                              "formatted Python docstring (enclosed in triple quotes) that explains "
                                              f"its purpose. Do not return anything else.\n\nCode:\n{code_segment}")
                                    response = client.models.generate_content(
                                        model='gemini-2.5-flash',
                                        contents=prompt
                                    )
                                    logger.info(f"Gemini response received for {node.name}: {bool(response and response.text)}")
                                    if response and response.text:
                                        suggestion = f"\n\nSuggested docstring:\n```python\n{response.text.strip()}\n```"
                            except Exception as ai_e:
                                logger.error(f"Error generating docstring suggestion for {node.name}: {ai_e}")
                        
                        issues.append({
                            "line": node.lineno,
                            "severity": "LOW",
                            "comment": base_comment + suggestion
                        })
    except Exception as e:
        logger.error(f"Failed to parse AST for {filename}: {e}")
        
    return issues

def detect_missing_tests(filename: str, all_changed_files: list[str]) -> list[dict]:
    issues = []
    # If the file is in 'app/' and no test files were modified
    if filename.startswith("app/") and not any("test_" in f for f in all_changed_files):
        issues.append({
            "line": 1,
            "severity": "MEDIUM",
            "comment": f"Static Analysis: `{filename}` was modified but no accompanying tests were found in this PR."
        })
    return issues
