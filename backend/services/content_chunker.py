"""
Content Chunker Service - Intelligent semantic chunking for LLM context.

Problem: JIRA + Confluence + code = large context
Solution: Chunk by semantic meaning, not by token count alone
This reduces context bloat and improves LLM code generation quality.
"""

import re
from typing import List, Dict, Optional
from dataclasses import dataclass


@dataclass
class Chunk:
    """A semantic chunk of content with metadata."""
    content: str
    source: str  # "jira_description", "jira_requirements", "confluence_section", "code_file"
    source_id: str  # ticket_id, page_id, file_path
    priority: int  # 1=highest (most relevant to code generation)
    token_estimate: int  # rough estimate for context window management


class ContentChunker:
    """
    Chunk JIRA/Confluence/Code strategically for LLM code generation.
    
    Strategy:
    - Extract actionable requirements from JIRA
    - Prioritize Confluence architecture/docs over generic content
    - Keep code snippets relevant (only files mentioned in JIRA)
    - Estimate tokens to prevent context overflow
    """
    
    def __init__(self, max_total_tokens: int = 6000):
        """
        Args:
            max_total_tokens: Maximum tokens to include in final context (for Claude/GPT-4)
        """
        self.max_total_tokens = max_total_tokens
    
    def _estimate_tokens(self, text: str) -> int:
        """Rough token estimate: ~4 chars = 1 token."""
        return len(text) // 4
    
    def _chunk_analyzed_jira(self, analyzed: Dict) -> List[Chunk]:
        """
        NEW: Chunk analyzed JIRA ticket (structured data from JiraRequirementAnalyzer).
        
        This produces higher-quality chunks because requirements are already extracted.
        
        Returns chunks ordered by relevance to code generation.
        """
        chunks: List[Chunk] = []
        ticket_id = analyzed.get('ticket_id', 'unknown')
        
        # ===== CHUNK 1: Ticket Summary & Intent (HIGHEST PRIORITY) =====
        summary = analyzed.get('summary', '')
        issue = analyzed.get('state_changes', {}).get('issue', '')
        intent_text = f"TICKET: {ticket_id}\nTYPE: {analyzed.get('type', 'Task')} | PRIORITY: {analyzed.get('priority', 'Medium')}\n\n{summary}"
        if issue:
            intent_text += f"\n\nPROBLEM: {issue}"
        
        chunks.append(Chunk(
            content=intent_text,
            source="jira_intent",
            source_id=ticket_id,
            priority=1,  # HIGHEST
            token_estimate=self._estimate_tokens(intent_text)
        ))
        
        # ===== CHUNK 2: Requirements (HIGH PRIORITY) =====
        requirements = analyzed.get('requirements', [])
        if requirements:
            req_text = "REQUIREMENTS:\n" + "\n".join(f"  ✓ {r}" for r in requirements)
            chunks.append(Chunk(
                content=req_text,
                source="jira_requirements",
                source_id=ticket_id,
                priority=1,
                token_estimate=self._estimate_tokens(req_text)
            ))
        
        # ===== CHUNK 3: Acceptance Criteria (HIGH PRIORITY) =====
        acceptance = analyzed.get('acceptance_criteria', [])
        if acceptance:
            ac_text = "ACCEPTANCE CRITERIA:\n" + "\n".join(f"  ☑ {ac}" for ac in acceptance)
            chunks.append(Chunk(
                content=ac_text,
                source="jira_acceptance",
                source_id=ticket_id,
                priority=2,
                token_estimate=self._estimate_tokens(ac_text)
            ))
        
        # ===== CHUNK 4: Files to Modify =====
        files = analyzed.get('files_to_modify', [])
        if files:
            files_text = "FILES TO MODIFY:\n" + "\n".join(f"  → {f}" for f in files)
            chunks.append(Chunk(
                content=files_text,
                source="jira_files",
                source_id=ticket_id,
                priority=2,
                token_estimate=self._estimate_tokens(files_text)
            ))
        
        # ===== CHUNK 5: Technical Details =====
        tech = analyzed.get('technical_details', {})
        if any(tech.values()):
            tech_text = "TECHNICAL REQUIREMENTS:\n"
            if tech.get('frameworks'):
                tech_text += f"  Frameworks: {', '.join(tech['frameworks'])}\n"
            if tech.get('databases'):
                tech_text += f"  Databases: {', '.join(tech['databases'])}\n"
            if tech.get('technologies'):
                tech_text += f"  Technologies: {', '.join(tech['technologies'])}\n"
            if tech.get('apis'):
                tech_text += f"  APIs: {', '.join(tech['apis'])}\n"
            
            chunks.append(Chunk(
                content=tech_text,
                source="jira_tech",
                source_id=ticket_id,
                priority=3,
                token_estimate=self._estimate_tokens(tech_text)
            ))
        
        # ===== CHUNK 6: State Changes (for context) =====
        state = analyzed.get('state_changes', {})
        if state.get('current_state') or state.get('desired_state'):
            state_text = "STATE TRANSFORMATION:\n"
            if state.get('current_state'):
                state_text += f"  FROM: {state['current_state']}\n"
            if state.get('desired_state'):
                state_text += f"  TO: {state['desired_state']}\n"
            
            chunks.append(Chunk(
                content=state_text,
                source="jira_state",
                source_id=ticket_id,
                priority=4,
                token_estimate=self._estimate_tokens(state_text)
            ))
        
        # ===== CHUNK 7: Code References =====
        code_refs = analyzed.get('code_references', [])
        if code_refs:
            refs_text = "CODE REFERENCES:\n" + "\n".join(f"  • {ref[0]}: {ref[1]}" for ref in code_refs[:10])
            chunks.append(Chunk(
                content=refs_text,
                source="jira_refs",
                source_id=ticket_id,
                priority=5,
                token_estimate=self._estimate_tokens(refs_text)
            ))
        
        return chunks
        """
        Break down a JIRA ticket into semantic chunks.
        
        Returns chunks ordered by relevance to code generation.
        """
        chunks: List[Chunk] = []
        ticket_id = ticket.get('ticket_id', 'unknown')
        
        # ===== CHUNK 1: Requirements (HIGHEST PRIORITY) =====
        requirements = ticket.get('requirements', [])
        if requirements:
            req_text = "REQUIREMENTS:\n" + "\n".join(f"  • {r}" for r in requirements)
            chunks.append(Chunk(
                content=req_text,
                source="jira_requirements",
                source_id=ticket_id,
                priority=1,  # HIGHEST - directly tells what to code
                token_estimate=self._estimate_tokens(req_text)
            ))
        
        # ===== CHUNK 2: Files to Modify =====
        files_mentioned = ticket.get('files_mentioned', [])
        if files_mentioned:
            files_text = "FILES TO MODIFY:\n" + "\n".join(f"  • {f}" for f in files_mentioned)
            chunks.append(Chunk(
                content=files_text,
                source="jira_files",
                source_id=ticket_id,
                priority=2,
                token_estimate=self._estimate_tokens(files_text)
            ))
        
        # ===== CHUNK 3: Ticket Description/Details =====
        description = ticket.get('description', '') or ''  # Ensure never None
        if description:
            # Extract confluence URLs from description
            confluence_urls = self._extract_urls(description, url_type='confluence')
            if confluence_urls:
                desc_with_urls = f"{description}\n\nRELATED CONFLUENCE PAGES:\n" + "\n".join(confluence_urls)
            else:
                desc_with_urls = description
            
            chunks.append(Chunk(
                content=desc_with_urls[:1000],  # Limit to first 1000 chars
                source="jira_description",
                source_id=ticket_id,
                priority=3,
                token_estimate=self._estimate_tokens(desc_with_urls[:1000])
            ))
        
        # ===== CHUNK 4: Acceptance Criteria =====
        if ticket.get('acceptance_criteria'):
            ac_text = "ACCEPTANCE CRITERIA:\n" + ticket.get('acceptance_criteria', '')
            chunks.append(Chunk(
                content=ac_text,
                source="jira_acceptance_criteria",
                source_id=ticket_id,
                priority=4,
                token_estimate=self._estimate_tokens(ac_text)
            ))
        
        return chunks
    
    def chunk_confluence_page(self, page: Dict, max_length: int = 2000) -> List[Chunk]:
        """
        Break down a Confluence page into semantic chunks.
        
        Strategy: Extract sections, headings, code blocks
        """
        chunks: List[Chunk] = []
        page_id = page.get('page_id', 'unknown')
        page_title = page.get('title', '')
        
        content = page.get('content', '') or ''  # Ensure never None
        
        if not content:
            # Page has no content, return empty chunks
            return chunks
        code_blocks = self._extract_code_blocks(content)
        for i, block in enumerate(code_blocks):
            chunks.append(Chunk(
                content=f"CODE EXAMPLE from {page_title}:\n```\n{block}\n```",
                source="confluence_code",
                source_id=f"{page_id}#code_{i}",
                priority=2,  # High - directly useful
                token_estimate=self._estimate_tokens(block)
            ))
        
        # Extract sections (headings + content)
        sections = self._extract_sections(content)
        for section in sections[:3]:  # Limit to 3 main sections
            chunks.append(Chunk(
                content=section,
                source="confluence_section",
                source_id=page_id,
                priority=5,  # Medium
                token_estimate=self._estimate_tokens(section)
            ))
        
        # Full content summary (lowest priority)
        summary = content[:max_length]
        if summary != content:
            summary += "\n... [truncated]"
        
        chunks.append(Chunk(
            content=f"CONFLUENCE PAGE: {page_title}\n\n{summary}",
            source="confluence_full",
            source_id=page_id,
            priority=6,
            token_estimate=self._estimate_tokens(summary)
        ))
        
        return chunks
    
    def chunk_code_results(self, code_results: Dict) -> List[Chunk]:
        """
        Chunk code search results, keeping only most relevant snippets.
        """
        chunks: List[Chunk] = []
        
        for repo_name, results in code_results.items():
            for result in results[:3]:  # Limit to 3 files per repo
                file_path = result.get('file', '')
                content = result.get('content', '')[:800]  # Limit content
                
                chunks.append(Chunk(
                    content=f"FILE: {file_path}\n```\n{content}\n```",
                    source="code_file",
                    source_id=f"{repo_name}/{file_path}",
                    priority=7,
                    token_estimate=self._estimate_tokens(content)
                ))
        
        return chunks
    
    def build_context_for_llm(
        self,
        jira_ticket: Optional[Dict] = None,
        jira_analyzed: Optional[Dict] = None,  # NEW: analyzed ticket data
        confluence_pages: Optional[List[Dict]] = None,
        code_results: Optional[Dict] = None
    ) -> str:
        """
        Intelligently combine all content into a prompted context string.
        
        Args:
            jira_ticket: Raw JIRA ticket data
            jira_analyzed: NEW - Analyzed JIRA data with structured requirements
            confluence_pages: List of Confluence pages
            code_results: Code search results
        
        Returns formatted prompt that guides LLM to:
        1. Read requirements (from analyzed ticket)
        2. Reference Confluence docs
        3. Modify specific files
        4. Generate code that solves ticket
        
        Respects max_total_tokens limit by prioritizing chunks.
        """
        all_chunks: List[Chunk] = []
        
        # NEW: If analyzed ticket is available, use it (more structured)
        if jira_analyzed:
            all_chunks.extend(self._chunk_analyzed_jira(jira_analyzed))
        elif jira_ticket:
            # Fallback to raw ticket
            all_chunks.extend(self.chunk_jira_ticket(jira_ticket))
        
        if confluence_pages:
            for page in confluence_pages:
                all_chunks.extend(self.chunk_confluence_page(page))
        
        if code_results:
            all_chunks.extend(self.chunk_code_results(code_results))
        
        # Sort by priority (lower number = higher priority)
        all_chunks.sort(key=lambda c: (c.priority, -c.token_estimate))
        
        # Build context within token limit
        context_parts = []
        current_tokens = 0
        
        for chunk in all_chunks:
            if current_tokens + chunk.token_estimate <= self.max_total_tokens:
                context_parts.append(chunk.content)
                current_tokens += chunk.token_estimate
        
        # Build final prompt
        prompt = """CONTEXT FOR CODE GENERATION:

""" + "\n\n".join(context_parts) + """

---

Now generate the code files needed to solve these requirements.
Use ONLY the format specified in the system prompt (#### file paths with code blocks).
NO text, NO explanations, NO narrative."""
        
        return prompt
    
    def _extract_urls(self, text: str, url_type: str = 'confluence') -> List[str]:
        """Extract URLs from text."""
        if not text:
            return []
        # Basic URL extraction
        url_pattern = r'https?://[^\s\)]+'
        urls = re.findall(url_pattern, text)
        
        if url_type == 'confluence':
            urls = [u for u in urls if 'atlassian.net/wiki' in u]
        
        return urls
    
    def _extract_code_blocks(self, text: str) -> List[str]:
        """Extract code blocks from Confluence/Markdown content."""
        if not text:
            return []
        # Match ```code``` blocks
        pattern = r'```(?:\w+)?\n(.*?)\n```'
        blocks = re.findall(pattern, text, re.DOTALL)
        return blocks if blocks else []
    
    def _extract_sections(self, text: str) -> List[str]:
        """Extract H2/H3 sections from content."""
        if not text:
            return []
        sections = []
        
        # Split by headings (## Heading)
        heading_pattern = r'(#{2,3}\s+[^\n]+\n[\s\S]*?)(?=#{2,3}\s+|$)'
        matches = re.findall(heading_pattern, text)
        
        for match in matches[:3]:  # Limit to first 3 sections
            if len(match) > 100:  # Only if substantial
                sections.append(match[:1000])
        
        return sections if sections else [text[:1500]] if text else []
