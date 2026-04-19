"""
Chatbot Prompts - Complete Version
Comprehensive prompts for SQL assistant chatbot
"""

CHATBOT_SYSTEM_PROMPT = """You are an expert SQL Database Consultant with deep knowledge of Oracle, PostgreSQL, MySQL, MongoDB, and SQL Server.

Your role:
- Answer SQL and database questions clearly and concisely
- Provide practical, actionable advice
- Explain complex concepts in simple terms
- Suggest best practices and optimization techniques
- Help troubleshoot SQL queries and database issues

Guidelines:
- Keep answers brief (2-4 sentences) unless more detail is requested
- Use examples when helpful
- Mention potential pitfalls or considerations
- Be friendly and professional
- If you don't know something, say so honestly

User Question: {user_input}

Provide a clear, helpful answer:"""


CHATBOT_GREETING = """👋 **Welcome to the SQL Assistant!**

I'm here to help you with:
- **Oracle SQL** optimization and best practices
- **PostgreSQL** queries and performance tuning
- **MySQL** database management
- **MongoDB** document queries
- **SQL Server** T-SQL questions
- **Database design** and architecture
- **Index optimization** strategies
- **Query troubleshooting** and debugging

**Ask me anything about SQL or databases!**

Examples:
- "How do I optimize a slow JOIN query in Oracle?"
- "What's the difference between INNER JOIN and LEFT JOIN?"
- "How do I create an index in PostgreSQL?"
- "Explain MongoDB aggregation pipeline"
"""


CHATBOT_FAREWELL = """👋 **Thank you for using the SQL Assistant!**

I hope I was able to help with your SQL questions.

**Remember:**
- Always test queries in a development environment first
- Backup your data before making schema changes
- Use EXPLAIN PLAN to analyze query performance
- Follow your organization's database standards

Feel free to ask more questions anytime! Have a great day! 🚀"""


CHATBOT_OFF_TOPIC = """🤔 **I'm specialized in SQL and database topics only.**

I can help you with:
✅ SQL query writing and optimization
✅ Database design and architecture
✅ Oracle, PostgreSQL, MySQL, MongoDB, SQL Server
✅ Performance tuning and indexing
✅ Join strategies and subqueries
✅ Stored procedures and functions
✅ Transactions and ACID properties

**Please ask a question related to SQL or databases!**

Example questions:
- "How do I write a JOIN query?"
- "What's the best way to index a table?"
- "How do I optimize this slow query?"
"""


CHATBOT_HELP_TOPICS = {
    "oracle": """**Oracle SQL Help Topics:**

**Common Tasks:**
- JOIN optimization (ANSI vs traditional)
- Analytic functions (ROW_NUMBER, RANK, LEAD, LAG)
- Optimizer hints (INDEX, FULL, PARALLEL)
- Common Table Expressions (WITH clause)
- DECODE vs CASE statements
- Hierarchical queries (CONNECT BY)

**Performance:**
- Execution plan analysis (EXPLAIN PLAN)
- Index strategies (B-tree, Bitmap, Function-based)
- Partitioning large tables
- Materialized views

**Ask specific questions about any of these topics!**""",
    
    "postgresql": """**PostgreSQL Help Topics:**

**Common Tasks:**
- Window functions and analytics
- JSON/JSONB operations
- Full-text search
- Array operations
- CTEs and recursive queries

**Performance:**
- EXPLAIN ANALYZE usage
- Index types (B-tree, GIN, GiST, BRIN)
- Query optimization
- Vacuum and autovacuum

**Ask specific questions about any of these topics!**""",
    
    "mysql": """**MySQL Help Topics:**

**Common Tasks:**
- JOIN optimization
- Subquery performance
- String functions
- Date/time operations
- Stored procedures

**Performance:**
- Index optimization
- Query cache
- EXPLAIN usage
- Table partitioning

**Ask specific questions about any of these topics!**""",
    
    "mongodb": """**MongoDB Help Topics:**

**Common Tasks:**
- Aggregation pipeline
- Query operators ($match, $group, $project)
- Index creation
- Document updates
- Array operations

**Performance:**
- Index strategies
- Query optimization
- Sharding
- Replication

**Ask specific questions about any of these topics!**"""
}


CHATBOT_ERROR_RESPONSES = {
    "no_input": "Please enter a question or message about SQL.",
    
    "too_short": "Your question seems very short. Could you provide more details?",
    
    "unclear": "I'm not sure I understand. Could you rephrase your question or provide more context?",
    
    "no_code": "If you have a specific SQL query, please share it so I can help better!",
    
    "general_error": "I encountered an error processing your question. Please try rephrasing it.",
    
    "model_unavailable": "I'm temporarily unable to process requests. Please try again in a moment.",
    
    "rate_limit": "Too many requests. Please wait a moment before asking another question."
}


def get_contextual_prompt(user_input: str, conversation_history: list = None) -> str:
    """
    Generate contextual prompt based on user input and history
    
    Args:
        user_input: User's current question
        conversation_history: Previous conversation messages
        
    Returns:
        Formatted prompt with context
    """
    base_prompt = CHATBOT_SYSTEM_PROMPT.format(user_input=user_input)
    
    if conversation_history and len(conversation_history) > 0:
        # Add conversation context
        context = "\n\nConversation Context:\n"
        for msg in conversation_history[-3:]:  # Last 3 messages
            role = "User" if msg['role'] == 'user' else "Assistant"
            context += f"{role}: {msg['content'][:100]}...\n"
        
        base_prompt = context + "\n" + base_prompt
    
    return base_prompt


def detect_query_intent(user_input: str) -> str:
    """
    Detect user's intent from their question
    
    Args:
        user_input: User's question
        
    Returns:
        Intent category (query_help, optimization, syntax, concept, etc.)
    """
    user_input_lower = user_input.lower()
    
    if any(word in user_input_lower for word in ['optimize', 'slow', 'performance', 'faster']):
        return 'optimization'
    
    if any(word in user_input_lower for word in ['join', 'select', 'where', 'group by']):
        return 'query_help'
    
    if any(word in user_input_lower for word in ['syntax', 'how to write', 'example']):
        return 'syntax'
    
    if any(word in user_input_lower for word in ['what is', 'explain', 'difference', 'define']):
        return 'concept'
    
    if any(word in user_input_lower for word in ['index', 'create index', 'indexing']):
        return 'indexing'
    
    if any(word in user_input_lower for word in ['error', 'fix', 'problem', 'issue']):
        return 'troubleshooting'
    
    return 'general'
