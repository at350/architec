import os

# Set before a test loads the settings, so that the test output stays short.
os.environ.setdefault("AUDITAI_LOG_LEVEL", "WARNING")
