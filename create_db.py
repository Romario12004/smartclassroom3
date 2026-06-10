import pymysql
import os

try:
    connection = pymysql.connect(
        host='127.0.0.1',
        user='root',
        password='12345678',
    )
    with connection.cursor() as cursor:
        cursor.execute("CREATE DATABASE IF NOT EXISTS smart_classroom;")
        print("Database 'smart_classroom' ensured.")
    connection.commit()
    connection.close()
except Exception as e:
    print(f"Error creating database: {e}")
