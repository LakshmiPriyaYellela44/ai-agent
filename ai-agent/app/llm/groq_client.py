from openai import OpenAI
import json
import logging
from app.core.config import settings
from app.services.file_handler import format_files_for_llm
from app.llm.json_parser import parse_llm_json, validate_parsed_json

logger = logging.getLogger(__name__)

# Initialize OpenAI client with API key
client = OpenAI(api_key=settings.openai_api_key)


def generate(ticket, context):
    """
    Generate code patches and new files using LLM.
    
    Args:
        ticket: Full JIRA ticket prompt with requirements
        context: Code context from repository
    
    Returns:
        (patch, new_files): Tuple of patch string and list of new files
    """
    
    prompt = f"""{ticket}

{format_files_for_llm()}"""

    logger.info("🤖 Calling LLM for code generation...")
    logger.debug(f"   📄 Context chunks: {len(context.split('---')) if context else 0}")
    logger.debug(f"   📝 Prompt length: {len(prompt)} chars")
    
    # Use GPT-4 Turbo for better instruction following and code generation
    try:
        res = client.chat.completions.create(
            model="gpt-4-turbo",
            messages=[
                {
                    "role": "system",
                    "content": """You are an expert code generator that creates production-ready code.
CRITICAL: You MUST return ONLY valid JSON in the exact format specified, wrapped in ```json ... ``` code blocks.
Generate complete, working code - not placeholders or pseudo-code.
Ensure all string values in JSON are properly escaped (no unescaped newlines inside strings)."""
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.7,
            max_tokens=4000,
            top_p=0.95
        )
    except Exception as e:
        logger.warning(f"   ⚠️  GPT-4 not available, falling back to gpt-3.5-turbo: {str(e)}")
        res = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {
                    "role": "system",
                    "content": """You are an expert code generator.
CRITICAL: Return ONLY valid JSON in ```json ... ``` format.
Ensure all strings are properly escaped."""
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.7,
            max_tokens=4000
        )

    response_text = res.choices[0].message.content.strip()
    
    # Validate response is not empty
    if not response_text:
        logger.error(f"   ❌ LLM returned completely empty response")
        logger.warning(f"   ⚠️  Returning empty defaults")
        return "", []
    
    logger.info(f"   📊 LLM Response received ({len(response_text)} chars)")
    
    # Debug: Show response structure
    if "```json" in response_text:
        logger.debug(f"   ✓ Response contains ```json block")
    if "{" in response_text:
        logger.debug(f"   ✓ Response contains JSON object")
    
    if len(response_text) < 1000:
        logger.debug(f"      Full response: {response_text}")
    else:
        logger.debug(f"      Start: {response_text[:300]}...")
        # Try to find the JSON block
        json_start = response_text.find("```json")
        if json_start >= 0:
            json_content = response_text[json_start:min(json_start+500, len(response_text))]
            logger.debug(f"      JSON area: {json_content}...")
        logger.debug(f"      End: ...{response_text[-200:]}")
    
    # Use robust JSON parser - this handles all recovery attempts
    logger.debug(f"   🔍 Attempting to parse as JSON...")
    parsed = parse_llm_json(response_text, strict=False)
    
    if not parsed:
        logger.error(f"   ❌ Could not parse LLM response as JSON after all recovery attempts")
        logger.warning(f"   ⚠️  Returning empty defaults")
        # Save response for debugging
        logger.debug(f"   💾 Raw response saved in logs above for analysis")
        return "", []
    
    # Validate and extract fields
    patch, files, analysis = validate_parsed_json(parsed)
    
    if analysis:
        logger.info(f"   📋 Code generation plan: {analysis[:100]}...")
    
    if patch:
        logger.info(f"   ✅ Patch: {len(patch)} chars")
    
    if files:
        logger.info(f"   ✅ Files: {len(files)} new files")
        for f in files:
            fpath = f.get("path", "unknown")
            fsize = len(f.get("content", ""))
            logger.info(f"      📄 {fpath} ({fsize} chars)")
    
    if not patch and not files:
        logger.warning(f"   ⚠️  Generated neither patches nor files")
    
    return patch if patch else "", files if files else []


def generate_answer(prompt: str) -> str:
    """
    Generate a text answer for Q&A or general queries.
    Unlike generate(), this returns plain text, not JSON.
    
    Args:
        prompt: The prompt/question for the LLM
    
    Returns:
        Text answer from the LLM
    """
    logger.info("🤖 Calling LLM for answer generation...")
    logger.debug(f"   📝 Prompt length: {len(prompt)} chars")
    
    try:
        res = client.chat.completions.create(
            model="gpt-4-turbo",
            messages=[
                {
                    "role": "system",
                    "content": """You are a helpful knowledge assistant for software development teams.
You answer questions about code repositories, JIRA tickets, and development practices.
Provide clear, concise, and accurate answers based on the context provided.
Format your response with clear structure and examples where applicable."""
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.7,
            max_tokens=2000,
            top_p=0.95
        )
    except Exception as e:
        logger.warning(f"   ⚠️  GPT-4 not available, falling back to gpt-3.5-turbo: {str(e)}")
        res = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {
                    "role": "system",
                    "content": """You are a helpful knowledge assistant for software development teams.
Answer questions concisely and accurately."""
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.7,
            max_tokens=2000
        )
    
    answer = res.choices[0].message.content.strip()
    logger.info(f"   ✅ Answer generated ({len(answer)} chars)")
    return answer
