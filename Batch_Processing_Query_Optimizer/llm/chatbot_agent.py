"""
Chatbot Agent - FIXED VERSION
Properly handles HuggingFace API responses
"""
from typing import List, Dict
from huggingface_hub import InferenceClient
from config import HF_API_KEY, CHATBOT_MODEL, DEBUG_MODE
from prompts import CHATBOT_SYSTEM_PROMPT, CHATBOT_GREETING, CHATBOT_FAREWELL, CHATBOT_OFF_TOPIC


class ChatbotAgent:
    """
    Interactive SQL assistant agent with FIXED LLM calling
    """
    
    def __init__(self):
        """Initialize chatbot agent"""
        try:
            self.client = InferenceClient(token=HF_API_KEY)
            self.model = CHATBOT_MODEL
            self.role = "SQL Assistant"
            self.conversation_history = []
            
            if DEBUG_MODE:
                print(f"✅ {self.role} Agent initialized")
                print(f"   Model: {self.model}")
                print(f"   Mission: Answer SQL questions and provide guidance")
        
        except Exception as e:
            print(f"❌ {self.role} initialization error: {e}")
            self.client = None
    
    def get_greeting(self) -> str:
        """Return initial greeting message"""
        return CHATBOT_GREETING
    
    def get_farewell(self) -> str:
        """Return farewell message"""
        return CHATBOT_FAREWELL
    
    def is_sql_related(self, message: str) -> bool:
        """Check if user message is SQL/database related"""
        if not message:
            return False
        
        sql_keywords = [
            'sql', 'query', 'database', 'table', 'select', 'insert', 'update', 'delete',
            'join', 'where', 'group by', 'having', 'order by',
            'oracle', 'postgresql', 'postgres', 'mysql', 'mongodb', 'sql server',
            'index', 'primary key', 'foreign key', 'constraint',
            'optimization', 'optimize', 'performance', 'slow query',
            'schema', 'column', 'row', 'view', 'stored procedure', 'function',
            'trigger', 'transaction', 'commit', 'rollback'
        ]
        
        message_lower = message.lower()
        return any(keyword in message_lower for keyword in sql_keywords)
    
    def chat(self, user_message: str) -> str:
        """
        Process user message and return chatbot response
        FIXED: Properly handles HuggingFace API response format
        """
        try:
            if not self.client:
                return "Sorry, the SQL assistant is temporarily unavailable. Please check your configuration."
            
            if not user_message or not user_message.strip():
                return "Please enter a message or question about SQL."
            
            # Check if question is SQL-related
            if not self.is_sql_related(user_message):
                return CHATBOT_OFF_TOPIC
            
            if DEBUG_MODE:
                print(f"\n💬 {self.role}: Processing question")
                print(f"   User: {user_message[:80]}...")
            
            # Build prompt with context
            prompt = CHATBOT_SYSTEM_PROMPT.format(user_input=user_message)
            
            # Create messages for chat completion
            messages = [
                {
                    "role": "system",
                    "content": "You are an expert SQL consultant who provides clear, concise answers about Oracle SQL, PostgreSQL, MySQL, MongoDB, and database best practices. Keep responses helpful but brief (2-4 sentences)."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ]
            
            if DEBUG_MODE:
                print(f"   🤖 Calling model: {self.model}")
            
            # FIXED: Proper API call
            response = self.client.chat_completion(
                messages=messages,
                model=self.model,
                max_tokens=400,
                temperature=0.7
            )
            
            # FIXED: Proper response extraction
            response_text = None
            
            # Handle different response formats
            if hasattr(response, 'choices'):
                # Standard format
                if len(response.choices) > 0:
                    choice = response.choices[0]
                    if hasattr(choice, 'message'):
                        response_text = choice.message.content
                    elif hasattr(choice, 'text'):
                        response_text = choice.text
            elif isinstance(response, dict):
                # Dictionary format
                if 'choices' in response:
                    if len(response['choices']) > 0:
                        choice = response['choices'][0]
                        if 'message' in choice:
                            response_text = choice['message']['content']
                        elif 'text' in choice:
                            response_text = choice['text']
            elif isinstance(response, str):
                # Direct string response
                response_text = response
            
            # Validate response
            if not response_text or len(response_text.strip()) < 5:
                response_text = "I'm having trouble understanding your question. Could you rephrase it or provide more details?"
            
            response_text = response_text.strip()
            
            if DEBUG_MODE:
                print(f"   Response: {response_text[:80]}...")
            
            # Store in conversation history
            self.conversation_history.append({
                'user': user_message,
                'bot': response_text
            })
            
            # Keep only last 5 exchanges
            if len(self.conversation_history) > 5:
                self.conversation_history = self.conversation_history[-5:]
            
            return response_text
        
        except Exception as e:
            error_msg = str(e)
            print(f"❌ {self.role} error: {error_msg}")
            
            # User-friendly error messages
            if "not supported" in error_msg.lower():
                return "The chatbot is temporarily unavailable. Please try again later."
            elif "token" in error_msg.lower() or "auth" in error_msg.lower():
                return "Authentication error. Please check API configuration."
            elif "timeout" in error_msg.lower():
                return "Request timeout. Please try again."
            else:
                return "Sorry, I encountered an error. Please try rephrasing your question."
    
    def reset_conversation(self):
        """Clear conversation history"""
        self.conversation_history = []
        if DEBUG_MODE:
            print(f"🔄 {self.role}: Conversation history cleared")
