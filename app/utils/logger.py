# Import Python's standard logging system.
import logging
# Import stdout access so log messages can be displayed by containers and terminals.
import sys


# Configure and return a reusable application logger.
def setup_logger():
    # Use one shared logger name across all project modules.
    logger = logging.getLogger("SourceCodeAnalyzer")
    # Display informational messages and higher-severity messages.
    logger.setLevel(logging.INFO)

    # Add a handler only once to avoid duplicate log lines on repeated setup calls.
    if not logger.handlers:
        # Send logs to standard output because it is visible in Docker and the terminal.
        handler = logging.StreamHandler(sys.stdout)
        # Include timestamp, logger name, severity, and message in every log line.
        formatter = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        )
        # Apply the formatter to the output handler.
        handler.setFormatter(formatter)
        # Attach the configured handler to the shared logger.
        logger.addHandler(handler)

    # Return the same logger configuration to every caller.
    return logger
