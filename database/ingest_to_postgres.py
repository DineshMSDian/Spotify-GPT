import os
from dotenv import load_dotenv
import psycopg

from database.data_ingestion import load_files, preprocessing
from database.postgres_schema import INSERT_INTO_POSTGRES

load_dotenv()
database_url: str = os.getenv('DATABASE_URL') # pyright: ignore[reportAssignmentType]

def ingest_data(df):
    print('\n#3 : Entered the ingestion Pipeline, lets squeeze the data and feed postgres')
    with psycopg.connect(database_url) as conn:
        with conn.cursor() as cursor:

            for row in df.itertuples(index=False, name=None):
                cursor.execute(INSERT_INTO_POSTGRES, row)

        conn.commit()
    print('<Data Ingestion Cmpleted, Postgres is healthy now!>')

def execute_pipeline():

    df = load_files()
    df = preprocessing(df)
    ingest_data(df)






if __name__ == '__main__':
    execute_pipeline()
