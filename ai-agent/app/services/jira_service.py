import requests
from base64 import b64encode
from app.core.config import settings


class JiraClient:
    def __init__(self):
        if not settings.jira_url or not settings.jira_username or not settings.jira_api_token:
            raise ValueError("JIRA credentials not configured. Please set JIRA_URL, JIRA_USERNAME, and JIRA_API_TOKEN in .env")
        
        self.base_url = settings.jira_url.rstrip('/')
        self.username = settings.jira_username
        self.api_token = settings.jira_api_token
        self.auth = self._get_auth()

    def _get_auth(self):
        """Generate Basic Auth header"""
        credentials = f"{self.username}:{self.api_token}"
        encoded = b64encode(credentials.encode()).decode()
        return f"Basic {encoded}"

    def _make_request(self, endpoint, method="GET", data=None):
        """Make authenticated request to JIRA API"""
        url = f"{self.base_url}/rest/api/3{endpoint}"
        headers = {
            "Authorization": self.auth,
            "Accept": "application/json",
            "Content-Type": "application/json"
        }

        try:
            if method == "GET":
                response = requests.get(url, headers=headers, timeout=10)
            elif method == "POST":
                response = requests.post(url, headers=headers, json=data, timeout=10)
            else:
                raise ValueError(f"Unsupported method: {method}")

            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            raise Exception(f"JIRA API Error: {str(e)}")

    def get_issue(self, issue_key):
        """Fetch JIRA issue details by key (e.g., 'PROJ-123')"""
        try:
            # Try direct endpoint first
            endpoint = f"/issues/{issue_key}"
            return self._make_request(endpoint)
        except Exception as e:
            if "404" in str(e) or "Not Found" in str(e):
                # Fall back to JQL search
                url = f"{self.base_url}/rest/api/3/search/jql"
                headers = {
                    "Authorization": self.auth,
                    "Accept": "application/json",
                    "Content-Type": "application/json"
                }
                params = {
                    "jql": f"key = {issue_key}",
                    "fields": ["key", "summary", "description", "issuetype", "status", "priority", "assignee", "reporter", "created", "updated", "labels", "comment"]
                }
                response = requests.get(url, headers=headers, params=params, timeout=10)
                response.raise_for_status()
                data = response.json()
                issues = data.get('issues', [])
                if issues:
                    return issues[0]
                else:
                    raise Exception(f"JIRA ticket {issue_key} not found")
            else:
                raise

    def parse_issue(self, issue_data):
        """Extract relevant fields from JIRA issue"""
        fields = issue_data.get("fields", {})
        
        # Handle description - it can be a string or a complex object
        raw_description = fields.get("description", "")
        if isinstance(raw_description, dict):
            # Complex description format - extract text from content
            description = self._extract_text_from_description(raw_description)
        else:
            description = raw_description

        return {
            "key": issue_data.get("key"),
            "summary": fields.get("summary", ""),
            "description": description,
            "issue_type": (fields.get("issuetype") or {}).get("name", ""),
            "status": (fields.get("status") or {}).get("name", ""),
            "priority": (fields.get("priority") or {}).get("name", ""),
            "assignee": (fields.get("assignee") or {}).get("displayName", "Unassigned"),
            "reporter": (fields.get("reporter") or {}).get("displayName", ""),
            "created": fields.get("created", ""),
            "updated": fields.get("updated", ""),
            "labels": fields.get("labels", []),
            "comments": [
                {
                    "author": (comment.get("author") or {}).get("displayName", ""),
                    "body": comment.get("body", ""),
                    "created": comment.get("created", "")
                }
                for comment in (fields.get("comment") or {}).get("comments", [])
            ]
        }
    
    def _extract_text_from_description(self, desc_obj):
        """Extract plain text from JIRA rich text description object"""
        if not desc_obj or not isinstance(desc_obj, dict):
            return ""
        
        content = desc_obj.get("content", [])
        text_parts = []
        
        def extract_from_content(items):
            for item in items:
                if isinstance(item, dict):
                    if item.get("type") == "text":
                        text_parts.append(item.get("text", ""))
                    elif item.get("type") == "paragraph":
                        extract_from_content(item.get("content", []))
                        text_parts.append("\n")
                    elif item.get("type") in ["heading1", "heading2", "heading3"]:
                        extract_from_content(item.get("content", []))
                        text_parts.append("\n")
                    else:
                        extract_from_content(item.get("content", []))
        
        extract_from_content(content)
        return "".join(text_parts).strip()

    def format_issue_for_llm(self, issue_data):
        """Format JIRA issue data for LLM context"""
        parsed = self.parse_issue(issue_data)

        formatted = f"""
JIRA Ticket: {parsed['key']}
Title: {parsed['summary']}
Type: {parsed['issue_type']}
Status: {parsed['status']}
Priority: {parsed['priority']}
Assignee: {parsed['assignee']}
Reporter: {parsed['reporter']}

Description:
{parsed['description']}

Labels: {', '.join(parsed['labels']) if parsed['labels'] else 'None'}

Recent Comments:
"""
        if parsed['comments']:
            for i, comment in enumerate(parsed['comments'][-3:]):  # Last 3 comments
                formatted += f"\n[{comment['author']} - {comment['created']}]\n{comment['body']}\n"
        else:
            formatted += "\nNo comments yet.\n"

        return formatted


def get_issue_details(ticket_key: str) -> dict:
    """
    Fetch and parse JIRA issue details
    
    Args:
        ticket_key: JIRA ticket key (e.g., "LEAR-3")
    
    Returns:
        Dictionary with parsed issue details or None if not found
    """
    try:
        client = JiraClient()
        issue_data = client.get_issue(ticket_key)
        return client.parse_issue(issue_data)
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.warning(f"Could not fetch JIRA ticket {ticket_key}: {str(e)}")
        return None


def get_jira_ticket(ticket_key):
    """Convenience function to fetch and format JIRA ticket"""
    try:
        client = JiraClient()
        issue = client.get_issue(ticket_key)
        return client.format_issue_for_llm(issue)
    except ValueError as e:
        # JIRA not configured, return ticket key as context
        return f"Ticket Key: {ticket_key}\n(Note: JIRA integration not configured. Configure JIRA credentials to fetch full ticket details.)"
    except Exception as e:
        error_msg = str(e)
        # Handle 404 errors gracefully
        if "404" in error_msg or "Not Found" in error_msg:
            return f"Ticket Key: {ticket_key}\n(Note: JIRA ticket not found in the configured instance. Using ticket key for code generation.)"
        # For other errors, still raise
        raise Exception(f"Failed to fetch JIRA ticket {ticket_key}: {error_msg}")

