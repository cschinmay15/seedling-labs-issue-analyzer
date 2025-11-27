from pydantic import BaseModel, Field
from typing import List


class IssueContent(BaseModel):
    """
    Model representing the content of a GitHub issue.
    
    Attributes:
        title: The issue title
        body: The issue body/description
        comments: List of comment bodies from the issue thread
    """
    title: str
    body: str
    comments: List[str] = Field(default_factory=list, description="List of comment bodies")


class IssueAnalysisResponse(BaseModel):
    """
    Model representing the AI-generated analysis of a GitHub issue.
    
    This matches the required output format from the specification.
    
    Attributes:
        summary: One-sentence summary of the user's problem or request
        type: Issue classification (bug, feature_request, documentation, question, or other)
        priority_score: Score from 1-5 with justification
        suggested_labels: Array of 2-3 relevant GitHub labels
        potential_impact: Brief sentence on potential user impact (if bug)
    """
    summary: str = Field(..., description="One-sentence summary of the issue")
    type: str = Field(..., description="Issue type: bug, feature_request, documentation, question, or other")
    priority_score: str = Field(..., description="Priority score from 1-5 with justification")
    suggested_labels: List[str] = Field(..., description="2-3 relevant GitHub labels")
    potential_impact: str = Field(..., description="Potential impact on users if this is a bug")

