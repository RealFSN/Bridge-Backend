import mysql.connector
from mysql.connector import pooling
from config import settings

try:
    db_conn_pool = pooling.MySQLConnectionPool(
        pool_name="sl_pool",
        pool_size=10,
        pool_reset_session=True,
        host=settings.db_host,
        user=settings.db_user,
        password=settings.db_password,
        database=settings.db_name
    )
    print("MySQL Connection Pool initialized successfully.")
except mysql.connector.Error as err:
    print(f"Error creating connection pool: {err}")
    raise

def get_db_connection():
    try:
        return db_conn_pool.get_connection()
    except mysql.connector.PoolError:
        print("Error: No database connections available in the pool.")
        return None

def execute_query(query, params=None, fetch=None):
    conn = get_db_connection()
    if conn is None:
        return None

    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(query, params or ())
        if fetch:
            result = cursor.fetchall()
        else:
            conn.commit()
            result = cursor.rowcount

        return result
    except mysql.connector.Error as err:
        print(f"Query Error: {err}")
        return None
    finally:
        if conn.is_connected():
            conn.close()


# ... (all your pooling and get_db_connection code above) ...

if __name__ == "__main__":
    print("--- Testing Database via execute_query ---")

    # Test 1: Simple Connection Check
    print("Checking connection...")
    db_version = execute_query("SELECT VERSION() as version", fetch=True)

    if db_version:
        print(f"✅ Success! MySQL Version: {db_version[0]['version']}")

        # Test 2: Checking the ASL_Models table
        print("Checking ASL_Models table...")
        models = execute_query("SELECT LanguageID, ModelPath FROM sign_language", fetch=True)

        if models is not None:
            print(f"✅ Found {len(models)} models in the database:")
            for m in models:
                print(f"   - {m['LanguageID']}: {m['ModelPath']}")
        else:
            print("❌ Query failed or table does not exist.")

    else:
        print("❌ Could not connect. Check your .env file and MySQL status.")


