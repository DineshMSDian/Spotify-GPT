from utils.database import DatabaseUtil
from dotenv import load_dotenv
import os

load_dotenv()

DB_URL = os.getenv('DATABASE_URL')

db_connection = DatabaseUtil(DB_URL)

context = db_connection.schema_details('spotify_listening')
print(context)

with open('schema_info_xontext.txt', 'w') as f:
    f.write(context)