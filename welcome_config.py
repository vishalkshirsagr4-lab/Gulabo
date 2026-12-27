"""Environment-backed public configuration for Gulabo's premium welcome UI."""
import os

WELCOME_DEVELOPER_URL = os.getenv("WELCOME_DEVELOPER_URL", "").strip()
WELCOME_SUPPORT_URL = os.getenv("WELCOME_SUPPORT_URL", "").strip()
WELCOME_LIBRARY_URL = os.getenv("WELCOME_LIBRARY_URL", "").strip()
WELCOME_ANIMATION_URL = os.getenv("WELCOME_ANIMATION_URL", "").strip()
