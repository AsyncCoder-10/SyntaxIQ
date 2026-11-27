# Import the application factory that creates and configures Flask.
from app import create_app
# Import the shared logging helper used to report server activity.
from app.utils.logger import setup_logger

# Build the Flask application once when this module is loaded.
app = create_app()
# Create the named logger for startup and runtime messages.
logger = setup_logger()

# Run a development server only when this file is executed directly.
if __name__ == "__main__":
    # Report that the local HTTP server is starting.
    logger.info("Starting Realtime Source Code Analyzer...")
    # Listen on every network interface and use port 8080 with debug mode enabled.
    app.run(host="0.0.0.0", port=8080, debug=True)
