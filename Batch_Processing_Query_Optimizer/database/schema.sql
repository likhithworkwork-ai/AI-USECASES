-- Batches table
CREATE TABLE IF NOT EXISTS batches (
    batch_id TEXT PRIMARY KEY,
    filename TEXT NOT NULL,
    upload_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    total_queries_in_batch INTEGER,
    processed_queries INTEGER DEFAULT 0,
    selected_queries TEXT,
    status TEXT DEFAULT 'PENDING',
    notes TEXT
);

-- Query results table
CREATE TABLE IF NOT EXISTS query_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    serial_number INTEGER NOT NULL,
    batch_id TEXT NOT NULL,
    legacy_query TEXT NOT NULL,
    best_optimized_query TEXT NOT NULL,
    optimization_explanation TEXT,
    processing_status TEXT DEFAULT 'SUCCESS',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (batch_id) REFERENCES batches(batch_id)
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_batch_id ON query_results(batch_id);
CREATE INDEX IF NOT EXISTS idx_serial ON query_results(serial_number);
CREATE INDEX IF NOT EXISTS idx_status ON query_results(processing_status);

-- Chatbot conversations
CREATE TABLE IF NOT EXISTS chatbot_conversations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT,
    user_message TEXT,
    bot_response TEXT,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_session ON chatbot_conversations(session_id);
