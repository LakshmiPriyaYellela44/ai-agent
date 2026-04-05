"""
Node: SEARCH - Find relevant code snippets and enrich with JIRA/Confluence context.
Fetches JIRA and Confluence data on-demand (not as separate nodes).
Uses JIRA Requirement Analyzer for deep ticket analysis.
Uses system prompt to guide search strategy.

ENHANCED: Now extracts Confluence URLs from JIRA descriptions and uses 
intelligent chunking for better LLM context. JIRA tickets are analyzed 
to extract structured requirements, acceptance criteria, and technical details.
"""

import re
import json
from services.indexing_service import IndexingService
from services.jira_service import get_jira_service
from services.confluence_service import get_confluence_service
from services.db_service import get_db_service
from services.content_chunker import ContentChunker
from services.jira_requirement_analyzer import get_jira_analyzer
from workflows.prompts.prompt_manager import get_system_prompt

# Load this node's system prompt
SYSTEM_PROMPT = get_system_prompt("search")


def _parse_json_field(field):
    """Parse JSON string or return as-is if already a list."""
    if isinstance(field, str):
        try:
            return json.loads(field)
        except:
            return field
    return field if isinstance(field, list) else []


def _extract_confluence_urls_from_text(text: str) -> list:
    """Extract Confluence URLs from JIRA description or other text."""
    # Match Confluence URLs like: https://xyz.atlassian.net/wiki/spaces/KEY/pages/123456
    confluence_url_pattern = r'https://[^\s]+atlassian\.net/wiki/[^\s)]+'
    urls = re.findall(confluence_url_pattern, text)
    return urls


def _extract_page_id_from_confluence_url(url: str) -> str:
    """Extract page ID from a Confluence URL.
    
    Handles multiple Confluence URL formats:
    - Long format: https://xyz.atlassian.net/wiki/spaces/KEY/pages/123456
    - Short format: https://xyz.atlassian.net/wiki/x/AQAo
    - Returns the URL itself if it's a valid confluence URL (confluence service can resolve it)
    """
    # Try to extract numeric page ID from long format
    match = re.search(r'/pages/(\d+)', url)
    if match:
        return match.group(1)
    
    # Try to extract short ID from /x/[code] format
    match = re.search(r'/x/([A-Za-z0-9]+)', url)
    if match:
        # Return short ID - confluence service might handle it
        return match.group(1)
    
    # If it's a valid confluence link, return the whole URL
    if 'atlassian.net/wiki' in url:
        return url
    
    return None


def search_node(state: dict) -> dict:
    """
    Search indexed repositories and enrich context with JIRA/Confluence.
    
    Flow:
    1. Fetch and ANALYZE JIRA tickets (extract requirements, criteria, technical details)
    2. Extract Confluence URLs from JIRA descriptions
    3. Fetch Confluence pages (both manually mentioned + extracted from JIRA)
    4. Search code in indexed repos USING ANALYZED REQUIREMENTS
    5. Intelligently chunk content for CODE_GEN
    
    Args:
        state: Dict with user_message, ticket_ids, confluence_pages, indexed_repos
    
    Returns:
        Updated state with search_results, combined_context, and chunked_prompt
    """
    indexed_repos = state.get('indexed_repos', {})
    query = state.get('user_message', '')
    ticket_ids = state.get('ticket_ids', [])
    confluence_pages = state.get('confluence_pages', [])
    
    db_service = get_db_service()
    jira_service = get_jira_service()
    confluence_service = get_confluence_service()
    chunker = ContentChunker()
    analyzer = get_jira_analyzer()  # Initialize analyzer
    
    combined_context = {
        'jira_tickets': [],
        'jira_analyzed': [],  # NEW: analyzed ticket data
        'confluence_docs': [],
        'code_search_results': {}
    }
    
    # ========== FETCH & ANALYZE JIRA TICKETS (if mentioned) ==========
    if ticket_ids:
        print(f"[SEARCH] Fetching and analyzing {len(ticket_ids)} JIRA tickets")
        for ticket_id in ticket_ids:
            ticket = jira_service.get_ticket(ticket_id)
            if ticket:
                # NEW: Analyze ticket to extract structured requirements
                analyzed = analyzer.analyze_ticket(ticket)
                combined_context['jira_tickets'].append(ticket)
                combined_context['jira_analyzed'].append(analyzed)
                
                print(f"  [OK] {ticket_id}: {analyzed['summary']}")
                print(f"       Requirements: {len(analyzed['requirements'])}")
                print(f"       Acceptance Criteria: {len(analyzed['acceptance_criteria'])}")
                print(f"       Files to Modify: {analyzed['files_to_modify']}")
                
                # ===== EXTRACT CONFLUENCE URLs FROM ANALYZED TICKET =====
                confluence_urls = _extract_confluence_urls_from_text(analyzed['description'])
                if confluence_urls:
                    print(f"    [LINK] Found {len(confluence_urls)} Confluence URLs in JIRA ticket")
                    for confluence_url in confluence_urls:
                        if confluence_url not in confluence_pages:
                            confluence_pages.append(confluence_url)
                            print(f"      [ADDED] {confluence_url}")
    
    # ========== FETCH CONFLUENCE PAGES (if mentioned) ==========
    if confluence_pages:
        print(f"[SEARCH] Fetching {len(confluence_pages)} Confluence pages")
        for page_ref in confluence_pages:
            page = confluence_service.get_page(page_ref)
            if page:
                combined_context['confluence_docs'].append(page)
                print(f"  [OK] {page['title']}")
    
    # ========== SEARCH CODE REPOSITORIES USING REQUIREMENTS ==========
    indexing_service = IndexingService()
    
    if indexed_repos:
        print(f"[SEARCH] Searching {len(indexed_repos)} indexed repositories")
        
        # Build search queries from analyzed requirements
        search_queries = [query]  # Start with original query
        
        # Add requirement-based queries
        if combined_context['jira_analyzed']:
            analyzed_ticket = combined_context['jira_analyzed'][0]
            # Add files to search for
            for file_path in analyzed_ticket.get('files_to_modify', [])[:3]:
                search_queries.append(file_path)
            # Add key technical terms
            for tech in analyzed_ticket.get('technical_details', {}).get('technologies', [])[:3]:
                search_queries.append(tech)
        
        for repo_name in indexed_repos.keys():
            try:
                # Search with multiple queries for better coverage
                all_results = []
                seen_files = set()
                
                for search_q in search_queries:
                    try:
                        results = indexing_service.search(repo_name, search_q, limit=3)
                        for result in results:
                            file_path = result.get('file_path', '')
                            if file_path not in seen_files:
                                all_results.append(result)
                                seen_files.add(file_path)
                    except Exception as e:
                        print(f"    [WARN] Query '{search_q}' failed: {e}")
                
                combined_context['code_search_results'][repo_name] = all_results[:5]
                print(f"  [OK] Found {len(all_results[:5])} relevant files in {repo_name}")
            except Exception as e:
                print(f"  [WARN] Search in {repo_name} failed: {e}")
    
    # ========== INTELLIGENT CHUNKING FOR CODE_GEN ==========
    print(f"\n[CHUNKING] Building intelligent context with semantic chunking...")
    
    # Use analyzed requirements to build better prompt
    primary_ticket = combined_context['jira_tickets'][0] if combined_context['jira_tickets'] else None
    primary_analyzed = combined_context['jira_analyzed'][0] if combined_context['jira_analyzed'] else None
    
    chunked_prompt = chunker.build_context_for_llm(
        jira_ticket=primary_ticket,
        jira_analyzed=primary_analyzed,  # NEW: Pass analyzed data
        confluence_pages=combined_context['confluence_docs'],
        code_results=combined_context['code_search_results']
    )
    
    print(f"  [OK] Context chunked for optimal LLM consumption ({len(chunked_prompt)} chars)")
    
    # ========== BUILD SEARCH CONTEXT STRING (for display) ==========
    search_context = ""
    
    if combined_context['jira_analyzed']:
        search_context += "\n=== JIRA REQUIREMENTS (ANALYZED) ===\n"
        for analyzed in combined_context['jira_analyzed']:
            search_context += f"""
TICKET: {analyzed['ticket_id']} - {analyzed['summary']}
Type: {analyzed['type']} | Priority: {analyzed['priority']}

Requirements:
{chr(10).join(f"  • {req}" for req in analyzed['requirements'][:5])}

Acceptance Criteria:
{chr(10).join(f"  ✓ {crit}" for crit in analyzed['acceptance_criteria'][:5])}

Files to Modify:
{chr(10).join(f"  → {f}" for f in analyzed['files_to_modify'][:5])}

Technical Stack:
{', '.join(analyzed['technical_details'].get('technologies', []) + analyzed['technical_details'].get('frameworks', []))}
"""
    
    if combined_context['confluence_docs']:
        search_context += "\n=== CONFLUENCE DOCUMENTATION ===\n"
        for doc in combined_context['confluence_docs']:
            search_context += f"""
PAGE: {doc['title']} (Space: {doc['space_key']})
URL: {doc['url']}

Content:
{doc['content'][:800]}

---
"""
    
    if combined_context['code_search_results']:
        search_context += "\n=== CODE REFERENCES ===\n"
        for repo_name, results in combined_context['code_search_results'].items():
            search_context += f"\nRepository: {repo_name}\n"
            for result in results:
                search_context += f"  • {result.get('file_path', 'unknown')}\n"
    
    state.update({
        'combined_context': combined_context,
        'search_context': search_context,
        'search_results': combined_context['code_search_results'],
        'jira_tickets': combined_context['jira_tickets'],
        'jira_analyzed': combined_context['jira_analyzed'],  # NEW: expose analyzed data
        'confluence_docs': combined_context['confluence_docs'],
        'chunked_prompt': chunked_prompt,
        'node_executed': 'search'
    })
    
    print(f"[OK] Search complete - Context enriched with ANALYZED JIRA + Confluence + Code")
    print(f"  [READY] {len(search_queries)} search queries used | Chunked prompt: {len(chunked_prompt)} chars")
    
    return state
