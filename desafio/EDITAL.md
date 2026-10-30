# Corrida de Dados: Delivery

Cada grupo (4 alunos) recebe um fluxo de eventos de pedidos de um app de delivery e precisa montar, com **Kafka + Flink + Alarik (S3)**, um pipeline que limpe os dados e responda perguntas de negócio. Um servidor corrige tudo automaticamente e o placar aparece ao vivo no projetor.

**Valendo 1 ponto extra na Prova Final** (faixas na seção "Pontuação").

## Cronograma

| Horário | Etapa |
|---|---|
| 19:35 a 19:50 | Briefing, formação dos grupos, subir as stacks, teste de fumaça |
| 19:50 a 20:45 | **Rodada 1** (submissões abertas até 20:45) |
| 20:45 a 21:00 | Intervalo (o professor confere a rodada 1) |
| 21:00 a 21:45 | **Rodada 2: caos** (submissões abertas até 21:45) + entrega da estratégia |
| 21:45 a 21:50 | Placar final |

Você pode submeter **várias vezes** em cada rodada (intervalo mínimo de 8 s). Vale a **melhor** submissão de cada rodada.

## Organização do grupo

- **Um computador por grupo: a "máquina oficial".** É nela que rodam Kafka, Flink e Alarik, que fica o `.env` com a chave do grupo e de onde sai a submissão. Os resultados ficam no Alarik daquela máquina, então **só ela dispara o fluxo (`desafio-gerador`) e submete**.
- Os outros integrantes trabalham em paralelo nos seus notebooks (escrevendo e revisando o SQL, lendo a documentação do Flink) e passam o SQL ao operador por chat ou arquivo compartilhado. Rodar a stack em outro notebook só para testar é permitido, mas nada oficial sai de lá.
- **Papéis sugeridos** (combinem um revezamento, por exemplo a cada 20 minutos):
    1. **Operador**: digita os comandos, sobe e cancela jobs no Flink, confere o Alarik e submete.
    2. **Deduplicação**: escreve e revisa a deduplicação (a parte central do desafio).
    3. **Validação**: traduz as regras de "evento válido" em condições do `WHERE` e testa com amostras do tópico.
    4. **Estratégia e conferência**: lê as dicas do servidor, acompanha o job no Flink e redige o `estrategia.txt`.

## 1. Preparação (uma vez)

```bash
# 1) Atualize os dois repositórios. Se o Alarik já rodou nesta máquina, comece limpo
#    (o "-v" apaga os dados guardados do Alarik)
cd bigdata_docker             && git pull
cd ../bigdata_datalake_docker && git pull && docker compose down -v

# 2) Configure o seu grupo (dados passados pelo professor)
cd ../bigdata_docker
cp desafio/.env.exemplo .env          # edite GRUPO_ID e CHAVE_GRUPO (o SERVIDOR_URL já vem preenchido)

# 3) Suba SÓ o que o desafio usa (a ordem importa: a rede é criada pela primeira stack)
docker compose up -d --pull=always kafka flink-jobmanager flink-taskmanager
cd ../bigdata_datalake_docker
docker compose up -d --pull=always

# 4) Teste de fumaça: o submeter consegue falar com o Alarik?
cd ../bigdata_docker
docker compose run --rm desafio-submeter --rodada 1 --dry-run
```

Interfaces: Flink http://localhost:8081 · Console do Alarik http://localhost:3000 (usuário/senha `alarik`/`alarik`).

## 2. O fluxo de dados

Tópico Kafka **`pedidos_r1`** (rodada 1) e **`pedidos_r2`** (rodada 2), mensagens JSON:

| Campo | Tipo | Observação |
|---|---|---|
| `event_id` | texto | identifica o evento (é a chave de deduplicação) |
| `pedido_id` | texto | um pedido gera de 2 a 4 eventos |
| `tipo_evento` | texto | `criado`, `aceito`, `saiu_para_entrega`, `entregue`, `cancelado` |
| `event_time` | timestamp | `yyyy-MM-dd HH:mm:ss.SSS`, sempre bem formado |
| `restaurante_id`, `zona` | texto | cada restaurante pertence a uma zona |
| `entregador_id` | texto | **pode ser nulo** (só existe a partir de `saiu_para_entrega`) |
| `valor` | número | valor do pedido |

Um pedido termina em `entregue` ou em `cancelado`, nunca nos dois. As tabelas do Flink para ler o tópico e gravar os resultados já estão prontas em `desafio/sql/rodada1_ddl.sql` e `rodada2_ddl.sql`.

### O que é um evento VÁLIDO

Uma mensagem é válida quando **todas** as condições valem:

1. é um JSON bem formado;
2. `event_id`, `pedido_id`, `tipo_evento`, `restaurante_id`, `zona` e `valor` estão presentes e não nulos (`entregador_id` e `event_time` não entram nesta regra);
3. `tipo_evento` é um dos cinco valores da tabela acima;
4. `valor >= 0`.

Todo o resto é lixo e **não** deve aparecer nos resultados.

### Como o fluxo se comporta

- **Duplicatas:** a mesma mensagem (mesmo `event_id` e mesmo conteúdo) pode chegar mais de uma vez, às vezes bem depois da primeira cópia. Mantenha uma só.
- **Desordem:** os eventos não chegam na ordem do `event_time`; o fluxo é um "vai e vem" de mensagens de pedidos diferentes misturados.
- **Rodada 2:** mais duplicatas, mais desordem, rajadas de volume, um campo novo (`canal`) e mensagens malformadas.

## 3. O que vocês entregam

Um conjunto de arquivos no bucket `default` do Alarik, gravado pelo **Flink** (JSON Lines):

| Saída | Caminho | Conteúdo |
|---|---|---|
| `eventos_limpos` | `s3://default/resultado/rN/eventos_limpos/` | eventos válidos e **únicos**, com as colunas da tabela de entrada (sem `proc_time`) |

(`N` = 1 ou 2.) Não mude os nomes das colunas da tabela de saída.

As perguntas de negócio são respondidas **pelo servidor** a partir do seu `eventos_limpos`, então erros de limpeza aparecem nas respostas. Vocês não precisam calcular nada além da limpeza:

| | Pergunta |
|---|---|
| **Q1** | Total de pedidos únicos **entregues** por zona (`pedido_id` distintos com `tipo_evento = 'entregue'`) |
| **Q2** | Faturamento por restaurante: soma de `valor` dos eventos `entregue` em `eventos_limpos` |
| **Q3** | Tempo médio de entrega por zona, em minutos: média de (`event_time` do `entregue` − `event_time` do `criado`) dos pedidos entregues |
| **Q4** | Taxa de cancelamento por zona: pedidos cancelados distintos ÷ pedidos criados distintos |

## 4. Passo a passo de cada rodada

1. **Escreva o pipeline.** Copie `desafio/modelo_pipeline.sql` para `desafio/meu_pipeline_r1.sql` e preencha (validação e deduplicação).
2. **Suba o job** no Flink (as tabelas e o modelo estão em `/opt/desafio`, pasta compartilhada com o contêiner):
   ```bash
   docker exec -it flink-jobmanager ./bin/sql-client.sh \
       -i /opt/desafio/sql/rodada1_ddl.sql -f /opt/desafio/meu_pipeline_r1.sql
   ```
3. **Dispare os dados** (quando o professor liberar a rodada):
   ```bash
   docker compose run --rm desafio-gerador --rodada 1
   ```
4. **Espere o job terminar de gravar** (cerca de 20 s depois do fim do fluxo: checkpoint) e **submeta**:
   ```bash
   docker compose run --rm desafio-submeter --rodada 1
   ```
   O resultado mostra os pontos, o que faltou/sobrou e dicas. Corrija e repita.

**Para repetir a rodada com um pipeline corrigido:** cancele o job antigo no Flink (http://localhost:8081), apague a saída com `docker compose run --rm desafio-submeter --rodada 1 --limpar-saida`, suba o job novo (o tópico continua com os dados e o Flink lê desde o início). Só use `desafio-gerador --recriar` se quiser reenviar o fluxo do zero.

### Dicas que economizam tempo

- Arquivos `.part-...inprogress` ainda estão sendo gravados. O Flink só os fecha em checkpoints (o `.sql` já configura 10 s).
- A deduplicação com `ROW_NUMBER()` precisa ordenar por um atributo de tempo. Ordenar por `event_time` gera updates e o sink de arquivos **não aceita**; ordenar por `proc_time` (a coluna já está na tabela) mantém só inserções.
- JSON malformado já é descartado pelo `json.ignore-parse-errors` da tabela de entrada. O resto da validação é com você.
- Q1 a Q4 dependem de os eventos `criado`, `entregue` e `cancelado` de cada pedido estarem em `eventos_limpos`. Um filtro agressivo demais custa pontos em várias perguntas, não só na limpeza.

## 5. Estratégia de deduplicação (texto curto)

Preencha `desafio/estrategia.txt` (até 5 linhas, três perguntas) e envie junto com a submissão da rodada 2:

```bash
docker compose run --rm desafio-submeter --rodada 2 --estrategia desafio/estrategia.txt
# ou só o texto:
docker compose run --rm desafio-submeter --so-estrategia desafio/estrategia.txt
```

## 6. Pontuação

Cada rodada vale **100 pontos**, calculados pelo servidor:

| Parte | Pontos |
|---|---|
| Limpeza: completude (20) + sem duplicatas (10) + sem lixo (10) | 40 |
| Q1, Q2, Q3 e Q4 (15 cada, proporcional às chaves corretas) | 60 |

**Pontuação automática = 40% da rodada 1 + 60% da rodada 2.** O placar ordena por 90% da pontuação automática + 10% da nota da estratégia.

**Ponto extra na Prova Final** (pela pontuação automática):

| Pontuação automática | Ponto extra |
|---|---|
| 90 ou mais **e estratégia entregue** | 1,0 |
| 70 ou mais | 0,7 |
| 40 ou mais | 0,4 |
| Participou e submeteu | 0,2 |

## 7. Regras

- Cada grupo usa só a **sua** `CHAVE_GRUPO`. Os dados de cada grupo são diferentes, então copiar resultado de colega não funciona.
- Os resultados devem ser produzidos por um **job do Flink** (o professor pode conferir os jobs na interface do Flink). Escrever arquivos à mão no Alarik, ou calcular fora do Flink, zera a rodada.
- Se o servidor ou o túnel cair, avise: existe um plano B com o fluxo em arquivo (`desafio-gerador --arquivo`).
