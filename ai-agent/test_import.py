#!/usr/bin/env python3
"""Quick test to verify app can be imported"""

try:
    from app.main import app
    print("[OK] App imported successfully")
    print(f"[OK] Registered {len(app.routes)} routes")
except Exception as e:
    print(f"[ERROR] Import error: {e}")
    import traceback
    traceback.print_exc()
