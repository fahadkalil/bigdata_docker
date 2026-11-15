-- pgweb: title="Publications" description="Publications (replicação lógica) e os eventos que cada uma publica" host="*"
SELECT pubname, puballtables, pubinsert, pubupdate, pubdelete, pubtruncate
FROM pg_publication
ORDER BY pubname;
