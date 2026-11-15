-- pgweb: title="Tabelas das publications" description="Tabelas (e colunas) incluídas em cada publication" host="*"
SELECT pubname, schemaname, tablename, attnames, rowfilter
FROM pg_publication_tables
ORDER BY pubname, schemaname, tablename;
