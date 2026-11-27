# Import Flask because this module constructs and configures the web application.
from flask import Flask


# Create a Flask application and attach all routes from the blueprint.
def create_app():
    # Tell Flask to look in app/templates/ when render_template() is called.
    app = Flask(__name__, template_folder="templates")

    # Import routes inside this factory to avoid circular-import problems.
    from app.routes import bp

    # Register the main blueprint so the application's HTTP routes become available.
    app.register_blueprint(bp)

    # Return the configured application for app.main and WSGI runners.
    return app
