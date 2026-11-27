# Import Flask helpers for rendering pages and handling HTTP/SSE responses.
from flask import Blueprint, render_template, request, Response, jsonify
# Import the service that downloads and indexes repositories.
from app.services.ingestion import ingest_repository
# Import the service that retrieves code and generates answers.
from app.services.rag_chain import get_rag_chain
# Import Pydantic models that validate route input.
from app.models.schemas import IngestRequest, ChatRequest
# Import the shared logger setup.
from app.utils.logger import setup_logger

# Create a blueprint that groups the application's routes.
bp = Blueprint("main", __name__)
# Create a logger shared by ingestion and chat route handlers.
logger = setup_logger()


# Render the browser interface for repository ingestion and chat.
@bp.route("/")
def index():
    # Search app/templates/ and return index.html as the response.
    return render_template("index.html")


# Accept a repository URL and build the searchable code index.
@bp.route("/chatbot", methods=["POST"])
def chatbot_ingest():
    """Endpoint to trigger repository ingestion."""
    try:
        # Read JSON input, or fall back to form-encoded input.
        data = request.get_json() or request.form
        # Validate and convert input into an IngestRequest object.
        req = IngestRequest(**data)

        # Clone the repository and create embeddings for its Python source.
        ingest_repository(req.repo_url)
        # Import the RAG module locally so the newly indexed database is used.
        import app.services.rag_chain as rc

        # Reset the singleton chain after repository data changes.
        rc._rag_chain = None

        # Return a successful JSON status for the browser.
        return jsonify(
            {"status": "success", "message": "Repository indexed successfully!"}
        )
    except Exception as e:
        # Log the backend failure before returning it to the browser.
        logger.error(f"Chatbot ingestion error: {e}")
        # Return HTTP 500 with a human-readable error message.
        return jsonify({"status": "error", "message": str(e)}), 500


# Accept a question and stream generated answer chunks over SSE.
@bp.route("/get", methods=["POST"])
def get_response():
    """Handles chat questions and streams the response via SSE."""
    try:
        # Read either JSON or form input.
        data = request.get_json() or request.form
        # Validate and convert the message into a ChatRequest object.
        req = ChatRequest(**data)
    except Exception as e:
        # Return HTTP 400 when request format or validation fails.
        return jsonify({"error": "Invalid request format"}), 400

    # Define a generator because a streamed response can yield many chunks.
    def generate():
        try:
            # Create or reuse the RAG chain backed by the Chroma database.
            chain = get_rag_chain()
            # Send the question to the chain and process its streamed output.
            for chunk in chain.stream({"question": req.msg}):
                # LangChain answer chunks contain an answer key; yield only that text.
                if "answer" in chunk:
                    yield f"data: {chunk['answer']}\n\n"
            # Tell the browser that the stream is complete.
            yield "data: [DONE]\n\n"
        except Exception as e:
            # Report streaming failures through server logs.
            logger.error(f"Streaming error: {e}")
            # Send an SSE-formatted error message instead of silently failing.
            yield f"data: Error: {str(e)}\n\n"

    # Return the generator as an event-stream HTTP response.
    return Response(generate(), mimetype="text/event-stream")
