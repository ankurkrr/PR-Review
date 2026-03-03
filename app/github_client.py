import httpx
from github import Github, Auth
from app.config import settings

class GithubClient:
    def __init__(self):
        self.token = settings.GITHUB_TOKEN
        self.auth = Auth.Token(settings.GITHUB_TOKEN)
        self.client = Github(auth=self.auth)
    
    def get_pr(self, repo_name: str, pr_number: int):
        repo = self.client.get_repo(repo_name)
        return repo.get_pull(pr_number)
    
    def get_python_files(self, repo_name: str, pr_number: int):
        pr = self.get_pr(repo_name, pr_number)
        files = pr.get_files()
        
        py_files = []
        for f in files:
            if f.filename.endswith(".py") and f.status in ["added", "modified", "renamed", "copied"]:
                py_files.append({
                    "filename": f.filename,
                    "patch": f.patch,
                    "status": f.status,
                    "additions": f.additions,
                    "deletions": f.deletions,
                    "changes": f.changes,
                    "raw_url": f.raw_url
                })
        return py_files

    async def post_review(self, repo_name: str, pr_number: int, commit_id: str, comments: list):
        """
        Post a single consolidated review to the PR using GitHub's Pull Request Reviews API.
        comments should be a list of dicts:
        {
            "path": "file.py",
            "line": 23,
            "side": "RIGHT",
            "body": "Comment text"
        }
        """
        url = f"https://api.github.com/repos/{repo_name}/pulls/{pr_number}/reviews"
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/vnd.github.v3+json",
            "X-GitHub-Api-Version": "2022-11-28"
        }
        
        payload = {
            "commit_id": commit_id,
            "event": "COMMENT", 
            "comments": comments
        }
        
        if not comments:
            # If no comments, we can just post a simple "LGTM" or do nothing.
            # To reduce noise, we simply do nothing if there are no comments to make.
            return {"status": "skipped", "reason": "No comments to post"}

        async with httpx.AsyncClient() as client:
            response = await client.post(url, headers=headers, json=payload)
            response.raise_for_status()
            return response.json()
