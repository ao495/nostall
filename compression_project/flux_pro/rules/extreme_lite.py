"""
Stub for extreme_lite mode.
"""

def run_extreme_lite(text: str) -> dict:
    """A placeholder for extreme_lite. It currently does nothing and fails.
    This ensures the recovery process continues to the next fallback mode.
    """
    return {
        "compressed": text,
        "rate": 1.0,
        "success": False,
        "tags": ["extreme_lite_stub"]
    }
