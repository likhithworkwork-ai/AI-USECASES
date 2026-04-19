# import sqlite3, pandas as pd, pathlib

# db_path = pathlib.Path(__file__).resolve().parents[0] / "outputs" / "conversations.db"
# print("Inspecting DB:", db_path)

# conn = sqlite3.connect(str(db_path))
# df = pd.read_sql_query("SELECT * FROM conversation_logs ORDER BY id LIMIT 100", conn)
# print("rows:", len(df))
# print(df[['id','session_id','actor','message_type','created_at']])
# if not df.empty:
#     print(df.loc[0, 'message'])
# conn.close()
import sqlite3, pathlib

db_path = pathlib.Path(__file__).resolve().parents[0] / "outputs" / "conversations.db"
print("db:", db_path, "exists:", db_path.exists())

if db_path.exists():
    conn = sqlite3.connect(db_path)
    rows = conn.execute("SELECT COUNT(*) FROM conversation_logs").fetchone()[0]
    print("rows:", rows)
    for r in conn.execute(
        "SELECT id, session_id, actor, message_type, substr(message,1,160), created_at "
        "FROM conversation_logs ORDER BY id DESC LIMIT 20"
    ):
        print(r)
    conn.close()