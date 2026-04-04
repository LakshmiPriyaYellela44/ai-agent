"""
Ultra-robust JSON parser for LLM responses with aggressive error recovery.
Handles severely malformed JSON from LLM outputs.
"""

import json
import re
import logging

logger = logging.getLogger(__name__)


def extract_json_block(response_text):
    """
    Extract JSON from LLM response, handling markdown code blocks.
    
    Tries multiple extraction strategies:
    1. Extract from ```json ... ``` blocks
    2. Extract raw JSON object {...}
    3. Extract raw JSON array [...]
    
    Returns: (json_str, source) or (None, None)
    """
    
    if not response_text:
        return None, None
    
    # Strategy 1: Extract from ```json ... ``` blocks
    match = re.search(r'```json\s*([\s\S]*?)\s*```', response_text)
    if match:
        json_str = match.group(1).strip()
        logger.debug("✅ Found JSON in ```json``` block")
        return json_str, "markdown"
    
    # Strategy 2: Try to find standalone JSON object
    match = re.search(r'\{\s*"(analysis|patch|new_files)"\s*:', response_text)
    if match:
        # Find balanced braces starting from this point
        start = match.start()
        depth = 0
        end = start
        
        for i in range(start, len(response_text)):
            if response_text[i] == '{':
                depth += 1
            elif response_text[i] == '}':
                depth -= 1
                if depth == 0:
                    end = i + 1
                    break
        
        if end > start:
            json_str = response_text[start:end].strip()
            logger.debug("✅ Found standalone JSON object")
            return json_str, "object"
    
    # Strategy 3: Try to find JSON array [...]
    match = re.search(r'\[\s*\{', response_text)
    if match:
        start = match.start()
        depth = 0
        end = start
        
        for i in range(start, len(response_text)):
            if response_text[i] in '[{':
                depth += 1
            elif response_text[i] in ']}':
                depth -= 1
                if depth == 0:
                    end = i + 1
                    break
        
        if end > start:
            json_str = response_text[start:end].strip()
            logger.debug("✅ Found JSON array")
            return json_str, "array"
    
    logger.warning("⚠️  Could not extract JSON from any known format")
    return None, None


def aggressive_json_repair(json_str):
    """
    Aggressively repair malformed JSON with multiple strategies.
    This is for VERY broken JSON that normal repair can't fix.
    """
    
    if not json_str:
        return json_str
    
    original = json_str
    
    # Strategy 0: Escape newlines INSIDE string values, but preserve structure
    # This is CRITICAL - we need to convert actual newlines to \n within JSON strings
    def escape_newlines_in_json_strings(text):
        """Escape newlines in JSON string values without breaking JSON structure"""
        result = []
        in_string = False
        escape_next = False
        i = 0
        
        while i < len(text):
            char = text[i]
            
            # Track if we're inside a quoted string
            if char == '"' and not escape_next:
                in_string = not in_string
                result.append(char)
            # If inside string and we hit a newline, convert to \n
            elif in_string and char == '\n' and not escape_next:
                result.append('\\n')
            # If inside string and we hit a tab, convert to \t
            elif in_string and char == '\t' and not escape_next:
                result.append('\\t')
            else:
                result.append(char)
            
            # Track escape character
            escape_next = (char == '\\' and not escape_next)
            i += 1
        
        return ''.join(result)
    
    json_str = escape_newlines_in_json_strings(json_str)
    
    # Strategy 1: Remove trailing commas before ] or }
    json_str = re.sub(r',(\s*[}\]])', r'\1', json_str)
    
    # Strategy 2: Fix line breaks in JSON structure (NOT in content)
    # Only collapse spacing, don't remove structure
    # This removes excessive whitespace but preserves escaped newlines
    json_str = re.sub(r':\s+', ': ', json_str)  # Normalize spacing after colons
    json_str = re.sub(r',\s+', ', ', json_str)  # Normalize spacing after commas
    
    # Strategy 3: Remove comments (// or #) only outside strings
    json_str = re.sub(r'//.*?(?=[,}\]\n])', '', json_str)
    json_str = re.sub(r'#.*?(?=[,}\]\n])', '', json_str)
    
    # Strategy 4: Fix single quotes to double quotes in values
    # Only outside of already-quoted strings
    json_str = re.sub(r":\s*'([^']*)'", r': "\1"', json_str)
    
    # Strategy 5: Remove any control characters except whitespace 
    # (but not within strings - let JSON parser handle escaped sequences)
    new_result = []
    in_string = False
    escape = False
    for char in json_str:
        if char == '"' and not escape:
            in_string = not in_string
        if in_string or ord(char) >= 32 or char in '\n\r\t':
            new_result.append(char)
        escape = (char == '\\' and not escape)
    json_str = ''.join(new_result)
    
    # Strategy 6: Collapse multiple spaces
    json_str = re.sub(r' {2,}', ' ', json_str)
    
    if json_str != original:
        logger.debug(f"   🔧 Applied aggressive JSON repairs")
    
    return json_str


def extract_fields_manually(response_text):
    """
    Last resort: Manually extract fields from text if JSON parsing fails.
    
    Looks for patterns like:
    - "patch": "..."
    - "new_files": [...]
    
    Returns dict or None
    """
    logger.debug("   🆘 Attempting manual field extraction from raw text...")
    
    result = {
        "patch": "",
        "new_files": [],
        "analysis": ""
    }
    
    # Strategy 1: Extract code blocks wrapped in ```python ... ```
    code_blocks = re.findall(r'```(?:python|javascript|typescript|java|cpp|go)?\s*([\s\S]*?)```', response_text)
    
    if code_blocks:
        # Try to parse blocks as files
        for i, block in enumerate(code_blocks):
            # Try to determine file name from context
            # Look for patterns like "File: app/main.py" or "# app/main.py"
            file_name_match = re.search(r'(?:File|file|PATH|path):\s*([^\n\s]+)', response_text[:response_text.find(block)])
            
            if file_name_match:
                file_path = file_name_match.group(1)
                result["new_files"].append({
                    "path": file_path,
                    "content": block.strip()
                })
                logger.debug(f"   ✓ Extracted code block as file: {file_path}")
        
        if result["new_files"]:
            return result
    
    # Strategy 2: Try to extract analysis text
    analysis_patterns = [
        r'"analysis"\s*:\s*"([^"]+)"',
        r'Analysis:\s*(.+?)(?=\n(?:patch|new_files|$))',
        r'Analysis:\s*(.+?)$'
    ]
    
    for pattern in analysis_patterns:
        match = re.search(pattern, response_text, re.IGNORECASE | re.DOTALL)
        if match:
            result["analysis"] = match.group(1).strip()
            logger.debug(f"   ✓ Extracted analysis: {result['analysis'][:50]}...")
            break
    
    if result["new_files"] or result["analysis"]:
        logger.info(f"   ✅ Manual extraction succeeded: {len(result['new_files'])} files, analysis text")
        return result
    
    return None


def parse_llm_json(response_text, strict=False):
    """
    Parse JSON from LLM response with ULTRA-ROBUST recovery.
    
    Args:
        response_text: Raw LLM response text
        strict: If True, don't attempt repairs or fallback extraction
    
    Returns:
        Dict with keys: patch, new_files, analysis (optional)
        or None if parsing fails
    """
    
    if not response_text:
        logger.error("❌ Empty response text")
        return None
    
    # Try to extract JSON
    json_str, source = extract_json_block(response_text)
    
    if not json_str:
        logger.debug(f"   Raw response preview: {response_text[:300]}")
        if not strict:
            # Try manual extraction as fallback
            return extract_fields_manually(response_text)
        return None
    
    # Try direct parsing first
    try:
        parsed = json.loads(json_str)
        logger.info(f"   ✅ Successfully parsed JSON from {source}")
        return parsed
    except json.JSONDecodeError as e:
        logger.debug(f"   ❌ Direct parse failed at {e.msg}: line {e.lineno} column {e.colno}")
        logger.debug(f"      Error context: {e.doc[max(0, e.pos-50):e.pos+50]}")
        
        if strict:
            return None
        
        # Try aggressive repair
        logger.debug(f"   🔧 Attempting aggressive JSON repair...")
        repaired_json = aggressive_json_repair(json_str)
        
        try:
            parsed = json.loads(repaired_json)
            logger.info(f"   ✅ Successfully parsed repaired JSON")
            return parsed
        except json.JSONDecodeError as e2:
            logger.warning(f"   ❌ Repair attempt failed at {e2.msg}: line {e2.lineno} column {e2.colno}")
            logger.debug(f"      Repaired JSON: {repaired_json[:200]}...")
            
            # Last resort: manual extraction
            logger.debug(f"   🆘 Attempting manual field extraction from original...")
            result = extract_fields_manually(response_text)
            if result:
                return result
            
            return None


def validate_parsed_json(parsed):
    """
    Validate that parsed JSON has required fields.
    
    Returns:
        (patch, new_files, analysis) tuple if valid
        or (None, None, None) if invalid
    """
    
    if not isinstance(parsed, dict):
        logger.error(f"❌ Parsed JSON is not a dict: {type(parsed)}")
        return None, None, None
    
    patch = parsed.get("patch", "")
    new_files = parsed.get("new_files", [])
    analysis = parsed.get("analysis", "")
    
    # Validate types
    if not isinstance(patch, str):
        logger.warning(f"⚠️  'patch' is not a string: {type(patch)}")
        patch = str(patch) if patch else ""
    
    if not isinstance(new_files, list):
        logger.warning(f"⚠️  'new_files' is not a list: {type(new_files)}")
        new_files = []
    
    if not isinstance(analysis, str):
        analysis = str(analysis) if analysis else ""
    
    # Validate new_files structure
    valid_files = []
    for idx, f in enumerate(new_files):
        if not isinstance(f, dict):
            logger.warning(f"   ⚠️  File {idx} is not a dict")
            continue
        
        path = f.get("path", "").strip()
        content = f.get("content", "").strip()
        
        if not path:
            logger.warning(f"   ⚠️  File {idx}: Missing path")
            continue
        
        if not content:
            logger.warning(f"   ⚠️  File {idx} ({path}): Empty content")
            continue
        
        valid_files.append({"path": path, "content": content})
    
    return patch, valid_files, analysis
