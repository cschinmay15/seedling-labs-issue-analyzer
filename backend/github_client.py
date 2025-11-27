import os
from typing import Dict, Any, List

import httpx


class GitHubError(Exception):
    """Generic GitHub API error."""


class GitHubClient:
    """
    Client for fetching GitHub issue data via the GitHub API.
    
    Handles pagination for comments and includes in-memory caching for performance.
    """

    def __init__(self, token: str | None = None) -> None:
        """
        Initialize the GitHub client.
        
        Args:
            token: GitHub personal access token (optional, can use env var)
        """
        self.base_url = "https://api.github.com"
        self.token = token or os.getenv("GITHUB_TOKEN")
        self._cache: Dict[str, Dict[str, Any]] = {}

    async def _fetch_all_comments(
        self, client: httpx.AsyncClient, comments_url: str, headers: Dict[str, str]
    ) -> List[Dict[str, Any]]:
        """
        Fetch all comments with pagination support.
        
        GitHub API paginates results, so we need to follow 'next' links.
        
        Args:
            client: HTTP client instance
            comments_url: URL to fetch comments from
            headers: Request headers
            
        Returns:
            List of all comment dictionaries
        """
        all_comments: List[Dict[str, Any]] = []
        page = 1
        per_page = 100  # Maximum allowed by GitHub API
        
        while True:
            url = f"{comments_url}?page={page}&per_page={per_page}"
            try:
                resp = await client.get(url, headers=headers)
                resp.raise_for_status()
                page_comments: List[Dict[str, Any]] = resp.json()
                
                if not page_comments:
                    break
                
                all_comments.extend(page_comments)
                
                # Check if there are more pages
                link_header = resp.headers.get("Link", "")
                if 'rel="next"' not in link_header:
                    break
                
                page += 1
                
                # Safety limit: don't fetch more than 500 comments
                if len(all_comments) >= 500:
                    break
                    
            except httpx.HTTPStatusError as e:
                if e.response.status_code == 404:
                    # No comments endpoint or issue doesn't exist
                    break
                raise GitHubError(f"Failed to fetch comments: {e.response.status_code}") from e
        
        return all_comments

    async def fetch_issue(self, owner: str, repo: str, issue_number: int) -> Dict[str, Any]:
        """
        Fetch issue data including title, body, and all comments.
        
        Handles edge cases like:
        - Issues with no comments
        - Issues with very long bodies
        - Private repositories (requires token)
        - Rate limiting (basic handling)
        
        Args:
            owner: Repository owner
            repo: Repository name
            issue_number: Issue number to fetch
            
        Returns:
            Dictionary with 'title', 'body', and 'comments' keys
            
        Raises:
            GitHubError: If issue cannot be fetched
        """
        cache_key = f"{owner}/{repo}#{issue_number}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        headers = {"Accept": "application/vnd.github+json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"

        async with httpx.AsyncClient(timeout=30.0) as client:
            issue_url = f"{self.base_url}/repos/{owner}/{repo}/issues/{issue_number}"
            
            try:
                issue_resp = await client.get(issue_url, headers=headers)
                
                if issue_resp.status_code == 404:
                    raise GitHubError(
                        f"Issue #{issue_number} not found in {owner}/{repo}. "
                        "Double-check the repository URL and issue number."
                    )
                elif issue_resp.status_code == 403:
                    # Rate limit or private repo
                    rate_limit_remaining = issue_resp.headers.get("X-RateLimit-Remaining", "?")
                    if rate_limit_remaining == "0":
                        raise GitHubError(
                            "GitHub API rate limit exceeded. "
                            "Set GITHUB_TOKEN in your .env file to increase limits."
                        )
                    raise GitHubError(
                        "Access denied. The repository may be private or you need authentication."
                    )
                
                issue_resp.raise_for_status()
                issue_data = issue_resp.json()
                
                # Check if it's actually a PR (GitHub API returns PRs in issues endpoint)
                if issue_data.get("pull_request"):
                    raise GitHubError(
                        f"#{issue_number} is a pull request, not an issue. "
                        "Please provide an issue number instead."
                    )

                # Fetch all comments with pagination
                comments_url = f"{issue_url}/comments"
                comments_data = await self._fetch_all_comments(client, comments_url, headers)

            except httpx.TimeoutException as e:
                raise GitHubError("Request to GitHub API timed out. Please try again.") from e
            except httpx.RequestError as e:
                raise GitHubError(f"Network error connecting to GitHub API: {e}") from e

        combined = {
            "title": issue_data.get("title", "").strip() or "Untitled",
            "body": issue_data.get("body", "").strip() or "",
            "comments": [
                comment.get("body", "").strip() 
                for comment in comments_data 
                if comment.get("body", "").strip()
            ],
        }

        self._cache[cache_key] = combined
        return combined

