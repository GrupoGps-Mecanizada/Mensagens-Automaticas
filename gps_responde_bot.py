import os
import datetime
import requests
from fastapi import FastAPI, Request
from dotenv import load_dotenv
import gps_storage

load_dotenv()

app = FastAPI()

API_URL = os.getenv("SERVER_URL", "http://localhost:8080")
API_KEY = os.getenv("AUTHENTICATION_API_KEY", "")

# Permite override via variável de ambiente (usado nos testes)
gps_storage.RESPOSTAS_FILE = os.getenv("RESPOSTAS_FILE", gps_storage.RESPOSTAS_FILE)
gps_storage.CONVERSAS_FILE = os.getenv("CONVERSAS_FILE", gps_storage.CONVERSAS_FILE)


def enviar_mensagem(numero: str, texto: str, instancia: str):
    url = f"{API_URL}/message/sendText/{instancia}"
    payload = {"number": numero, "text": texto}
    headers = {"apikey": API_KEY, "Content-Type": "application/json"}
    try:
        requests.post(url, json=payload, headers=headers, timeout=10)
    except Exception as e:
        print(f"[GPS Responde] Erro ao enviar mensagem: {e}")


def montar_menu_principal(topicos: list) -> str:
    return "\n".join(f"{i}️⃣ {t['nome']}" for i, t in enumerate(topicos, start=1))


def montar_submenu(subtopicos: list) -> str:
    linhas = [f"{i}️⃣ {s['nome']}" for i, s in enumerate(subtopicos, start=1)]
    linhas.append("0️⃣ Voltar")
    return "\n".join(linhas)


def sessao_expirada(ultimo_contato: str, timeout_minutos: int) -> bool:
    ultimo = datetime.datetime.fromisoformat(ultimo_contato)
    return (datetime.datetime.now() - ultimo).total_seconds() > timeout_minutos * 60


def extrair_numero(remote_jid: str) -> str:
    return remote_jid.replace("@s.whatsapp.net", "").replace("@g.us", "")


def extrair_texto(data: dict) -> str:
    msg = data.get("message", {})
    return (
        msg.get("conversation")
        or msg.get("extendedTextMessage", {}).get("text")
        or ""
    ).strip()


@app.post("/webhook")
async def webhook(request: Request):
    body = await request.json()

    if body.get("event") not in ("messages.upsert", "MESSAGES_UPSERT"):
        return {"status": "ignored"}

    data = body.get("data", {})
    key = data.get("key", {})

    if key.get("fromMe"):
        return {"status": "ignored"}

    remote_jid = key.get("remoteJid", "")

    if "@g.us" in remote_jid:
        return {"status": "ignored"}

    numero = extrair_numero(remote_jid)
    texto = extrair_texto(data)

    if not texto:
        return {"status": "ignored"}

    dados = gps_storage.load_respostas()
    config = dados.get("config", {})
    topicos = dados.get("topicos", [])

    if not config.get("ativo", True):
        return {"status": "ignored"}

    instancia = config.get("instancia", "meu-numero")
    palavra_ativacao = config.get("palavra_ativacao", "").lower().strip()
    timeout_minutos = config.get("timeout_minutos", 30)

    conversas = gps_storage.load_conversas()
    conversa = conversas.get(numero)

    if conversa and sessao_expirada(conversa["ultimo_contato"], timeout_minutos):
        del conversas[numero]
        gps_storage.save_conversas(conversas)
        conversa = None

    if not conversa:
        # Se palavra_ativacao estiver vazia, responde qualquer mensagem
        if palavra_ativacao and palavra_ativacao not in texto.lower():
            return {"status": "ignored"}

        menu = montar_menu_principal(topicos)
        boas_vindas = config.get("mensagem_boas_vindas", "Bem-vindo!\n\n{menu}").replace("{menu}", menu)
        enviar_mensagem(numero, boas_vindas, instancia)

        conversas[numero] = {
            "etapa": "menu_principal",
            "topico_id": None,
            "ultimo_contato": datetime.datetime.now().isoformat()
        }
        gps_storage.save_conversas(conversas)
        return {"status": "ok"}

    conversas[numero]["ultimo_contato"] = datetime.datetime.now().isoformat()
    etapa = conversa.get("etapa")

    if etapa == "menu_principal":
        _processar_menu_principal(numero, texto, topicos, config, instancia, conversas)
    elif etapa == "subtopico":
        _processar_subtopico(numero, texto, topicos, config, instancia, conversas)

    gps_storage.save_conversas(conversas)
    return {"status": "ok"}


def _processar_menu_principal(numero, texto, topicos, config, instancia, conversas):
    try:
        escolha = int(texto.strip())
    except ValueError:
        _fallback(numero, texto, config, instancia)
        return

    if escolha < 1 or escolha > len(topicos):
        _fallback(numero, texto, config, instancia)
        return

    topico = topicos[escolha - 1]
    submenu = montar_submenu(topico["subtopicos"])
    enviar_mensagem(numero, f"Sobre *{topico['nome']}*, qual sua dúvida?\n\n{submenu}", instancia)
    conversas[numero]["etapa"] = "subtopico"
    conversas[numero]["topico_id"] = topico["id"]


def _processar_subtopico(numero, texto, topicos, config, instancia, conversas):
    topico_id = conversas[numero].get("topico_id")
    topico = next((t for t in topicos if t["id"] == topico_id), None)

    if not topico:
        _fallback(numero, texto, config, instancia)
        return

    if texto.strip() == "0":
        menu = montar_menu_principal(topicos)
        boas_vindas = config.get("mensagem_boas_vindas", "Bem-vindo!\n\n{menu}").replace("{menu}", menu)
        enviar_mensagem(numero, boas_vindas, instancia)
        conversas[numero]["etapa"] = "menu_principal"
        conversas[numero]["topico_id"] = None
        return

    try:
        escolha = int(texto.strip())
    except ValueError:
        _fallback(numero, texto, config, instancia)
        return

    subtopicos = topico["subtopicos"]
    if escolha < 1 or escolha > len(subtopicos):
        _fallback(numero, texto, config, instancia)
        return

    sub = subtopicos[escolha - 1]
    rodape = "\n─────────────────\nDigite 0️⃣ para voltar ou envie *gps responde* para reiniciar."
    enviar_mensagem(numero, sub["resposta"] + rodape, instancia)


def _fallback(numero, texto, config, instancia):
    enviar_mensagem(numero, config.get("mensagem_fallback", "Não entendi sua dúvida."), instancia)
    numero_notificacao = config.get("numero_notificacao", "")
    if numero_notificacao:
        notificacao = f"📩 *GPS Responde — Dúvida não reconhecida*\nNúmero: {numero}\nMensagem: '{texto}'"
        enviar_mensagem(numero_notificacao, notificacao, instancia)
