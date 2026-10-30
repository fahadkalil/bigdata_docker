-- =====================================================================================
-- MODELO DO PIPELINE (copie para desafio/meu_pipeline_r1.sql e edite; faça outro para a R2)
--
-- Pré-requisito: as tabelas pedidos_eventos e eventos_limpos vêm do arquivo
-- desafio/sql/rodadaN_ddl.sql (carregado com a opção -i do SQL Client).
--
-- Execução:
--   docker exec -it flink-jobmanager ./bin/sql-client.sh \
--       -i /opt/desafio/sql/rodada1_ddl.sql \
--       -f /opt/desafio/meu_pipeline_r1.sql
--
-- Acompanhe o job em http://localhost:8081
--
-- As respostas de negócio (Q1 a Q4) são calculadas pelo servidor a partir do seu
-- eventos_limpos: quanto mais limpo estiver, mais pontos você faz.
-- =====================================================================================

-- 1) VALIDAÇÃO: quais mensagens do tópico NÃO devem entrar nos resultados?
--    (releia a seção "O que é um evento válido" do EDITAL)
CREATE TEMPORARY VIEW validos AS
SELECT event_id, pedido_id, tipo_evento, event_time, restaurante_id, entregador_id, zona, valor, proc_time
FROM pedidos_eventos
WHERE /* ESCREVA AQUI as condições de validade */ TRUE;

-- 2) DEDUPLICAÇÃO: o mesmo event_id pode chegar várias vezes. Fique com UMA ocorrência.
--    Dica: ROW_NUMBER() OVER (PARTITION BY ... ORDER BY <atributo de tempo>) e filtrar rn = 1.
CREATE TEMPORARY VIEW unicos AS
SELECT event_id, pedido_id, tipo_evento, event_time, restaurante_id, entregador_id, zona, valor
FROM validos;   -- <<< troque pela sua deduplicação

-- 3) SAÍDA
INSERT INTO eventos_limpos
SELECT event_id, pedido_id, tipo_evento, event_time, restaurante_id, entregador_id, zona, valor
FROM unicos;
