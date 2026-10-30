#!/usr/bin/env python3
"""
Corrida de Dados: Delivery  |  SUBMISSÃO

Lê do seu Alarik os arquivos gravados pelo Flink e os envia ao servidor do professor,
que corrige e devolve a pontuação.

    docker compose run --rm desafio-submeter --rodada 1
    docker compose run --rm desafio-submeter --rodada 2 --estrategia desafio/estrategia.txt
    docker compose run --rm desafio-submeter --rodada 1 --dry-run     # só confere os arquivos, não envia
    docker compose run --rm desafio-submeter --so-estrategia desafio/estrategia.txt
"""
import argparse
import os
import sys

import requests


def cliente_s3():
    import boto3
    from botocore.config import Config
    return boto3.client(
        "s3",
        endpoint_url=os.environ.get("ALARIK_ENDPOINT", "http://alarik:8080"),
        aws_access_key_id=os.environ.get("ALARIK_ACCESS_KEY", "ALARIKDESAFIO0000001"),
        aws_secret_access_key=os.environ.get("ALARIK_SECRET_KEY", "alarikdesafio-secret-key-0000000000000001"),
        region_name=os.environ.get("ALARIK_REGION", "us-east-1"),
        config=Config(signature_version="s3v4", s3={"addressing_style": "path"},
                      retries={"max_attempts": 3}),
    )


def listar_objetos(s3, bucket: str, prefixo: str):
    try:
        pag = s3.get_paginator("list_objects_v2")
        for pagina in pag.paginate(Bucket=bucket, Prefix=prefixo):
            for o in pagina.get("Contents", []):
                yield o["Key"]
    except Exception as e:                       # noqa: BLE001  (fallback para ListObjects v1)
        print(f"  (list_objects_v2 falhou: {e}; tentando v1)")
        marcador = ""
        while True:
            r = s3.list_objects(Bucket=bucket, Prefix=prefixo, Marker=marcador)
            conteudo = r.get("Contents", [])
            for o in conteudo:
                yield o["Key"]
            if not r.get("IsTruncated") or not conteudo:
                break
            marcador = conteudo[-1]["Key"]


def ler_pasta(s3, bucket: str, prefixo: str):
    """Concatena os arquivos finalizados. Retorna (texto, n_arquivos, n_ocultos)."""
    partes, arquivos, ocultos = [], 0, 0
    for chave in sorted(listar_objetos(s3, bucket, prefixo)):
        nome = chave.rsplit("/", 1)[-1]
        if nome.startswith(".") or nome.startswith("_"):
            ocultos += 1                          # arquivo ainda em escrita (inprogress)
            continue
        corpo = s3.get_object(Bucket=bucket, Key=chave)["Body"].read().decode("utf-8", errors="replace")
        partes.append(corpo if corpo.endswith("\n") or not corpo else corpo + "\n")
        arquivos += 1
    return "".join(partes), arquivos, ocultos


def imprimir_resultado(r: dict):
    l = r["limpeza"]
    print(f"\n=== Rodada {r['rodada']}: {r['pontos']} pontos (melhor da rodada: {r['melhor_da_rodada']}) ===")
    print(f"  Limpeza ({l['pontos']}/40): {l['corretos']}/{l['esperados']} eventos corretos | "
          f"{l['faltando']} faltando | {l['duplicatas']} duplicados | {l['invalidos']} inválidos")
    for q in ("q1", "q2", "q3", "q4"):
        print(f"  {q.upper()}: {r[q]['acertos']}/{r[q]['total']} chaves corretas")
    for d in r.get("dicas", []):
        print(f"  dica: {d}")
    if r.get("estrategia_registrada"):
        print("  estratégia: registrada.")


def main():
    ap = argparse.ArgumentParser(description="Envia o resultado do seu pipeline para correção.")
    ap.add_argument("--rodada", type=int, choices=[1, 2])
    ap.add_argument("--estrategia", help="arquivo de texto com a sua estratégia de deduplicação")
    ap.add_argument("--so-estrategia", metavar="ARQUIVO", help="envia somente a estratégia")
    ap.add_argument("--dry-run", action="store_true", help="só lista e conta os arquivos do Alarik")
    ap.add_argument("--limpar-saida", action="store_true",
                    help="apaga resultado/r<N>/ do Alarik (use antes de rodar um job novo; cancele o antigo antes)")
    a = ap.parse_args()

    grupo = os.environ.get("GRUPO_ID", "").strip()
    chave = os.environ.get("CHAVE_GRUPO", "").strip()
    servidor = os.environ.get("SERVIDOR_URL", "").strip().rstrip("/")
    bucket = os.environ.get("ALARIK_BUCKET", "default")
    if not (grupo and chave and servidor) and not a.dry_run:
        sys.exit("Defina GRUPO_ID, CHAVE_GRUPO e SERVIDOR_URL no arquivo .env (veja desafio/.env.exemplo).")

    headers = {"X-Chave": chave}
    if a.so_estrategia:
        texto = open(a.so_estrategia, encoding="utf-8").read()
        r = requests.post(f"{servidor}/estrategia", json={"grupo": grupo, "estrategia": texto},
                          headers=headers, timeout=60)
        print(r.status_code, r.json() if r.headers.get("content-type", "").startswith("application/json") else r.text)
        return
    if not a.rodada:
        sys.exit("Informe --rodada 1 ou 2.")

    s3 = cliente_s3()
    base = f"resultado/r{a.rodada}"
    if a.limpar_saida:
        try:
            chaves = list(listar_objetos(s3, bucket, f"{base}/"))
            for i in range(0, len(chaves), 500):
                s3.delete_objects(Bucket=bucket, Delete={"Objects": [{"Key": k} for k in chaves[i:i + 500]]})
        except Exception as e:                    # noqa: BLE001
            sys.exit(f"Não consegui limpar {base}/ no Alarik: {e}")
        print(f"Removidos {len(chaves)} objetos de {base}/. Agora você pode iniciar um job novo.")
        return
    try:
        eventos, n_ev, oc_ev = ler_pasta(s3, bucket, f"{base}/eventos_limpos/")
    except Exception as e:                        # noqa: BLE001
        sys.exit(f"Não consegui ler o Alarik ({os.environ.get('ALARIK_ENDPOINT', 'http://alarik:8080')}): {e}\n"
                 f"Confira se a stack do bigdata_datalake_docker está no ar e as chaves ALARIK_* no .env.")

    print(f"Lido do Alarik (bucket '{bucket}'):")
    print(f"  {base}/eventos_limpos: {n_ev} arquivos, {len(eventos.splitlines())} linhas")
    if oc_ev:
        print(f"  ATENÇÃO: {oc_ev} arquivo(s) ainda em escrita (.inprogress). "
              f"Espere o próximo checkpoint e rode de novo para não enviar resultado incompleto.")
    if a.dry_run:
        return

    estrategia = open(a.estrategia, encoding="utf-8").read() if a.estrategia else None
    try:
        r = requests.post(f"{servidor}/submeter", headers=headers, timeout=180, json={
            "grupo": grupo, "rodada": a.rodada, "eventos_limpos": eventos,
            "estrategia": estrategia})
    except requests.RequestException as e:
        sys.exit(f"Não consegui falar com o servidor do professor ({servidor}): {e}")
    if r.status_code != 200:
        try:
            detalhe = r.json().get("detail", r.text)
        except ValueError:
            detalhe = r.text[:300]
        sys.exit(f"Servidor respondeu {r.status_code}: {detalhe}")
    imprimir_resultado(r.json())


if __name__ == "__main__":
    main()
