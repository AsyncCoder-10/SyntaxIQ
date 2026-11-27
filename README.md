# SyntaxIQ

SyntaxIQ is a full-stack code analysis project. It combines a Flask and LangChain backend with an Angular time-tracker application.

The backend is a Retrieval-Augmented Generation (RAG) application that clones a GitHub repository, indexes Python source files, and answers questions about that code through a server-sent-events (SSE) chat interface.

The Angular application in `repo/` is a separate TimeKeeper productivity tracker. It saves sessions to Google Sheets and can be run independently.

## Project structure

```text
SyntaxIQ/
|-- app/                        # Flask backend
|   |-- __init__.py             # Creates and configures the Flask app
|   |-- main.py                 # Starts the Flask development server
|   |-- routes.py               # Defines HTTP routes and chat streaming
|   |-- models/schemas.py       # Defines request validation models
|   |-- services/
|   |   |-- ingestion.py        # Clones, splits, embeds, and indexes repositories
|   |   `-- rag_chain.py        # Builds the LangChain RAG question-answering chain
|   |-- templates/index.html    # Browser UI for ingestion and streaming chat
|   `-- utils/logger.py         # Configures application logging
|-- db/                         # Persistent Chroma vector database
|-- repo/                       # Angular TimeKeeper frontend
|-- Dockerfile                  # Container configuration
|-- requirements.txt            # Python dependencies
`-- README.md                   # Project documentation
```

## How the backend works

```text
Browser
  |
  | 1. POST /chatbot { repo_url }
  v
Flask route
  |
  | 2. Validate IngestRequest
  v
Ingestion service
  |
  | 3. Clone repository
  | 4. Find Python (.py) files
  | 5. Load and split source code
  | 6. Create local embeddings
  | 7. Store vectors in ChromaDB
  v
db/
  |
  | 8. POST /get { msg }
  v
RAG route
  |
  | 9. Retrieve relevant code chunks
  | 10. Send context and question to Groq through ChatOpenAI
  | 11. Stream answer chunks as SSE
  v
Browser chat UI
```

### Route flow

1. `GET /` renders `app/templates/index.html`.
2. `POST /chatbot` validates a repository URL and calls `ingest_repository()`.
3. The ingestion service replaces `repo/`, clones the supplied repository, loads all Python files, filters empty documents, splits code into chunks, creates embeddings, and stores vectors in `db/`.
4. `POST /get` validates a chat message, creates or reuses the singleton RAG chain, and returns an SSE stream.
5. The frontend reads SSE lines beginning with `data: ` and appends answer text to the AI message.

### RAG flow

1. Environment variables are loaded with `python-dotenv`.
2. The ChatOpenAI client connects to Groq's OpenAI-compatible API.
3. Chroma loads the persisted vectors.
4. A conversation-memory object keeps chat history.
5. A custom prompt supplies code context, chat history, and the current question.
6. `ConversationalRetrievalChain` retrieves the top four relevant chunks and generates a response.

## Requirements

- Python 3.10+
- Node.js 18+
- Angular CLI
- Internet access for cloning repositories and loading the Hugging Face embedding model
- A Groq API key for chat responses

## Backend setup

### 1. Create a virtual environment

```powershell
cd C:\Anshuman\Self\GIT\SyntaxIQ
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

### 2. Configure environment variables

Create a `.env` file in the project root:

```dotenv
GROQ_API_KEY=your_groq_api_key
```

### 3. Start Flask

```powershell
python -m app.main
```

Open `http://localhost:8080`.

Enter a public GitHub repository containing Python files, select **Ingest**, and then ask a code question.

## Docker setup

```powershell
docker build -t syntaxiq .
docker run --rm -p 8080:8080 --env-file .env syntaxiq
```

The container exposes port `8080` and runs `python -m app.main`.

## Angular flow

```text
AppComponent
  |
  | AuthService reads the logged-in user
  |-- No user --> LoginComponent
  `-- User exists --> Header + RouterOutlet + Footer
                        |
                        v
                   DashboardComponent
                        |
            +-----------+-----------+
            v           v           v
      TimeTracker   ProgressGraph  StatusChart
            |                       CalendarView
            v
       TimeLogService
            |
            v
      Google Apps Script
            |
            v
      Google Sheets
```

Stopping a timer creates a log, adds it to `TimeLogService`, updates the in-memory observable state, and sends the record to Google Sheets.

## API reference

### `GET /`

Renders the source-code analyzer page.

### `POST /chatbot`

Indexes a repository.

```json
{
  "repo_url": "https://github.com/user/repository"
}
```

Success response:

```json
{
  "status": "success",
  "message": "Repository indexed successfully!"
}
```

### `POST /get`

Asks a question and returns a text/event-stream response.

```json
{
  "msg": "Explain the authentication flow"
}
```

SSE output contains answer lines and a `[DONE]` terminator:

```text
data: The authentication flow...

data: [DONE]

```

## Logging

Logs are written to standard output through `app/utils/logger.py`. The shared logger is named `SourceCodeAnalyzer`.

## Commenting convention

Python files, route handlers, RAG and ingestion services, and the main Angular entry/service files use comments to explain the purpose of imports, variables, control flow, and external API calls. Comments describe intent rather than restating obvious syntax.

## Troubleshooting

- **`Database not found. Please ingest a repository first.`**: Call `POST /chatbot` or use the browser ingest form.
- **No Python files found**: The ingestion service currently indexes only `.py` files.
- **Groq authentication errors**: Confirm that `GROQ_API_KEY` is set and valid.
- **Angular login is always shown**: Confirm that a user name was saved by `AuthService` or clear `tt_user` in browser storage.
- **Cloud sync fails**: Verify `SCRIPT_URL`, Google Apps Script deployment access, and network/CORS settings.
