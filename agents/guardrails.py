import re
import sqlglot
from sqlglot import exp

from database.configs import DB_SCHEMA, TABLE_NAME

FORBIDDEN_TYPES = tuple(
    t for t in (
        getattr(exp, 'Insert', None),
        getattr(exp, 'Update', None),
        getattr(exp, 'Delete', None),
        getattr(exp, 'Drop', None),
        getattr(exp, 'Create', None),
        getattr(exp, 'Alter', None),
        getattr(exp, 'Command', None),
        getattr(exp, 'Grant', None),
        getattr(exp, 'Revoke', None),
        getattr(exp, 'Merge', None),
        getattr(exp, 'Transaction', None),
        getattr(exp, 'Commit', None),
        getattr(exp, 'Rollback', None),
    ) if t is not None
)

FORBIDDEN_KEYWORDS = re.compile(
    r'\b(INSERT|UPDATE|DELETE|DROP|TRUNCATE|ALTER|CREATE|GRANT|REVOKE|COPY|EXECUTE|CALL|VACUUM|MERGE)\b',
    re.IGNORECASE,
)


def clean_sql(raw_sql: str) -> str:
    text = (raw_sql or '').strip()
    if text.startswith('```'):
        text = re.sub(r'^```(?:sql)?\s*', '', text, flags=re.IGNORECASE)
        text = re.sub(r'\s*```$', '', text)
    return text.strip().rstrip(';').strip()


def validate_sql_safety(raw_sql: str) -> tuple[bool, str, str]:
    cleaned = clean_sql(raw_sql)
    if not cleaned:
        return False, cleaned, 'SQL query is empty.'

    if ';' in re.sub(r"'[^']*'", '', cleaned):
        return False, cleaned, 'Multiple SQL statements are not allowed.'

    no_strings = re.sub(r"'[^']*'", "''", cleaned)
    if '--' in no_strings or '/*' in no_strings:
        return False, cleaned, 'SQL comments are not allowed in generated queries.'

    keyword_match = FORBIDDEN_KEYWORDS.search(no_strings)
    if keyword_match:
        return False, cleaned, f'Forbidden SQL keyword detected: {keyword_match.group(1).upper()}.'

    try:
        parsed = sqlglot.parse(cleaned, read='postgres')
    except Exception as exc:
        return False, cleaned, f'SQL syntax error: {exc}'

    if len(parsed) != 1 or parsed[0] is None:
        return False, cleaned, 'Only a single SELECT statement is allowed.'

    stmt = parsed[0]
    if not isinstance(stmt, exp.Select):
        return False, cleaned, 'Only read-only SELECT statements are allowed.'

    for node in stmt.walk():
        if isinstance(node, FORBIDDEN_TYPES):
            return False, cleaned, f'Disallowed SQL operation: {type(node).__name__}.'

    cte_names = {
        cte.alias_or_name.lower()
        for cte in stmt.find_all(exp.CTE)
        if cte.alias_or_name
    }

    expected_schema = DB_SCHEMA.lower()
    expected_table = TABLE_NAME.lower()

    tables = list(stmt.find_all(exp.Table))
    if not tables:
        return False, cleaned, f'Query must read from {DB_SCHEMA}.{TABLE_NAME}.'

    for tbl in tables:
        tbl_name = (tbl.name or '').lower()
        tbl_schema = (tbl.db or '').lower()

        if not tbl_schema and tbl_name in cte_names:
            continue

        if tbl_schema != expected_schema or tbl_name != expected_table:
            return (
                False,
                cleaned,
                f'Only {DB_SCHEMA}.{TABLE_NAME} may be queried; found {tbl_schema or "<default>"}.{tbl_name}.',
            )

    return True, cleaned, 'Query passed safety validation.'
