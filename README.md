## Multi Container Docker para Pipeline em Big Data

    Web User Interface      | Host      | Port
    ------------------------|-----------|---------
    Flink Dashboard         | localhost | 8081
    Mongo Express (mongodb) | localhost | 8082
    Kafbat (Kafka)          | localhost | 8085    
    pgweb (postgres)        | localhost | 8084        
    Redis Insight (valkey)  | localhost | 5540
    RabbitMQ Management     | localhost | 15672
    
    Service                | Host          | Port
    -----------------------|---------------|-------------        
    Kafka                  | kafka         | 9092  (tcp)
    RabbitMQ               | rabbitmq      | 5672  (amqp)
    MongoDB                | mongo         | 27017 (tcp)
    Valkey (redis)         | valkey        | 6379  (tcp)
    PostgreSQL             | postgres      | 5432  (tcp)
    Kafka Connect          | kafka-connect | 8083  (tcp)

### Docker Image modificada do Apache Flink 1.20.0

- [https://hub.docker.com/r/fahadkalil/my-flink](https://hub.docker.com/r/fahadkalil/my-flink)

#### Dentro do container 'flink-jobmanager'

- Python 3.11
- pyflink 1.20.0
- kafkacat
- Linux tools: nano / vim / less / gzip / zip / unzip / nc / curl / wget / ping
- JARs do Flink para: Connectors e Formats

### Flink + S3 (Alarik)

O Flink (jobmanager e taskmanager) vem com o plugin `flink-s3-fs-hadoop` habilitado e configurado para o
Alarik do repositório [bigdata_datalake_docker](https://github.com/fahadkalil/bigdata_datalake_docker)
(`s3.endpoint: http://alarik:8080`, *path style*, chaves definidas nos dois `docker-compose.yml`).
Para testar a gravação: `docker exec -it flink-jobmanager ./bin/sql-client.sh -f /opt/desafio/sql/teste_s3.sql`.
Suba a stack do `bigdata_docker` antes da do Alarik (a rede `bigdata_docker_default` é criada aqui).

### Desafio 2026/2 "Corrida de Dados: Delivery"

Competição em grupos (Kafka + Flink + Alarik). Veja o [edital](desafio/EDITAL.md).
Os serviços `desafio-gerador` e `desafio-submeter` usam o *profile* `desafio`, ou seja, **não** sobem com o
`docker compose up` normal; são executados sob demanda com `docker compose run --rm ...`.
Para o desafio, suba só o necessário: `docker compose up -d kafka flink-jobmanager flink-taskmanager`.

---

### Primeiro uso (ou instalação limpa)

    git clone https://github.com/fahadkalil/bigdata_docker.git
    cd bigdata_docker
    docker compose up -d --no-start --pull=always --force-recreate

### Atualizar repositório git + containers do Docker

    git pull
    docker compose up -d --no-start --remove-orphans --force-recreate

### ⚠️ Atualização completa: repositório git + imagens e containers do Docker ⚠️

    git pull
    docker compose up -d --no-start --remove-orphans --pull=always --force-recreate
    
