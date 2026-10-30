-- TESTE DE FUMAÇA (professor, antes da aula): o Flink consegue gravar no Alarik?
--   docker exec -it flink-jobmanager ./bin/sql-client.sh -f /opt/desafio/sql/teste_s3.sql
-- Depois confira no Console do Alarik (http://localhost:3000): bucket "default", pasta resultado/teste/
-- deve ter 1 ou mais arquivos part-* (sem o ponto na frente) com 20 linhas JSON no total.
SET 'execution.checkpointing.interval' = '5s';

CREATE TEMPORARY TABLE origem (id INT, nome STRING) WITH (
  'connector' = 'datagen', 'number-of-rows' = '20', 'rows-per-second' = '10',
  'fields.id.kind' = 'sequence', 'fields.id.start' = '1', 'fields.id.end' = '20',
  'fields.nome.length' = '8'
);

CREATE TEMPORARY TABLE destino (id INT, nome STRING) WITH (
  'connector' = 'filesystem',
  'path' = 's3://default/resultado/teste',
  'format' = 'json',
  'sink.rolling-policy.inactivity-interval' = '5 s',
  'sink.rolling-policy.check-interval' = '2 s'
);

INSERT INTO destino SELECT id, nome FROM origem;
