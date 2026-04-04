import os
from datetime import datetime


def save_patch(patch_content, session_id, ticket_key, repo_name):
    """
    Save generated patch to a file for later use.
    
    Returns the file path where patch was saved.
    """
    # Create patches directory if it doesn't exist
    patches_dir = "patches"
    if not os.path.exists(patches_dir):
        os.makedirs(patches_dir)
    
    # Generate filename with timestamp
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{patches_dir}/{ticket_key}_{repo_name}_{timestamp}.patch"
    
    # Save patch to file
    with open(filename, "w") as f:
        f.write(patch_content)
    
    return filename


def get_patch_instructions(patch_file_path, repo_name):
    """
    Generate instructions for manually applying the patch without a token.
    """
    instructions = f"""
# Patch Generated Successfully! 🎉

## 📁 Patch File
Location: {patch_file_path}

## 🔧 How to Use This Patch

### Option 1: Apply Patch Locally (No Auth Required)
1. Clone the repository:
   git clone <repo-url>
   cd {repo_name}

2. Apply the patch:
   git apply {patch_file_path}
   OR
   patch -p1 < {patch_file_path}

3. Review changes:
   git diff
   git status

4. Create a new branch and commit:
   git checkout -b fix/ai-generated-patch
   git add .
   git commit -m "AI Generated Patch"

5. Push to your fork and create a PR manually:
   git push origin fix/ai-generated-patch

### Option 2: Use GitHub CLI (if installed)
1. gh pr create --base main --head <your-branch> --title "AI Generated Patch" --body "Auto-generated patch"

## 📝 Patch Contents
---
{patch_content}
---
"""
    return instructions.strip()
