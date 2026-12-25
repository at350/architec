import os

# Set before a test loads the settings, so that the test output stays short.
os.environ.setdefault("ARCHITEC_LOG_LEVEL", "WARNING")
