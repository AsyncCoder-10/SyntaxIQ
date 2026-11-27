# Import Pydantic's base class for automatic request-data validation.
from pydantic import BaseModel


# Represent the JSON fields accepted by the repository-ingestion endpoint.
class IngestRequest(BaseModel):
    # Require each ingestion request to provide a repository URL.
    repo_url: str


# Represent the JSON fields accepted by the question-answering endpoint.
class ChatRequest(BaseModel):
    # Require every chat request to include the user's message.
    msg: str
