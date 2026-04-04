import os
import re
import json
import logging

logger = logging.getLogger(__name__)


def parse_llm_response(response):
    """
    Parse LLM response to extract patches and new files.
    
    Expected format:
    ```json
    {
        "patch": "diff content...",
        "new_files": [
            {
                "path": "src/new_feature.py",
                "content": "file content..."
            }
        ]
    }
    ```
    """
    try:
        # Try to extract JSON from response (handle markdown code blocks)
        json_match = re.search(r'```json\s*([\s\S]*?)\s*```', response)
        if json_match:
            data = json.loads(json_match.group(1))
            logger.info(f"✅ Parsed JSON from markdown: {len(data.get('new_files', []))} files")
            return data
        
        # Try raw JSON extraction
        json_match = re.search(r'\{[\s\S]*\}', response)
        if json_match:
            data = json.loads(json_match.group())
            logger.info(f"✅ Parsed raw JSON: {len(data.get('new_files', []))} files")
            return data
    except json.JSONDecodeError as e:
        logger.warning(f"⚠️  JSON parsing failed: {str(e)}")
    except Exception as e:
        logger.warning(f"⚠️  Unexpected error during parsing: {str(e)}")
    
    # Fallback: treat entire response as patch
    logger.warning(f"⚠️  Could not parse JSON, treating response as patch")
    logger.debug(f"   Response preview: {response[:200]}...")
    return {
        "patch": response,
        "new_files": []
    }


def create_new_files(repo_path, new_files):
    """
    Create new files in the repository.
    
    Args:
        repo_path: Path to repository
        new_files: List of dicts with 'path' and 'content'
    
    Returns:
        List of created file paths
    """
    created_files = []
    
    if not new_files:
        return created_files
    
    for idx, file_info in enumerate(new_files):
        file_path = file_info.get("path", "")
        content = file_info.get("content", "")
        
        if not file_path:
            logger.warning(f"⚠️  File {idx}: Missing path, skipping")
            continue
        
        if not content or content.strip() == "":
            logger.warning(f"⚠️  File {idx}: {file_path} has empty content, skipping")
            continue
        
        full_path = os.path.join(repo_path, file_path)
        
        try:
            # Create directories if they don't exist
            os.makedirs(os.path.dirname(full_path), exist_ok=True)
            
            # Unescape JSON-encoded content (convert \n to actual newlines, etc.)
            # In Python 3, we need to encode to bytes first, then decode with unicode_escape
            try:
                # Try ASCII encoding first (fastest for pure ASCII)
                unescaped_content = content.encode('utf-8').decode('unicode_escape')
            except (UnicodeDecodeError, UnicodeEncodeError):
                # Fall back to raw content if escape decoding fails
                logger.warning(f"   ⚠️  Could not decode escapes for {file_path}, using raw content")
                unescaped_content = content
            
            # Write file with actual content
            with open(full_path, "w", encoding="utf-8") as f:
                f.write(unescaped_content)
            
            logger.info(f"   ✅ Created: {file_path} ({len(unescaped_content)} chars)")
            created_files.append(full_path)
            
        except Exception as e:
            logger.error(f"   ❌ Failed to create {file_path}: {str(e)}")
            continue
    
    return created_files


def format_files_for_llm():
    """
    Generate instructions for LLM to return both patch and new files.
    
    CRITICAL: This prompt is specifically designed to prevent JSON parsing errors.
    """
    return r"""
=== CRITICAL: JSON OUTPUT FORMAT ===

You MUST return a valid JSON response in the EXACT format below.
Wrap your response in <response_format> tags as shown.

IMPORTANT RULES FOR JSON:
1. ALL string values MUST use double quotes only (no single quotes)
2. ALL newlines, tabs, and special characters MUST be properly escaped:
   - Newlines: \n (NOT actual line breaks)
   - Tabs: \t
   - Backslashes: \\
   - Quotes: \"
   - Carriage return: \r
3. NO unescaped newlines or tabs INSIDE any string value
4. NO trailing commas before ] or }
5. Use raw string literals (r"...") or escape backslashes

<response_format>
```json
{
    "analysis": "Brief description of what is being generated",
    "patch": "Optional: git unified diff format (or empty string \"\" if no modifications)",
    "new_files": [
        {
            "path": "relative/path/to/file.py",
            "content": "Complete file content with all imports and code. Example: \"import os\\nimport sys\\n\\ndef main():\\n    pass\\n\""
        }
    ]
}
```
</response_format>

EXAMPLES:

Example 1 - Creating a single file:
```json
{
    "analysis": "Creating main entry point with Flask API",
    "patch": "",
    "new_files": [
        {
            "path": "app/main.py",
            "content": "from flask import Flask\\n\\napp = Flask(__name__)\\n\\n@app.route('/health')\\ndef health():\\n    return {'status': 'ok'}\\n\\nif __name__ == '__main__':\\n    app.run()"
        }
    ]
}
```

Example 2 - Creating multiple files:
```json
{
    "analysis": "Setting up project structure with config and utils",
    "patch": "",
    "new_files": [
        {
            "path": "config.py",
            "content": "import os\\nfrom dotenv import load_dotenv\\n\\nload_dotenv()\\n\\nDEBUG = os.getenv('DEBUG', 'False') == 'True'\\nDATABASE_URL = os.getenv('DATABASE_URL')"
        },
        {
            "path": "utils.py",
            "content": "def format_response(data, status):\\n    return {\\n        'data': data,\\n        'status': status\\n    }"
        }
    ]
}
```

Example 3 - No changes needed:
```json
{
    "analysis": "This is a planning ticket with no code changes needed",
    "patch": "",
    "new_files": []
}
```

VERIFY YOUR OUTPUT:
Before returning, make sure:
✓ All content strings use \\n for newlines (not actual line breaks)
✓ All special chars are escaped
✓ No trailing commas
✓ Valid JSON structure (use a JSON validator mentally)
✓ File paths are relative to repository root
✓ Content is complete and runnable
"""
