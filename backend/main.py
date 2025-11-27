import logging
import os
from typing import Tuple

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from github_client import GitHubClient, GitHubError
from llm import IssueAnalyzerLLM
from models import IssueContent, IssueAnalysisResponse

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
load_dotenv()

app = FastAPI(
    title="Seedling Labs Issue Analyzer",
    version="0.1.0",
    description="AI-powered GitHub issue analysis API that provides structured summaries, "
                "priority scores, and suggested labels using LLMs."
)
logger = logging.getLogger("seedling.issue_analyzer")

# CORS middleware for frontend access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify exact origins
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize clients
github_client = GitHubClient()
llm_client = IssueAnalyzerLLM()


def parse_repo_url(repo_url: str) -> Tuple[str, str]:
    """
    Parse a GitHub repository URL to extract owner and repository name.
    
    Handles various URL formats:
    - https://github.com/owner/repo
    - https://github.com/owner/repo.git
    - github.com/owner/repo
    
    Args:
        repo_url: Full or partial GitHub repository URL
        
    Returns:
        Tuple of (owner, repo_name)
        
    Raises:
        ValueError: If URL format is invalid
    """
    trimmed = repo_url.strip()
    if not trimmed:
        raise ValueError("Repository URL is required.")
    
    trimmed = trimmed.rstrip("/")
    if trimmed.endswith(".git"):
        trimmed = trimmed[:-4]
    
    if "github.com/" not in trimmed:
        raise ValueError("Please provide a valid GitHub URL (e.g., https://github.com/owner/repo).")
    
    parts = trimmed.split("github.com/")[-1].split("/")
    if len(parts) < 2:
        raise ValueError("Repository URL should look like https://github.com/owner/name")
    
    owner, repo = parts[0], parts[1]
    if not owner or not repo:
        raise ValueError("Invalid repository format. Expected: https://github.com/owner/repo")
    
    return owner, repo


@app.get("/health")
async def health() -> dict:
    """
    Health check endpoint for monitoring and deployment verification.
    
    Returns:
        Status dictionary indicating API is operational
    """
    return {"status": "ok", "service": "Seedling Labs Issue Analyzer"}


@app.get("/analyze-issue", response_model=IssueAnalysisResponse)
async def analyze_issue(
    repo_url: str = Query(..., description="Full GitHub repository URL (e.g., https://github.com/facebook/react)"),
    issue_number: int = Query(..., description="Issue number to analyze", ge=1),
) -> IssueAnalysisResponse:
    """
    Analyze a GitHub issue and return structured AI-generated summary.
    
    This endpoint:
    1. Fetches the issue data from GitHub API (title, body, comments)
    2. Processes it through an LLM for analysis
    3. Returns structured JSON with summary, type, priority, labels, and impact
    
    Args:
        repo_url: Full GitHub repository URL
        issue_number: Issue number (must be >= 1)
        
    Returns:
        Structured analysis response with summary, type, priority_score,
        suggested_labels, and potential_impact
        
    Raises:
        HTTPException 400: Invalid repository URL format
        HTTPException 404: Issue not found or repository doesn't exist
        HTTPException 500: Internal server error during analysis
    """
    try:
        logger.info(f"Analyzing issue #{issue_number} from {repo_url}")
        owner, repo = parse_repo_url(repo_url)
        raw_issue = await github_client.fetch_issue(owner, repo, issue_number)
        issue = IssueContent(**raw_issue)
        summary = llm_client.analyze_issue(issue)
        logger.info(f"Successfully analyzed issue #{issue_number} - Type: {summary.type}")
        return summary
    except ValueError as exc:
        logger.warning(f"Invalid input: {exc}")
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except GitHubError as exc:
        logger.warning(f"GitHub API error: {exc}")
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except HTTPException:
        raise
    except Exception as exc:  # pragma: no cover - last resort
        logger.exception("Unexpected failure while analyzing issue.")
        raise HTTPException(
            status_code=500,
            detail="An unexpected error occurred while analyzing the issue. Please try again."
        ) from exc

