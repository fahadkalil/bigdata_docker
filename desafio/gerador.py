#!/usr/bin/env python3
"""
Corrida de Dados: Delivery  |  GERADOR (replayer)

Baixa do servidor do professor o fluxo de mensagens da SUA rodada e o publica no Kafka
(tópico pedidos_r1 ou pedidos_r2). Rode dentro da rede Docker:

    docker compose run --rm desafio-gerador --rodada 1

Opções:
    --turbo      ignora as pausas de ritmo (envia tudo de uma vez)
    --recriar    apaga e recria o tópico antes de enviar (recomeçar a rodada do zero)
    --arquivo F  usa um arquivo de fluxo já baixado (plano B, se o servidor estiver fora do ar)
"""
import argparse
import os
import sys
import time

import requests


def interpretar_fluxo(texto: str):
    """Converte o texto do fluxo em eventos:
       ("msg", chave|None, payload) | ("pausa", ms)."""
    for linha in texto.splitlines():
        if not linha:
            continue
        if linha.startswith("#PAUSA "):
            yield ("pausa", int(linha.split()[1]))
        elif linha.startswith("#"):
            continue
        else:
            chave, _, payload = linha.partition("\t")
            yield ("msg", chave or None, payload)


def baixar_fluxo(servidor: str, grupo: str, chave: str, rodada: int) -> str:
    url = f"{servidor.rstrip('/')}/rodada/{rodada}/fluxo"
    try:
        r = requests.get(url, params={"grupo": grupo}, headers={"X-Chave": chave}, timeout=60)
    except requests.RequestException as e:
        sys.exit(f"Não consegui falar com o servidor do professor ({servidor}): {e}")
    if r.status_code != 200:
        try:
            detalhe = r.json().get("detail", r.text)
        except ValueError:
            detalhe = r.text[:200]
        sys.exit(f"Servidor respondeu {r.status_code}: {detalhe}")
    return r.text


def preparar_topico(bootstrap: str, topico: str, recriar: bool):
    from kafka import KafkaConsumer
    from kafka.admin import KafkaAdminClient, NewTopic
    from kafka.errors import TopicAlreadyExistsError

    admin = KafkaAdminClient(bootstrap_servers=bootstrap)
    try:
        if recriar and topico in admin.list_topics():
            admin.delete_topics([topico])
            for _ in range(30):                       # espera a exclusão concluir
                time.sleep(1)
                if topico not in admin.list_topics():
                    break
        if topico not in admin.list_topics():
            for _ in range(15):
                try:
                    admin.create_topics([NewTopic(name=topico, num_partitions=3, replication_factor=1)])
                    break
                except TopicAlreadyExistsError:
                    break
                except Exception:                      # exclusão ainda propagando
                    time.sleep(1)
    finally:
        admin.close()

    cons = KafkaConsumer(bootstrap_servers=bootstrap)
    try:
        parts = cons.partitions_for_topic(topico) or set()
        from kafka import TopicPartition
        tps = [TopicPartition(topico, p) for p in parts]
        ocupado = sum(cons.end_offsets(tps).values()) if tps else 0
    finally:
        cons.close()
    if ocupado and not recriar:
        sys.exit(f"O tópico {topico} já contém {ocupado} mensagens. Reenviar duplicaria tudo. "
                 f"Para recomeçar do zero use --recriar (cancele antes o seu job no Flink).")


def publicar(eventos, bootstrap: str, topico: str, turbo: bool):
    from kafka import KafkaProducer
    prod = KafkaProducer(bootstrap_servers=bootstrap, acks="all", linger_ms=20, retries=5)
    if not (prod.partitions_for(topico) or []):
        sys.exit(f"Não encontrei partições para o tópico {topico}.")
    enviadas = 0
    t0 = time.time()
    for ev in eventos:
        if ev[0] == "msg":
            prod.send(topico, key=ev[1].encode() if ev[1] else None, value=ev[2].encode("utf-8"))
            enviadas += 1
            if enviadas % 2000 == 0:
                print(f"  ... {enviadas} mensagens enviadas")
        elif ev[0] == "pausa":
            if not turbo:
                prod.flush()
                time.sleep(ev[1] / 1000)
    prod.flush()
    prod.close()
    return enviadas, time.time() - t0


def main():
    ap = argparse.ArgumentParser(description="Publica no Kafka o fluxo da rodada.")
    ap.add_argument("--rodada", type=int, required=True, choices=[1, 2])
    ap.add_argument("--turbo", action="store_true")
    ap.add_argument("--recriar", action="store_true")
    ap.add_argument("--arquivo")
    a = ap.parse_args()

    grupo = os.environ.get("GRUPO_ID", "").strip()
    chave = os.environ.get("CHAVE_GRUPO", "").strip()
    servidor = os.environ.get("SERVIDOR_URL", "").strip()
    bootstrap = os.environ.get("KAFKA_BOOTSTRAP", "kafka:9092")
    if not a.arquivo and not (grupo and chave and servidor):
        sys.exit("Defina GRUPO_ID, CHAVE_GRUPO e SERVIDOR_URL no arquivo .env (veja desafio/.env.exemplo).")

    if a.arquivo:
        texto = open(a.arquivo, encoding="utf-8").read()
    else:
        print(f"Baixando o fluxo da rodada {a.rodada} do grupo {grupo}...")
        texto = baixar_fluxo(servidor, grupo, chave, a.rodada)

    topico = f"pedidos_r{a.rodada}"
    preparar_topico(bootstrap, topico, a.recriar)
    print(f"Publicando em {topico} ({'turbo' if a.turbo else 'com pausas de ritmo'})...")
    n, seg = publicar(interpretar_fluxo(texto), bootstrap, topico, a.turbo)
    print(f"Pronto: {n} mensagens enviadas em {seg:.0f}s.")
    print("Aguarde o Flink terminar de gravar (uns 20 s após o fim do fluxo: checkpoint) e então rode a submissão:")
    print(f"  docker compose run --rm desafio-submeter --rodada {a.rodada}")


if __name__ == "__main__":
    main()
