# Import OS utilities for paths, file checks, and permissions.
import os
# Import glob for a recursive diagnostic count of Python files.
import glob
# Import shutil to remove an existing cloned repository.
import shutil
# Import stat constants to restore write permissions on Windows files.
import stat
# Import GitPython for cloning the selected repository.
from git import Repo
# Import GenericLoader for reading source files from disk.
from langchain_community.document_loaders.generic import GenericLoader
# Import LanguageParser for parsing Python code intelligently.
from langchain_community.document_loaders.parsers import LanguageParser
# Import splitter classes for Python-aware text chunking.
from langchain_text_splitters import Language, RecursiveCharacterTextSplitter
# Import the local Hugging Face embedding implementation.
from langchain_huggingface import HuggingFaceEmbeddings
# Import Chroma for persistent vector storage.
from langchain_community.vectorstores import Chroma
# Import the shared logging setup.
from app.utils.logger import setup_logger

# Create a logger for clone, parse, embedding, and storage operations.
logger = setup_logger()


# Handle read-only files that may prevent repository deletion on Windows.
def _remove_readonly(func, path, exc_info):
    """Error handler for shutil.rmtree on Windows (read-only .git files)."""
    try:
        # Grant write permission to the blocked path.
        os.chmod(path, stat.S_IWRITE)
        # Retry the operation that shutil originally attempted.
        func(path)
    except Exception as e:
        # Report permission failures without stopping cleanup unnecessarily.
        logger.warning(f"Could not remove {path}: {e}")


# Create the embedding model used for indexing and retrieval.
def get_embeddings():
    """Initializes a free, local embedding model from Hugging Face."""
    return HuggingFaceEmbeddings(
        # Download and use the compact MiniLM sentence embedding model.
        model_name="sentence-transformers/all-MiniLM-L6-v2",
        # Run inference on the CPU for portable deployment.
        model_kwargs={"device": "cpu"},
    )


# Clone a repository, split its Python source, and persist embeddings.
def ingest_repository(repo_url: str, local_path="./repo", db_path="./db"):
    """Clones, loads, splits, and indexes a GitHub repository."""
    try:
        # 1. Remove an existing clone so every ingestion starts from a clean state.
        if os.path.exists(local_path):
            # Report the cleanup operation.
            logger.info(f"Removing existing repo at {local_path}...")
            # Recursively delete the old repository, including read-only Git files.
            shutil.rmtree(local_path, onerror=_remove_readonly)

        # Report the repository being downloaded.
        logger.info(f"Cloning {repo_url}...")
        # Download the remote Git repository into the configured local directory.
        Repo.clone_from(repo_url, local_path)

        # 1a. Count Python files recursively for a clear unsupported-repository check.
        py_files = glob.glob(os.path.join(local_path, "**/*.py"), recursive=True)
        # Log the count before loading documents.
        logger.info(f"Found {len(py_files)} .py files in the cloned repo")
        # Reject repositories that cannot be analyzed by this Python-only pipeline.
        if not py_files:
            raise ValueError(
                f"No Python (.py) files found in {repo_url}. "
                "This analyzer only supports Python repositories."
            )

        # 2. Configure a loader that understands Python source structure.
        logger.info("Loading and parsing Python files...")
        loader = GenericLoader.from_filesystem(
            local_path,
            # Match Python files in every nested directory.
            glob="**/*.py",
            # Restrict the loader to Python source extensions.
            suffixes=[".py"],
            parser=LanguageParser(
                language=Language.PYTHON,
                # Accept every file size instead of skipping small modules.
                parser_threshold=0,
            ),
        )
        # Read source files into LangChain Document objects.
        documents = loader.load()
        # Report how many documents the loader found.
        logger.info(f"Loaded {len(documents)} documents")

        # 2a. Remove documents with no meaningful source text.
        documents = [doc for doc in documents if doc.page_content.strip()]
        # Report the size after empty-document filtering.
        logger.info(f"After filtering empties: {len(documents)} documents")
        # Stop when all selected files contain only whitespace or no content.
        if not documents:
            raise ValueError(
                "No readable Python content found after loading. "
                "The repo files may be empty or only contain imports."
            )

        # 2b. Split documents into overlapping Python-aware chunks.
        text_splitter = RecursiveCharacterTextSplitter.from_language(
            language=Language.PYTHON,
            # Keep each chunk small enough for a focused retrieval result.
            chunk_size=1000,
            # Preserve context between neighboring chunks.
            chunk_overlap=100,
        )
        # Convert documents into smaller searchable text chunks.
        texts = text_splitter.split_documents(documents)
        # Report the final retrieval-unit count.
        logger.info(f"Split into {len(texts)} chunks")

        # 2c. Guard against sending an empty batch to Chroma.
        if not texts:
            raise ValueError(
                "Text splitter produced zero chunks. "
                "Try lowering chunk_size or check the repo contents."
            )

        # 3. Create embeddings and persist the vector index.
        logger.info("Generating embeddings and storing in ChromaDB...")
        # Initialize one local embedding model for all source chunks.
        embeddings = get_embeddings()
        # Embed every chunk and write it to the configured database directory.
        vectorstore = Chroma.from_documents(
            documents=texts, embedding=embeddings, persist_directory=db_path
        )
        # Persist vector data explicitly for compatibility with this Chroma version.
        vectorstore.persist()
        # Report a successful end-to-end ingestion.
        logger.info("Indexing complete.")
        return True

    except Exception as e:
        # Log a concise failure reason for operators and return it upward.
        logger.error(f"Ingestion failed: {str(e)}")
        raise e
