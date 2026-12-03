from .memory import conn, cursor

def _commit():
    conn.commit()
    conn.close()


def migration():
    cursor.execute("CREATE TABLE IF NOT EXISTS conversation (chat_id BIGINT, question TEXT, answer TEXT)")
    _commit()

def store_data():
    # store the data
    
    pass