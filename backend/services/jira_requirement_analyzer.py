"""
JIRA Requirement Analyzer - Extract structured requirements from JIRA tickets.

Parses JIRA tickets to identify:
- What needs to be done (acceptance criteria)
- Current state vs desired state
- Technical requirements
- Code references
- Dependencies
"""

import re
from typing import Dict, List, Optional


class JiraRequirementAnalyzer:
    """Analyze JIRA tickets to extract executable requirements."""
    
    def __init__(self):
        """Initialize analyzer."""
        self.requirement_keywords = {
            'must': 'required',
            'should': 'recommended',
            'shall': 'required',
            'critical': 'critical',
            'important': 'important',
            'fix': 'bug_fix',
            'add': 'feature',
            'implement': 'feature',
            'create': 'feature',
            'refactor': 'refactor',
            'improve': 'improvement',
            'optimize': 'optimization',
        }
    
    def analyze_ticket(self, ticket: Dict) -> Dict:
        """
        Analyze a JIRA ticket and extract actionable requirements.
        
        Args:
            ticket: Raw JIRA ticket data from jira_service
            
        Returns:
            Dictionary with:
            - ticket_id: str
            - summary: str
            - type: str (Bug, Feature, Task, etc)
            - priority: str
            - requirements: List[str]
            - acceptance_criteria: List[str]
            - technical_details: Dict
            - code_references: List[str]
            - files_to_modify: List[str]
        """
        ticket_id = ticket.get('key', 'UNKNOWN')
        summary = ticket.get('fields', {}).get('summary', '')
        description = ticket.get('fields', {}).get('description', {})
        
        # Handle description as both string and object
        if isinstance(description, dict):
            description_text = self._extract_text_from_adf(description)
        else:
            description_text = str(description or '')
        
        issue_type = ticket.get('fields', {}).get('issuetype', {}).get('name', 'Task')
        priority = ticket.get('fields', {}).get('priority', {}).get('name', 'Medium')
        
        # Extract requirements from description
        requirements = self._extract_requirements(description_text)
        
        # Extract acceptance criteria
        acceptance_criteria = self._extract_acceptance_criteria(description_text)
        
        # Extract technical details
        technical_details = self._extract_technical_details(description_text)
        
        # Extract code references (file paths, classes, functions)
        code_references = self._extract_code_references(description_text)
        
        # Extract files to modify
        files_to_modify = self._extract_files_to_modify(description_text)
        
        # Extract state changes (current vs desired)
        state_changes = self._extract_state_changes(description_text)
        
        return {
            'ticket_id': ticket_id,
            'summary': summary,
            'type': issue_type,
            'priority': priority,
            'description': description_text[:500],  # First 500 chars
            'requirements': requirements,
            'acceptance_criteria': acceptance_criteria,
            'technical_details': technical_details,
            'code_references': code_references,
            'files_to_modify': files_to_modify,
            'state_changes': state_changes,
            'raw_ticket': ticket  # Include raw for reference
        }
    
    def _extract_text_from_adf(self, adf_content: Dict) -> str:
        """Extract plain text from Atlassian Document Format."""
        if not isinstance(adf_content, dict):
            return str(adf_content)
        
        text_parts = []
        
        def traverse(node):
            if isinstance(node, dict):
                if 'text' in node:
                    text_parts.append(node['text'])
                if 'content' in node:
                    for child in node['content']:
                        traverse(child)
                if 'marks' in node and isinstance(node['marks'], list):
                    for mark in node['marks']:
                        if isinstance(mark, dict) and 'attrs' in mark:
                            pass  # Skip formatting marks
        
        traverse(adf_content)
        return '\n'.join(text_parts)
    
    def _extract_requirements(self, text: str) -> List[str]:
        """Extract requirements from description text."""
        requirements = []
        
        # Pattern 1: "Requirement:" or "Requirements:"
        pattern1 = r'(?:Requirement|Requirements)s?:\s*\n((?:\s*[-•*]\s*.*\n?)*)'
        matches = re.finditer(pattern1, text, re.IGNORECASE)
        for match in matches:
            items = re.findall(r'[-•*]\s*(.+)', match.group(1))
            requirements.extend(items)
        
        # Pattern 2: Lines starting with "must", "should", "shall"
        pattern2 = r'(?:must|should|shall|need to|required to)\s+(.+?)(?:\n|$)'
        matches = re.finditer(pattern2, text, re.IGNORECASE)
        for match in matches:
            requirements.append(match.group(1).strip())
        
        # Pattern 3: Action items with "fix", "add", "implement", etc
        pattern3 = r'((?:fix|add|implement|create|refactor|improve|optimize)\s+[^.\n]+[.!]?)'
        matches = re.finditer(pattern3, text, re.IGNORECASE)
        for match in matches:
            req = match.group(1).strip()
            if len(req) > 10:  # Avoid too-short matches
                requirements.append(req)
        
        return list(set(requirements))[:10]  # Deduplicate and limit
    
    def _extract_acceptance_criteria(self, text: str) -> List[str]:
        """Extract acceptance criteria from description."""
        criteria = []
        
        # Pattern 1: "Acceptance Criteria:", "Given/When/Then", "Scenario:"
        patterns = [
            r'(?:Acceptance\s*Criteria|AC)s?:\s*\n((?:\s*[-•*]\s*.*\n?)*)',
            r'(?:Given|When|Then)\s+(.+?)(?:\n|(?=[GWT]hen))',
            r'Scenario:\s*\n((?:\s*[-•*]\s*.*\n?)*)'
        ]
        
        for pattern in patterns:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                if match.lastindex == 1:
                    items = re.findall(r'[-•*]\s*(.+)', match.group(1))
                    criteria.extend(items)
                else:
                    criteria.append(match.group(1).strip())
        
        return list(set(criteria))[:8]
    
    def _extract_technical_details(self, text: str) -> Dict:
        """Extract technical specifications."""
        details = {
            'technologies': [],
            'frameworks': [],
            'databases': [],
            'apis': [],
            'constraints': []
        }
        
        # Technologies/frameworks
        common_tech = {
            'python': r'\bpython\b',
            'javascript': r'\bjavascript\b|\bjs\b',
            'typescript': r'\btypescript\b|\bts\b',
            'react': r'\breact\b',
            'fastapi': r'\bfastapi\b|\bfasapi\b',
            'django': r'\bdjango\b',
            'postgresql': r'\bpostgresql\b|\bpostgres\b',
            'mysql': r'\bmysql\b',
            'mongodb': r'\bmongodb\b',
            'redis': r'\bredis\b',
            'docker': r'\bdocker\b',
            'kubernetes': r'\bkubernetes\b|\bk8s\b',
            'git': r'\bgit\b',
            'graphql': r'\bgraphql\b',
            'rest': r'\brest\b|\brestful\b',
        }
        
        for tech, pattern in common_tech.items():
            if re.search(pattern, text, re.IGNORECASE):
                if tech in ['react', 'fastapi', 'django', 'python', 'javascript', 'typescript']:
                    details['frameworks'].append(tech)
                elif tech in ['postgresql', 'mysql', 'mongodb']:
                    details['databases'].append(tech)
                elif tech in ['graphql', 'rest']:
                    details['apis'].append(tech)
                else:
                    details['technologies'].append(tech)
        
        # Constraints (performance, security, etc)
        constraints_pattern = r'(?:constraint|require|must|performance|security|scalability|availability|latency|throughput):\s*([^.\n]+)'
        matches = re.finditer(constraints_pattern, text, re.IGNORECASE)
        for match in matches:
            details['constraints'].append(match.group(1).strip())
        
        return details
    
    def _extract_code_references(self, text: str) -> List[str]:
        """Extract file paths, class names, function names from text."""
        references = []
        
        # File paths: src/file.py, ./path/to/file.js
        file_pattern = r'(?:^|\s|["`])([./\w-]+\.(?:py|js|ts|tsx|jsx|java|cpp|go|rs|md|txt))\b'
        matches = re.finditer(file_pattern, text, re.IGNORECASE | re.MULTILINE)
        for match in matches:
            references.append(('file', match.group(1)))
        
        # Class names: `ClassName`, ClassName (PascalCase after specific keywords)
        class_pattern = r'(?:class|interface|type)\s+([A-Z][a-zA-Z0-9_]*)'
        matches = re.finditer(class_pattern, text)
        for match in matches:
            references.append(('class', match.group(1)))
        
        # Function/method names: `function_name()`, function_name(
        func_pattern = r'(?:`|:?(?:def|function|method)\s+)?([a-z_][a-z0-9_]*)\s*\('
        matches = re.finditer(func_pattern, text)
        for match in matches:
            func_name = match.group(1)
            if func_name not in ['def', 'function', 'method'] and len(func_name) > 2:
                references.append(('function', func_name))
        
        return references
    
    def _extract_files_to_modify(self, text: str) -> List[str]:
        """Extract specific files mentioned for modification."""
        files = []
        
        # Pattern: "Modify src/file.py", "Update file.js", "Edit src/component.tsx"
        pattern = r'(?:modify|update|edit|change|touch|create|delete)\s+(?:file:?\s+)?([./\w\-]+\.(?:py|js|ts|tsx|jsx|java|cpp|go|rs|md|txt|json|yaml|yml|xml))'
        matches = re.finditer(pattern, text, re.IGNORECASE)
        for match in matches:
            files.append(match.group(1).strip())
        
        # Pattern: "Files: src/file.py, src/other.ts"
        pattern2 = r'Files?:\s*([^.\n]+(?:\.(?:py|js|ts|tsx|jsx|java|cpp|go|rs|md|txt))+[^.\n]*)'
        matches = re.finditer(pattern2, text, re.IGNORECASE)
        for match in matches:
            file_list = re.findall(r'([./\w\-]+\.(?:py|js|ts|tsx|jsx|java|cpp|go|rs|md|txt))', match.group(1))
            files.extend(file_list)
        
        return list(set(files))
    
    def _extract_state_changes(self, text: str) -> Dict:
        """Extract current state vs desired state."""
        return {
            'current_state': self._extract_state('current|existing|now|today|before', text),
            'desired_state': self._extract_state('desired|target|goal|should|after|future', text),
            'issue': self._extract_issue(text)
        }
    
    def _extract_state(self, keywords: str, text: str) -> str:
        """Extract description of a particular state."""
        pattern = rf'(?:{keywords})(?:\s+state)?:?\s*\n?(.+?)(?:\n|$)'
        match = re.search(pattern, text, re.IGNORECASE)
        return match.group(1).strip() if match else ''
    
    def _extract_issue(self, text: str) -> str:
        """Extract main issue/problem statement."""
        patterns = [
            r'(?:Issue|Problem|Bug):\s*(.+?)(?:\n|$)',
            r'(?:The problem|Currently|Issue is|Bug:)\s+(.+?)(?:\n|$)'
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1).strip()
        
        return ''
    
    def create_focused_prompt(self, analyzed: Dict, code_chunks: List[str] = None) -> str:
        """
        Create a focused LLM prompt from analyzed requirements and code chunks.
        
        Args:
            analyzed: Output from analyze_ticket()
            code_chunks: Relevant code chunks from search
            
        Returns:
            Formatted prompt for LLM
        """
        prompt = f"""# JIRA Ticket: {analyzed['ticket_id']}

## Summary
{analyzed['summary']}

## Type: {analyzed['type']} | Priority: {analyzed['priority']}

## Requirements
{self._format_list(analyzed['requirements'])}

## Acceptance Criteria
{self._format_list(analyzed['acceptance_criteria'])}

## Technical Details
{self._format_dict(analyzed['technical_details'])}

## State Changes
- **Current State**: {analyzed['state_changes'].get('current_state', 'Not specified')}
- **Desired State**: {analyzed['state_changes'].get('desired_state', 'Not specified')}
- **Main Issue**: {analyzed['state_changes'].get('issue', '')}

## Files to Modify
{self._format_list(analyzed['files_to_modify'])}

## Code References
{self._format_list([f"{ref[0]}: {ref[1]}" for ref in analyzed['code_references']])}
"""
        
        if code_chunks:
            prompt += f"\n## Relevant Code Chunks\n"
            for i, chunk in enumerate(code_chunks[:3], 1):  # Limit to 3 chunks
                prompt += f"\n### Chunk {i}\n```\n{chunk}\n```\n"
        
        prompt += "\n## Task\nGenerate production-ready code changes that satisfy ALL requirements and acceptance criteria."
        
        return prompt
    
    @staticmethod
    def _format_list(items: List) -> str:
        """Format list items for markdown."""
        if not items:
            return "- None specified"
        return '\n'.join(f"- {item}" for item in items)
    
    @staticmethod
    def _format_dict(data: Dict) -> str:
        """Format dictionary for markdown."""
        lines = []
        for key, value in data.items():
            if isinstance(value, list) and value:
                lines.append(f"- **{key.replace('_', ' ').title()}**: {', '.join(value)}")
            elif isinstance(value, str) and value:
                lines.append(f"- **{key.replace('_', ' ').title()}**: {value}")
        return '\n'.join(lines) if lines else "- Not specified"


def get_jira_analyzer() -> JiraRequirementAnalyzer:
    """Singleton instance of JIRA analyzer."""
    return JiraRequirementAnalyzer()
