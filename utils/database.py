import psycopg
from psycopg import sql

class DatabaseUtil:

    def __init__(self, db_url):

        try:
            self.connection = psycopg.connect(db_url)

        except psycopg.Error as e:
            self.connection = None
            raise ConnectionError(f'Error Connecting to the database: {e}') from e

    def schema_details(self, table_name):

        if self.connection is None or self.connection.closed:
            raise ConnectionError('Database connection is not available')
        
        schema_info_context = ''
        schema_info_context = f'Database Schema: Public\n\nTable Name: {table_name}\n\n'

        with self.connection.cursor() as cursor:
            
            cursor.execute(
                """
                SELECT column_name, data_type, is_nullable
                FROM information_schema.columns
                WHERE table_schema = %s
                    AND table_name = %s
                ORDER BY ordinal_position
                """,
                ('public', table_name)
            )
            columns = cursor.fetchall()

            if not columns:
                raise ValueError(f'Table public.{table_name} was not found')
                
            for column_name, data_type, is_nullable in columns:

                schema_info_context = f'{schema_info_context} Column: {column_name}, Data Type: {data_type}, is_nullable = {is_nullable}\n'
                

            cursor.execute(
                sql.SQL('SELECT * FROM {}.{} LIMIT 5').format(sql.Identifier('public'), sql.Identifier(table_name))
            )
            sample_data = cursor.fetchall()
            schema_info_context = f'{schema_info_context}\nSample Data: \n'
            for row in sample_data:
                schema_info_context = f'{schema_info_context} {row}\n'

        return schema_info_context

    def close(self):
        if self.connection is not None and not self.connection.closed:
            self.connection.close()