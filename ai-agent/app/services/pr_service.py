import requests
from app.core.config import settings


def create_pr(repo):
    """Create a PR on GitHub. Requires GITHUB_TOKEN to be set."""
    if not settings.github_token:
        raise ValueError(
            "GitHub token not configured. Set GITHUB_TOKEN in .env to create PRs. "
            "However, patch generation and analysis works without it."
        )

    url = f"https://api.github.com/repos/{repo}/pulls"
    headers = {"Authorization": f"token {settings.github_token}"}
    data = {
        "title": "AI Patch",
        "head": "feature-branch",
        "base": "main"
    }

    response = requests.post(url, json=data, headers=headers)
    if response.status_code not in [200, 201]:
        raise Exception(f"Failed to create PR: {response.text}")
    return response.json()
