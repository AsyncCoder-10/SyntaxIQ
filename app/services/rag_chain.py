# Import os so the application can read environment variables and database paths.
import os
# Load variables from a local .env file.
from dotenv import load_dotenv
# Import the OpenAI-compatible chat model client.
from langchain_openai import ChatOpenAI
# Import Chroma for loading the persisted vector database.
from langchain_community.vectorstores import Chroma
# Import the retrieval chain that combines history, context, and LLM output.
from langchain_classic.chains import ConversationalRetrievalChain
# Import memory that retains earlier questions and answers.
from langchain_classic.memory import ConversationBufferMemory
# Import PromptTemplate for building the custom RAG prompt.
from langchain_classic.prompts import PromptTemplate
# Reuse the same local embedding model used during ingestion.
from app.services.ingestion import get_embeddings
# Import the shared application logger.
from app.utils.logger import setup_logger

# Read GROQ_API_KEY and any other environment configuration at startup.
load_dotenv()
# Create a logger for RAG initialization and failures.
logger = setup_logger()

# Store one chain instance for the lifetime of the Flask process.
_rag_chain = None


# Create or reuse the RAG chain for persisted repository questions.
def get_rag_chain(db_path="./db"):
    """Creates and returns a singleton instance of the RAG chain."""
    # Declare that this function updates the module-level singleton.
    global _rag_chain
    # Return the existing chain without rebuilding expensive components.
    if _rag_chain is not None:
        return _rag_chain

    # Stop if repository ingestion has not created a database yet.
    if not os.path.exists(db_path):
        raise FileNotFoundError("Database not found. Please ingest a repository first.")

    # 1. Configure the Groq model through its OpenAI-compatible API.
    llm = ChatOpenAI(
        # Read credentials without placing the secret directly in source code.
        api_key=os.getenv("GROQ_API_KEY"),
        # Route OpenAI-compatible requests to Groq.
        base_url="https://api.groq.com/openai/v1",
        # Select the model that generates natural-language answers.
        model="openai/gpt-oss-120b",
        # Keep answers focused instead of highly random.
        temperature=0.2,
        # Enable token-level streaming for the SSE route.
        streaming=True,
    )

    # 2. Load the same embeddings and persisted Chroma vector store.
    embeddings = get_embeddings()
    vectorstore = Chroma(persist_directory=db_path, embedding_function=embeddings)

    # 3. Store chat history and expose the final answer under "answer".
    memory = ConversationBufferMemory(
        memory_key="chat_history", return_messages=True, output_key="answer"
    )

    # 4. Define instructions telling the model how to use code context.
    prompt_template = """
    You are an expert code analysis assistant. Use the following pieces of code context to answer the user's question.
    If you don't know the answer, just say that you don't know. Keep the answer concise and relevant.

    Context: {context}
    Chat History: {chat_history}
    User Question: {question}
    Helpful Answer:"""

    # Connect prompt variable names to the values supplied by the chain.
    QA_PROMPT = PromptTemplate(
        template=prompt_template,
        input_variables=["context", "chat_history", "question"],
    )

    # 5. Assemble retrieval, memory, prompt, and LLM into one chain.
    _rag_chain = ConversationalRetrievalChain.from_llm(
        llm=llm,
        # Retrieve four chunks with the highest similarity to the question.
        retriever=vectorstore.as_retriever(search_kwargs={"k": 4}),
        memory=memory,
        combine_docs_chain_kwargs={"prompt": QA_PROMPT},
        verbose=True,
    )

    # Report successful initialization through application logs.
    logger.info("RAG Chain initialized successfully.")
    # Return the singleton so subsequent requests reuse it.
    return _rag_chain
