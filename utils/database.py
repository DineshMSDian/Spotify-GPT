from datetime import date, datetime
from decimal import Decimal
import os
from urllib.parse import quote_plus
from dotenv import load_dotenv
import psycopg
from psycopg import sql

from database.configs import DB_NAME, DB_SCHEMA, TABLE_NAME

load_dotenv()


def get_wrapped_db_url() -> str:
    wrapped_url = os.getenv('WRAPPED_DATABASE_URL', '').strip()
    if wrapped_url:
        return wrapped_url

    user = quote_plus(os.getenv('USER', 'postgres'))
    password = quote_plus(os.getenv('PASSWORD', ''))
    host = os.getenv('HOST', 'localhost')
    port = os.getenv('PORT', '5432')
    return f'postgresql://{user}:{password}@{host}:{port}/{DB_NAME}'


def serialize_value(val):
    if isinstance(val, Decimal):
        return float(val)
    if isinstance(val, (datetime, date)):
        return val.isoformat()
    return val


class DatabaseUtil:

    def __init__(
        self,
        db_url: str | None = None,
        schema_name: str = DB_SCHEMA,
        table_name: str = TABLE_NAME,
    ):
        self.db_url = db_url or get_wrapped_db_url()
        self.schema_name = schema_name
        self.table_name = table_name
        try:
            self.connection = psycopg.connect(self.db_url)
        except psycopg.Error as e:
            self.connection = None
            raise ConnectionError(f'Error Connecting to the database: {e}') from e

    def _ensure_connection(self):
        if self.connection is None or self.connection.closed:
            self.connection = psycopg.connect(self.db_url)

    def schema_details(self, table_name: str | None = None) -> str:
        self._ensure_connection()
        target_table = table_name or self.table_name
        schema_info_context = f'Database Schema: {self.schema_name}\n\nTable Name: {self.schema_name}.{target_table}\n\n'

        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT column_name, data_type, is_nullable
                FROM information_schema.columns
                WHERE table_schema = %s
                    AND table_name = %s
                ORDER BY ordinal_position
                """,
                (self.schema_name, target_table),
            )
            columns = cursor.fetchall()

            if not columns:
                raise ValueError(f'Table {self.schema_name}.{target_table} was not found')

            for column_name, data_type, is_nullable in columns:
                schema_info_context += f'Column: {column_name}, Data Type: {data_type}, is_nullable = {is_nullable}\n'

            cursor.execute(
                sql.SQL('SELECT * FROM {}.{} LIMIT 5').format(
                    sql.Identifier(self.schema_name),
                    sql.Identifier(target_table),
                )
            )
            sample_data = cursor.fetchall()
            schema_info_context += '\nSample Data:\n'
            for row in sample_data:
                schema_info_context += f'{row}\n'

        return schema_info_context

    def execute_readonly(
        self,
        query: str,
        params: tuple | list | None = None,
        max_rows: int = 200,
    ) -> dict:
        self._ensure_connection()
        with self.connection.transaction():
            with self.connection.cursor() as cursor:
                cursor.execute('SET TRANSACTION READ ONLY')
                cursor.execute("SET LOCAL statement_timeout = '5000'")
                cursor.execute(query, params)
                columns = [desc.name for desc in cursor.description] if cursor.description else []
                raw_rows = cursor.fetchmany(max_rows) if cursor.description else []

        rows = [
            {col: serialize_value(val) for col, val in zip(columns, row)}
            for row in raw_rows
        ]
        return {
            'columns': columns,
            'rows': rows,
            'row_count': len(rows),
        }

    def close(self):
        if self.connection is not None and not self.connection.closed:
            self.connection.close()
