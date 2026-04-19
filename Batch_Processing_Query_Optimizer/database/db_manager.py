"""
Database Manager - Complete Implementation
Handles all database operations with comprehensive error handling and logging
"""
import sqlite3
import json
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from datetime import datetime
from config import DB_PATH, DEBUG_MODE


class DatabaseManager:
    """
    Comprehensive Database Manager for SQL Optimizer
    
    Responsibilities:
    1. Initialize database schema
    2. Manage batch records
    3. Store query results
    4. Track chatbot conversations
    5. Provide analytics and reporting
    6. Handle database migrations
    7. Ensure data integrity
    """
    
    def __init__(self, db_path: str = DB_PATH):
        """
        Initialize database manager
        
        Args:
            db_path: Path to SQLite database file
        """
        self.db_path = db_path
        self.connection = None
        
        if DEBUG_MODE:
            print(f"🗄️ DatabaseManager initializing...")
            print(f"   Database path: {db_path}")
        
        # Ensure database directory exists
        db_dir = Path(db_path).parent
        if not db_dir.exists():
            db_dir.mkdir(parents=True, exist_ok=True)
            if DEBUG_MODE:
                print(f"   Created directory: {db_dir}")
        
        # Initialize database
        self._init_db()
        
        if DEBUG_MODE:
            print(f"✅ DatabaseManager initialized successfully")
    
    def _get_connection(self) -> sqlite3.Connection:
        """
        Get database connection with row factory
        
        Returns:
            SQLite connection object
        """
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn
    
    def _init_db(self):
        """
        Initialize database schema
        Creates all required tables and indexes
        """
        try:
            schema_path = Path(__file__).parent / "schema.sql"
            
            if DEBUG_MODE:
                print(f"   Loading schema from: {schema_path}")
            
            # Read schema
            with open(schema_path, 'r') as f:
                schema = f.read()
            
            # Execute schema
            with self._get_connection() as conn:
                conn.executescript(schema)
                conn.commit()
            
            if DEBUG_MODE:
                print(f"   ✅ Database schema initialized")
                self._log_table_info()
        
        except Exception as e:
            error_msg = f"Database initialization error: {e}"
            print(f"❌ {error_msg}")
            raise RuntimeError(error_msg)
    
    def _log_table_info(self):
        """Log database table information for debugging"""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
                tables = cursor.fetchall()
                
                print(f"   Tables created: {[table[0] for table in tables]}")
        except Exception as e:
            print(f"   ⚠️ Could not log table info: {e}")
    
    # ========================================================================
    # BATCH MANAGEMENT
    # ========================================================================
    
    def create_batch(self, batch_id: str, filename: str, 
                    total_queries: int, selected_queries: List[int],
                    notes: Optional[str] = None) -> bool:
        """
        Create new batch record
        
        Args:
            batch_id: Unique batch identifier
            filename: Original uploaded filename
            total_queries: Total number of queries in file
            selected_queries: List of selected query serial numbers
            notes: Optional notes about the batch
            
        Returns:
            True if successful, False otherwise
        """
        try:
            if DEBUG_MODE:
                print(f"\n📝 Creating batch record...")
                print(f"   Batch ID: {batch_id}")
                print(f"   Filename: {filename}")
                print(f"   Total queries: {total_queries}")
                print(f"   Selected: {len(selected_queries)}")
            
            selected_queries_json = json.dumps(selected_queries)
            
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO batches 
                    (batch_id, filename, total_queries_in_batch, 
                     selected_queries, status, notes)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    batch_id,
                    filename,
                    total_queries,
                    selected_queries_json,
                    'PROCESSING',
                    notes
                ))
                conn.commit()
            
            if DEBUG_MODE:
                print(f"   ✅ Batch record created successfully")
            
            return True
        
        except sqlite3.IntegrityError as e:
            print(f"❌ Batch creation error (duplicate?): {e}")
            return False
        
        except Exception as e:
            print(f"❌ Batch creation error: {e}")
            return False
    
    def update_batch_status(self, batch_id: str, status: str, 
                           processed_count: int) -> bool:
        """
        Update batch processing status
        
        Args:
            batch_id: Batch identifier
            status: New status (PROCESSING, COMPLETED, FAILED)
            processed_count: Number of queries processed
            
        Returns:
            True if successful, False otherwise
        """
        try:
            if DEBUG_MODE:
                print(f"\n🔄 Updating batch status...")
                print(f"   Batch ID: {batch_id}")
                print(f"   Status: {status}")
                print(f"   Processed: {processed_count}")
            
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    UPDATE batches 
                    SET status = ?, 
                        processed_queries = ?
                    WHERE batch_id = ?
                """, (status, processed_count, batch_id))
                conn.commit()
                
                if cursor.rowcount == 0:
                    print(f"   ⚠️ No batch found with ID: {batch_id}")
                    return False
            
            if DEBUG_MODE:
                print(f"   ✅ Batch status updated")
            
            return True
        
        except Exception as e:
            print(f"❌ Batch update error: {e}")
            return False
    
    def get_batch(self, batch_id: str) -> Optional[Dict]:
        """
        Get batch information
        
        Args:
            batch_id: Batch identifier
            
        Returns:
            Batch information dictionary or None
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT * FROM batches 
                    WHERE batch_id = ?
                """, (batch_id,))
                
                row = cursor.fetchone()
                
                if row:
                    return dict(row)
                return None
        
        except Exception as e:
            print(f"❌ Error fetching batch: {e}")
            return None
    
    def get_all_batches(self, limit: int = 100) -> List[Dict]:
        """
        Get all batch records
        
        Args:
            limit: Maximum number of batches to return
            
        Returns:
            List of batch dictionaries
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT 
                        batch_id,
                        filename,
                        upload_time,
                        total_queries_in_batch,
                        processed_queries,
                        status,
                        notes
                    FROM batches 
                    ORDER BY upload_time DESC
                    LIMIT ?
                """, (limit,))
                
                rows = cursor.fetchall()
                return [dict(row) for row in rows]
        
        except Exception as e:
            print(f"❌ Error fetching batches: {e}")
            return []
    
    def delete_batch(self, batch_id: str) -> bool:
        """
        Delete batch and all associated query results
        
        Args:
            batch_id: Batch identifier
            
        Returns:
            True if successful, False otherwise
        """
        try:
            if DEBUG_MODE:
                print(f"\n🗑️ Deleting batch: {batch_id}")
            
            with self._get_connection() as conn:
                cursor = conn.cursor()
                
                # Delete query results first (foreign key constraint)
                cursor.execute("""
                    DELETE FROM query_results 
                    WHERE batch_id = ?
                """, (batch_id,))
                
                deleted_results = cursor.rowcount
                
                # Delete batch
                cursor.execute("""
                    DELETE FROM batches 
                    WHERE batch_id = ?
                """, (batch_id,))
                
                conn.commit()
            
            if DEBUG_MODE:
                print(f"   ✅ Deleted batch and {deleted_results} results")
            
            return True
        
        except Exception as e:
            print(f"❌ Batch deletion error: {e}")
            return False
    
    # ========================================================================
    # QUERY RESULTS MANAGEMENT
    # ========================================================================
    
    def insert_query_result(self, serial_number: int, batch_id: str,
                           legacy_query: str, best_optimized_query: str,
                           optimization_explanation: str,
                           processing_status: str = "SUCCESS") -> bool:
        """
        Insert query optimization result
        
        Args:
            serial_number: Query serial number
            batch_id: Associated batch ID
            legacy_query: Original legacy query
            best_optimized_query: Best optimized query
            optimization_explanation: Explanation of optimization
            processing_status: Status (SUCCESS or FAILED)
            
        Returns:
            True if successful, False otherwise
        """
        try:
            if DEBUG_MODE:
                print(f"   💾 Storing result for query {serial_number}")
            
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO query_results 
                    (serial_number, batch_id, legacy_query, 
                     best_optimized_query, optimization_explanation, 
                     processing_status)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    serial_number,
                    batch_id,
                    legacy_query,
                    best_optimized_query,
                    optimization_explanation,
                    processing_status
                ))
                conn.commit()
            
            return True
        
        except Exception as e:
            print(f"❌ Query result insertion error: {e}")
            return False
    
    def get_batch_results(self, batch_id: str) -> List[Dict]:
        """
        Get all query results for a batch
        
        Args:
            batch_id: Batch identifier
            
        Returns:
            List of query result dictionaries
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT * FROM query_results 
                    WHERE batch_id = ?
                    ORDER BY serial_number
                """, (batch_id,))
                
                rows = cursor.fetchall()
                return [dict(row) for row in rows]
        
        except Exception as e:
            print(f"❌ Error fetching batch results: {e}")
            return []
    
    def get_query_result(self, batch_id: str, serial_number: int) -> Optional[Dict]:
        """
        Get specific query result
        
        Args:
            batch_id: Batch identifier
            serial_number: Query serial number
            
        Returns:
            Query result dictionary or None
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT * FROM query_results 
                    WHERE batch_id = ? AND serial_number = ?
                """, (batch_id, serial_number))
                
                row = cursor.fetchone()
                
                if row:
                    return dict(row)
                return None
        
        except Exception as e:
            print(f"❌ Error fetching query result: {e}")
            return None
    
    # ========================================================================
    # CHATBOT CONVERSATION MANAGEMENT
    # ========================================================================
    
    def save_chat_message(self, session_id: str, user_message: str, 
                         bot_response: str) -> bool:
        """
        Save chatbot conversation
        
        Args:
            session_id: Session identifier
            user_message: User's message
            bot_response: Bot's response
            
        Returns:
            True if successful, False otherwise
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO chatbot_conversations 
                    (session_id, user_message, bot_response)
                    VALUES (?, ?, ?)
                """, (session_id, user_message, bot_response))
                conn.commit()
            
            return True
        
        except Exception as e:
            print(f"❌ Chat save error: {e}")
            return False
    
    def get_chat_history(self, session_id: str, limit: int = 50) -> List[Dict]:
        """
        Get chat history for session
        
        Args:
            session_id: Session identifier
            limit: Maximum messages to return
            
        Returns:
            List of chat message dictionaries
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT * FROM chatbot_conversations 
                    WHERE session_id = ?
                    ORDER BY timestamp DESC
                    LIMIT ?
                """, (session_id, limit))
                
                rows = cursor.fetchall()
                return [dict(row) for row in reversed(rows)]
        
        except Exception as e:
            print(f"❌ Error fetching chat history: {e}")
            return []
    
    # ========================================================================
    # ANALYTICS & REPORTING
    # ========================================================================
    
    def get_statistics(self) -> Dict:
        """
        Get comprehensive database statistics
        
        Returns:
            Dictionary of statistics
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                
                # Total batches
                cursor.execute("SELECT COUNT(*) FROM batches")
                total_batches = cursor.fetchone()[0]
                
                # Total queries processed
                cursor.execute("SELECT COUNT(*) FROM query_results")
                total_queries = cursor.fetchone()[0]
                
                # Success rate
                cursor.execute("""
                    SELECT COUNT(*) FROM query_results 
                    WHERE processing_status = 'SUCCESS'
                """)
                successful_queries = cursor.fetchone()[0]
                
                # Average optimization time (if tracked)
                cursor.execute("""
                    SELECT 
                        AVG(julianday(created_at) - julianday(created_at)) * 24 * 60
                    FROM query_results
                """)
                
                # Recent activity
                cursor.execute("""
                    SELECT COUNT(*) FROM batches 
                    WHERE upload_time >= datetime('now', '-7 days')
                """)
                recent_batches = cursor.fetchone()[0]
                
                return {
                    'total_batches': total_batches,
                    'total_queries_processed': total_queries,
                    'successful_queries': successful_queries,
                    'failed_queries': total_queries - successful_queries,
                    'success_rate': (successful_queries / max(total_queries, 1)) * 100,
                    'recent_batches_7days': recent_batches
                }
        
        except Exception as e:
            print(f"❌ Error calculating statistics: {e}")
            return {}
    
    def cleanup_old_data(self, days_to_keep: int = 30) -> Tuple[int, int]:
        """
        Clean up old database records
        
        Args:
            days_to_keep: Number of days to keep data
            
        Returns:
            (batches_deleted, results_deleted)
        """
        try:
            if DEBUG_MODE:
                print(f"\n🧹 Cleaning up data older than {days_to_keep} days...")
            
            with self._get_connection() as conn:
                cursor = conn.cursor()
                
                # Delete old results
                cursor.execute("""
                    DELETE FROM query_results 
                    WHERE created_at < datetime('now', '-' || ? || ' days')
                """, (days_to_keep,))
                results_deleted = cursor.rowcount
                
                # Delete old batches
                cursor.execute("""
                    DELETE FROM batches 
                    WHERE upload_time < datetime('now', '-' || ? || ' days')
                """, (days_to_keep,))
                batches_deleted = cursor.rowcount
                
                conn.commit()
            
            if DEBUG_MODE:
                print(f"   ✅ Deleted {batches_deleted} batches, {results_deleted} results")
            
            return batches_deleted, results_deleted
        
        except Exception as e:
            print(f"❌ Cleanup error: {e}")
            return 0, 0
    
    def vacuum_database(self) -> bool:
        """
        Optimize database (VACUUM)
        
        Returns:
            True if successful
        """
        try:
            if DEBUG_MODE:
                print("\n🔧 Vacuuming database...")
            
            with self._get_connection() as conn:
                conn.execute("VACUUM")
            
            if DEBUG_MODE:
                print("   ✅ Database optimized")
            
            return True
        
        except Exception as e:
            print(f"❌ Vacuum error: {e}")
            return False
    
    def __del__(self):
        """Cleanup on deletion"""
        if self.connection:
            self.connection.close()
