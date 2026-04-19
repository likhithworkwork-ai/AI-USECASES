import os
import sqlite3
import threading
from typing import Optional, List, Tuple, Any

from langchain.llms.base import LLM
from langchain.schema import Generation, LLMResult, HumanMessage
from langchain_groq.chat_models import ChatGroq
from pydantic import PrivateAttr

DB_FILE = "chat_memory.db"

class SimpleMemoryManager:
    def __init__(self, token_limit: int = 2000):
        self.token_limit = token_limit
        self.messages: List[Tuple[str, str]] = []  # (role, content)
        self.lock = threading.Lock()

    def add_message(self, role: str, content: str):
        with self.lock:
            self.messages.append((role, content))

    def get_all_messages(self) -> List[Tuple[str, str]]:
        with self.lock:
            return list(self.messages)

    def approximate_token_count(self) -> int:
        with self.lock:
            # Rough approximation: 1 token ~ 4 characters
            return sum(len(msg[1]) // 4 for msg in self.messages)

    def is_full(self) -> bool:
        return self.approximate_token_count() >= self.token_limit

    def clear(self):
        with self.lock:
            self.messages.clear()

def create_connection():
    try:
        return sqlite3.connect(DB_FILE, check_same_thread=False)
    except sqlite3.Error as e:
        print(f"Database connection error: {e}")
        raise

def save_message(role: str, message: str):
    try:
        conn = create_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO conversation_memory (role, message) VALUES (?, ?)",
            (role, message)
        )
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Error saving message to DB: {e}")

def load_prompts() -> List[str]:
    try:
        conn = create_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT message FROM conversation_memory WHERE role = 'human' ORDER BY id"
        )
        rows = cursor.fetchall()
        conn.close()
        return [row[0] for row in rows]
    except Exception as e:
        print(f"Error loading prompts from DB: {e}")
        return []

def load_messages() -> List[Tuple[str, str]]:
    try:
        conn = create_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT role, message FROM conversation_memory ORDER BY id")
        rows = cursor.fetchall()
        conn.close()
        return rows
    except Exception as e:
        print(f"Error loading messages from DB: {e}")
        return []

def clear_memory_db():
    try:
        conn = create_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM conversation_memory")
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Error clearing memory DB: {e}")

class GroqLlamaModel(LLM):
    _client: ChatGroq = PrivateAttr()

    def __init__(self, model_name: str = "llama-3.3-70b-versatile", temperature: float = 0.7, max_tokens: int = 1024):
        super().__init__()
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise ValueError("Environment variable GROQ_API_KEY not set")
        self._client = ChatGroq(
            model=model_name,
            temperature=temperature,
            max_tokens=max_tokens,
            api_key=api_key,
        )

    @property
    def _llm_type(self) -> str:
        return "groq-llama"

    def _call(self, prompt: str, stop: Optional[List[str]] = None) -> str:
        messages = [HumanMessage(content=prompt)]
        response = self._client.invoke(messages)
        return response.content

    def generate(
        self,
        prompts: List[str],
        stop: Optional[List[str]] = None,
        run_manager: Optional[Any] = None,
        **kwargs,
    ) -> LLMResult:
        generations = []
        for prompt in prompts:
            output = self._call(prompt, stop=stop)
            gen = Generation(text=output)
            generations.append(gen)
        return LLMResult(generations=[generations], llm_output={})

class SimpleChatbot:
    def __init__(self, llm: LLM, token_limit: int = 2000):
        self.llm = llm
        self.memory = SimpleMemoryManager(token_limit=token_limit)

        # Load past messages from DB into memory on startup for cumulative token count
        past_messages = load_messages()
        for role, message in past_messages:
            self.memory.add_message(role, message)

    def ask(self, user_input: str) -> Tuple[str, bool]:
        user_input = user_input.strip()
        if not user_input:
            return "Please enter a non-empty question.", False

        if self.memory.is_full():
            return (
                "Chat memory is full. Please clear chat to continue.",
                True,
            )

        conversation = ""
        for role, content in self.memory.get_all_messages():
            prefix = "User" if role == "human" else "Bot"
            conversation += f"{prefix}: {content}\n"
        conversation += f"User: {user_input}\nBot:"

        response = self.llm.invoke(conversation).strip()

        self.memory.add_message("human", user_input)
        self.memory.add_message("ai", response)

        save_message("human", user_input)
        save_message("ai", response)

        return response, False

    def clear(self):
        self.memory.clear()
        clear_memory_db()

    def get_token_count(self) -> int:
        return self.memory.approximate_token_count()

    def get_prompts(self) -> List[str]:
        return load_prompts()
