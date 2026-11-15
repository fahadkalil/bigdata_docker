-- pgweb: title="Slots de replicação" description="Slots de replicação (ex.: usados pelo Debezium) e se estão ativos" host="*"
SELECT slot_name, plugin, slot_type, database, active, restart_lsn, confirmed_flush_lsn
FROM pg_replication_slots
ORDER BY slot_name;
