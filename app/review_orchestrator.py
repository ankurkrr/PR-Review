import asyncio
import logging
import datetime
from app.github_client import GithubClient
from app.analyzers.static_analyzer import analyze_file_ast, detect_missing_tests
from app.analyzers.ai_reviewer import review_patch_with_ai
from app.utils.diff_mapper import get_valid_lines_from_patch, map_comment_to_valid_line

logger = logging.getLogger(__name__)

async def process_file(file_data: dict, all_changed_files: list[str]) -> list[dict]:
    """
    Process a single Python file changed in the PR.
    Runs static analysis and AI review, mapping results to valid diff lines.
    Returns a list of review comments formatted for GitHub API.
    """
    filename = file_data["filename"]
    patch = file_data.get("patch", "")
    raw_url = file_data.get("raw_url")
    
    valid_lines = get_valid_lines_from_patch(patch)
    if not valid_lines:
        logger.info(f"Skipping {filename}: No valid added/modified lines in patch.")
        return []

    # 1. Run Static Analyzers
    static_issues = []
    
    # Check for missing tests
    missing_tests = detect_missing_tests(filename, all_changed_files)
    static_issues.extend(missing_tests)
    
    # Check AST for docstrings (only on lines that were touched)
    if raw_url:
        ast_issues = await analyze_file_ast(raw_url, filename, valid_lines)
        static_issues.extend(ast_issues)

    # 2. Run AI Reviewer
    ai_issues = await review_patch_with_ai(filename, patch)

    # Combine and validate issues
    all_issues = static_issues + ai_issues
    github_comments = []

    issues_by_line = {}
    for issue in all_issues:
        comment_line = issue.get("line")
        valid_line = map_comment_to_valid_line(comment_line, valid_lines)
        
        comment_text = issue.get("comment", "")
        # Remove Static Analysis prefix for cleaner output
        if comment_text.startswith("Static Analysis: "):
            comment_text = comment_text[len("Static Analysis: "):]
            
        if valid_line not in issues_by_line:
            issues_by_line[valid_line] = []
        issues_by_line[valid_line].append(comment_text)
        
    for valid_line, texts in issues_by_line.items():
        combined_text = " ".join(texts)
        comment_body = f"🤖 PR Review Bot — Line {valid_line}: {combined_text}"
        
        github_comments.append({
            "path": filename,
            "line": valid_line,
            "side": "RIGHT",
            "body": comment_body
        })
        
    return github_comments


async def process_pr_review(repo_full_name: str, pr_number: int):
    """
    Main orchestration function triggered by the webhook.
    Fetches PR -> Filters Python files -> Analyzes in parallel -> Posts single review.
    """
    logger.info(f"Starting review process for {repo_full_name}#{pr_number}")
    gh = GithubClient()
    
    try:
        # 1. Fetch PR and changed Python files
        pr = gh.get_pr(repo_full_name, pr_number)
        commit_id = pr.head.sha
        py_files = gh.get_python_files(repo_full_name, pr_number)
        
        if not py_files:
            logger.info(f"No Python files to review in {repo_full_name}#{pr_number}")
            return
            
        all_changed_filenames = [f["filename"] for f in py_files]
        
        # 2. Process Files in Parallel (Limit concurrency to avoid rate limits / latency spikes)
        # Process max 10 files to keep latency down
        files_to_process = py_files[:10]
        
        tasks = [process_file(f, all_changed_filenames) for f in files_to_process]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        consolidated_comments = []
        for res in results:
            if isinstance(res, Exception):
                logger.error(f"Error processing file: {res}")
            else:
                consolidated_comments.extend(res)
                
        # Save review locally
        try:
            now = datetime.datetime.now().strftime("%B %d, %Y at %I:%M %p")
            with open("saved_reviews.txt", "a", encoding="utf-8") as f:
                f.write(f"\n{'='*70}\n")
                f.write(f"  PR Review: {repo_full_name} #{pr_number}\n")
                f.write(f"  Date:      {now}\n")
                f.write(f"{'='*70}\n\n")
                
                if not consolidated_comments:
                    f.write("✅ No issues found. The PR looks good to go!\n\n")
                else:
                    # Group comments by file for better readability
                    comments_by_file = {}
                    for c in consolidated_comments:
                        path = c['path']
                        if path not in comments_by_file:
                            comments_by_file[path] = []
                        comments_by_file[path].append(c)
                        
                    for path, comments in comments_by_file.items():
                        f.write(f"📁 File: {path}\n")
                        f.write(f"{'-'*70}\n")
                        for c in comments:
                            # Remove markdown bold asterisks for plain text readability
                            clean_body = c['body'].replace('**', '')
                            if clean_body.startswith("🤖 PR Review Bot — "):
                                clean_body = clean_body.replace("🤖 PR Review Bot — ", "  • ")
                            f.write(f"{clean_body}\n")
                        f.write("\n")
        except Exception as e:
            logger.error(f"Failed to save review locally: {e}")

        # 3. Post the Consolidated Review
        result = await gh.post_review(
            repo_name=repo_full_name,
            pr_number=pr_number,
            commit_id=commit_id,
            comments=consolidated_comments
        )
        
        logger.info(f"Successfully posted review for {repo_full_name}#{pr_number}. Response: {result}")

    except Exception as e:
        logger.error(f"Failed to complete review for {repo_full_name}#{pr_number}: {e}")
