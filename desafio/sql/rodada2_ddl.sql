-- =====================================================================================
-- CORRIDA DE DADOS: DELIVERY  |  RODADA 2
--
-- Como usar (no terminal da sua máquina):
--   docker exec -it flink-jobmanager ./bin/sql-client.sh -i /opt/desafio/sql/rodada2_ddl.sql
-- As tabelas abaixo ficam disponíveis na sessão do SQL Client. Depois escreva o seu
-- pipeline (veja desafio/modelo_pipeline.sql) e envie com:  -f /opt/desafio/<seu_arquivo>.sql
--
-- RODADA 2 ("caos"): o fluxo agora traz mais duplicatas, mais desordem, um campo novo (`canal`)
-- e mensagens malformadas. Releia o edital.
--
-- Você NÃO deve alterar o formato da tabela de saída (eventos_limpos):
-- a correção automática lê exatamente estes nomes de colunas.
-- =====================================================================================

-- O sink de arquivos só "fecha" os arquivos quando acontece um checkpoint.
SET 'execution.checkpointing.interval' = '10s';
SET 'parallelism.default' = '1';

-- -------------------------------------------------------------------------------------
-- ENTRADA: tópico Kafka com os eventos dos pedidos (JSON)
-- -------------------------------------------------------------------------------------
CREATE TABLE pedidos_eventos (
  event_id        STRING,
  pedido_id       STRING,
  tipo_evento     STRING,
  event_time      TIMESTAMP(3),
  restaurante_id  STRING,
  entregador_id   STRING,
  zona            STRING,
  valor           DOUBLE,
  proc_time AS PROCTIME()   -- hora de chegada ao Flink (útil para ordenar na deduplicação)
) WITH (
  'connector' = 'kafka',
  'topic' = 'pedidos_r2',
  'properties.bootstrap.servers' = 'kafka:9092',
  'properties.group.id' = 'grupo-r2',
  'scan.startup.mode' = 'earliest-offset',
  'format' = 'json',
  'json.timestamp-format.standard' = 'SQL',
  'json.ignore-parse-errors' = 'true'
);

-- -------------------------------------------------------------------------------------
-- SAÍDA: eventos válidos e únicos (um JSON por linha) no bucket "default" do Alarik
-- -------------------------------------------------------------------------------------
CREATE TABLE eventos_limpos (
  event_id        STRING,
  pedido_id       STRING,
  tipo_evento     STRING,
  event_time      TIMESTAMP(3),
  restaurante_id  STRING,
  entregador_id   STRING,
  zona            STRING,
  valor           DOUBLE
) WITH (
  'connector' = 'filesystem',
  'path' = 's3://default/resultado/r2/eventos_limpos',
  'format' = 'json',
  'json.timestamp-format.standard' = 'SQL',
  'sink.rolling-policy.file-size' = '16MB',
  'sink.rolling-policy.rollover-interval' = '30 s',
  'sink.rolling-policy.inactivity-interval' = '10 s',
  'sink.rolling-policy.check-interval' = '5 s'
);
