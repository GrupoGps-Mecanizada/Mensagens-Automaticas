# GPS Responde Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Adicionar o GPS Responde — bot de conversas guiadas por etapas via WhatsApp — ao sistema existente de alertas, sem alterar nenhum código existente.

**Architecture:** Um serviço FastAPI separado (`gps_responde_bot.py`) recebe webhooks do Evolution API, processa o fluxo de conversa e envia respostas. O Streamlit (`app.py`) ganha uma nova aba para gerenciar tópicos e configurações. Os dois serviços compartilham `respostas.json` via volume Docker.

**Tech Stack:** FastAPI, Uvicorn, Pytest, HTTPX, Python-dotenv, Requests, Streamlit (existente)

---

## Mapa de Arquivos

| Arquivo | Ação | Responsabilidade |
|---|---|---|
| `requirements.txt` | Modificar | Adicionar fastapi, uvicorn, pytest, httpx |
| `respostas.json` | Criar | Dados iniciais do GPS Responde (config + tópico PONTO) |
| `conversas_ativas.json` | Criar | Estado das conversas ativas (começa vazio) |
| `gps_storage.py` | Criar | load/save para respostas.json e conversas_ativas.json |
| `gps_responde_bot.py` | Criar | Servidor FastAPI: recebe webhook, processa fluxo, envia respostas |
| `Dockerfile.gps` | Criar | Imagem Docker para o serviço FastAPI (porta 8502) |
| `docker-compose.yml` | Modificar | Adicionar serviço gps-responde |
| `app.py` | Modificar | Adicionar aba GPS Responde com gerenciamento de tópicos |
| `tests/__init__.py` | Criar | Pacote de testes |
| `tests/test_gps_bot.py` | Criar | Testes do webhook e lógica de fluxo |

---

## Task 1: Dependências e infraestrutura de testes

**Files:**
- Modify: `requirements.txt`
- Create: `tests/__init__.py`

- [ ] **Step 1: Adicionar dependências ao requirements.txt**

Substituir o conteúdo de `requirements.txt` por:

```
requests>=2.31.0
schedule>=1.2.1
streamlit>=1.32.0
python-dotenv>=1.0.1
apscheduler>=3.10.1
fastapi>=0.111.0
uvicorn>=0.29.0
pytest>=8.2.0
httpx>=0.27.0
```

- [ ] **Step 2: Criar o pacote de testes**

Criar arquivo vazio `tests/__init__.py`.

- [ ] **Step 3: Instalar as novas dependências**

```bash
pip install fastapi uvicorn pytest httpx
```

Saída esperada: Successfully installed fastapi-... uvicorn-... pytest-... httpx-...

- [ ] **Step 4: Commit**

```bash
git add requirements.txt tests/__init__.py
git commit -m "chore: adiciona dependencias fastapi, uvicorn, pytest, httpx"
```

---

## Task 2: Dados iniciais e storage do GPS Responde

**Files:**
- Create: `respostas.json`
- Create: `conversas_ativas.json`
- Create: `gps_storage.py`

- [ ] **Step 1: Criar respostas.json com dados iniciais**

```json
{
  "config": {
    "bot_nome": "GPS Responde",
    "palavra_ativacao": "gps responde",
    "numero_notificacao": "5531999532405",
    "instancia": "meu-numero",
    "ativo": true,
    "mensagem_boas_vindas": "Olá! Bem-vindo ao *GPS Responde* 👋\nSobre o que você tem dúvida?\n\n{menu}\n\nDigite o número da opção desejada.",
    "mensagem_fallback": "Não entendi sua dúvida 😕\nVou encaminhar para o responsável. Aguarde!",
    "timeout_minutos": 30
  },
  "topicos": [
    {
      "id": 1,
      "nome": "Ponto",
      "subtopicos": [
        {
          "id": 1,
          "nome": "Horário ADM",
          "resposta": "O horário administrativo (ADM) é das 08h00 às 17h00, com 1 hora de almoço. Batidas obrigatórias: entrada, saída almoço, retorno almoço e saída."
        },
        {
          "id": 2,
          "nome": "Turno 16 horas",
          "resposta": "O turno de 16 horas funciona com escala 2x2: 2 dias trabalhados e 2 dias de folga. Batidas: entrada e saída. Duração do turno: 12h com 4h extras."
        },
        {
          "id": 3,
          "nome": "Turno 4x4",
          "resposta": "O turno 4x4 consiste em 4 dias trabalhados seguidos de 4 dias de folga. O horário é fixo por escala. Dúvidas sobre sua escala específica, consulte seu supervisor."
        }
      ]
    }
  ]
}
```

- [ ] **Step 2: Criar conversas_ativas.json vazio**

```json
{}
```

- [ ] **Step 3: Criar gps_storage.py**

```python
import json
import os

RESPOSTAS_FILE = "respostas.json"
CONVERSAS_FILE = "conversas_ativas.json"


def load_respostas():
    if not os.path.exists(RESPOSTAS_FILE):
        return {"config": {}, "topicos": []}
    with open(RESPOSTAS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_respostas(data):
    with open(RESPOSTAS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def load_conversas():
    if not os.path.exists(CONVERSAS_FILE):
        return {}
    with open(CONVERSAS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_conversas(data):
    with open(CONVERSAS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
```

- [ ] **Step 4: Commit**

```bash
git add respostas.json conversas_ativas.json gps_storage.py
git commit -m "feat: cria dados iniciais e storage do GPS Responde"
```

---

## Task 3: Testes de ativação e menu principal

**Files:**
- Create: `tests/test_gps_bot.py`

- [ ] **Step 1: Escrever os testes de ativação**

Criar `tests/test_gps_bot.py`:

```python
import json
import pytest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient


# Payload de webhook do Evolution API simulado
def make_webhook_payload(numero: str, texto: str, from_me: bool = False):
    return {
        "event": "messages.upsert",
        "instance": "meu-numero",
        "data": {
            "key": {
                "remoteJid": f"{numero}@s.whatsapp.net",
                "fromMe": from_me,
                "id": "test-id-123"
            },
            "message": {
                "conversation": texto
            },
            "messageType": "conversation"
        }
    }


@pytest.fixture(autouse=True)
def reset_conversas(tmp_path, monkeypatch):
    """Garante conversas_ativas.json limpo para cada teste."""
    conversas_file = tmp_path / "conversas_ativas.json"
    conversas_file.write_text("{}", encoding="utf-8")
    respostas_file = tmp_path / "respostas.json"
    respostas_file.write_text(json.dumps({
        "config": {
            "bot_nome": "GPS Responde",
            "palavra_ativacao": "gps responde",
            "numero_notificacao": "5531999532405",
            "instancia": "meu-numero",
            "ativo": True,
            "mensagem_boas_vindas": "Bem-vindo!\n\n{menu}",
            "mensagem_fallback": "Não entendi.",
            "timeout_minutos": 30
        },
        "topicos": [
            {
                "id": 1,
                "nome": "Ponto",
                "subtopicos": [
                    {"id": 1, "nome": "Horário ADM", "resposta": "Resposta ADM"},
                    {"id": 2, "nome": "Turno 16h", "resposta": "Resposta 16h"},
                    {"id": 3, "nome": "Turno 4x4", "resposta": "Resposta 4x4"}
                ]
            }
        ]
    }), encoding="utf-8")
    monkeypatch.setenv("CONVERSAS_FILE", str(conversas_file))
    monkeypatch.setenv("RESPOSTAS_FILE", str(respostas_file))


@pytest.fixture
def client():
    import gps_storage
    import importlib
    import gps_responde_bot
    importlib.reload(gps_storage)
    importlib.reload(gps_responde_bot)
    return TestClient(gps_responde_bot.app)


@patch("gps_responde_bot.enviar_mensagem")
def test_ativacao_exibe_menu(mock_enviar, client):
    """Mensagem 'gps responde' deve ativar o bot e exibir o menu."""
    payload = make_webhook_payload("5511888888888", "gps responde")
    response = client.post("/webhook", json=payload)
    assert response.status_code == 200
    mock_enviar.assert_called_once()
    args = mock_enviar.call_args[0]
    assert "Ponto" in args[1]


@patch("gps_responde_bot.enviar_mensagem")
def test_mensagem_aleatoria_ignorada(mock_enviar, client):
    """Mensagem sem palavra de ativação deve ser ignorada."""
    payload = make_webhook_payload("5511888888888", "oi tudo bem?")
    response = client.post("/webhook", json=payload)
    assert response.status_code == 200
    mock_enviar.assert_not_called()


@patch("gps_responde_bot.enviar_mensagem")
def test_mensagem_propria_ignorada(mock_enviar, client):
    """Mensagens enviadas pelo próprio bot devem ser ignoradas."""
    payload = make_webhook_payload("5511888888888", "gps responde", from_me=True)
    response = client.post("/webhook", json=payload)
    assert response.status_code == 200
    mock_enviar.assert_not_called()


@patch("gps_responde_bot.enviar_mensagem")
def test_ativacao_case_insensitive(mock_enviar, client):
    """Palavra de ativação deve funcionar em qualquer capitalização."""
    payload = make_webhook_payload("5511888888888", "GPS RESPONDE")
    response = client.post("/webhook", json=payload)
    assert response.status_code == 200
    mock_enviar.assert_called_once()
```

- [ ] **Step 2: Rodar os testes para confirmar que falham**

```bash
pytest tests/test_gps_bot.py -v
```

Saída esperada: `ModuleNotFoundError: No module named 'gps_responde_bot'` — confirma que o código ainda não existe.

- [ ] **Step 3: Commit dos testes**

```bash
git add tests/test_gps_bot.py
git commit -m "test: adiciona testes de ativacao do GPS Responde"
```

---

## Task 4: Implementar gps_responde_bot.py — ativação e menu

**Files:**
- Create: `gps_responde_bot.py`

- [ ] **Step 1: Criar gps_responde_bot.py com ativação e menu**

```python
import os
import json
import datetime
import requests
from fastapi import FastAPI, Request
from dotenv import load_dotenv
import gps_storage

load_dotenv()

app = FastAPI()

API_URL = os.getenv("SERVER_URL", "http://localhost:8080")
API_KEY = os.getenv("AUTHENTICATION_API_KEY", "")
RESPOSTAS_FILE = os.getenv("RESPOSTAS_FILE", "respostas.json")
CONVERSAS_FILE = os.getenv("CONVERSAS_FILE", "conversas_ativas.json")

# Sobrescreve os caminhos dos arquivos no módulo storage se definidos via env
gps_storage.RESPOSTAS_FILE = RESPOSTAS_FILE
gps_storage.CONVERSAS_FILE = CONVERSAS_FILE


def enviar_mensagem(numero: str, texto: str, instancia: str):
    url = f"{API_URL}/message/sendText/{instancia}"
    payload = {"number": numero, "text": texto}
    headers = {"apikey": API_KEY, "Content-Type": "application/json"}
    try:
        requests.post(url, json=payload, headers=headers, timeout=10)
    except Exception as e:
        print(f"[GPS Responde] Erro ao enviar mensagem: {e}")


def montar_menu_principal(topicos: list) -> str:
    linhas = []
    for i, t in enumerate(topicos, start=1):
        linhas.append(f"{i}️⃣ {t['nome']}")
    return "\n".join(linhas)


def montar_submenu(subtopicos: list) -> str:
    linhas = []
    for i, s in enumerate(subtopicos, start=1):
        linhas.append(f"{i}️⃣ {s['nome']}")
    linhas.append("0️⃣ Voltar")
    return "\n".join(linhas)


def sessao_expirada(ultimo_contato: str, timeout_minutos: int) -> bool:
    ultimo = datetime.datetime.fromisoformat(ultimo_contato)
    agora = datetime.datetime.now()
    return (agora - ultimo).total_seconds() > timeout_minutos * 60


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

    # Ignorar eventos que não são mensagens
    if body.get("event") not in ("messages.upsert", "MESSAGES_UPSERT"):
        return {"status": "ignored"}

    data = body.get("data", {})
    key = data.get("key", {})

    # Ignorar mensagens enviadas pelo próprio bot
    if key.get("fromMe"):
        return {"status": "ignored"}

    remote_jid = key.get("remoteJid", "")

    # Ignorar mensagens de grupos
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
    palavra_ativacao = config.get("palavra_ativacao", "gps responde").lower().strip()
    timeout_minutos = config.get("timeout_minutos", 30)

    conversas = gps_storage.load_conversas()
    conversa = conversas.get(numero)

    # Verificar expiração de sessão
    if conversa and sessao_expirada(conversa["ultimo_contato"], timeout_minutos):
        del conversas[numero]
        gps_storage.save_conversas(conversas)
        conversa = None

    # Sem conversa ativa: verificar palavra de ativação
    if not conversa:
        if palavra_ativacao not in texto.lower():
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

    # Atualizar timestamp
    conversas[numero]["ultimo_contato"] = datetime.datetime.now().isoformat()

    etapa = conversa.get("etapa")

    if etapa == "menu_principal":
        processar_menu_principal(numero, texto, topicos, config, instancia, conversas)
    elif etapa == "subtopico":
        processar_subtopico(numero, texto, topicos, config, instancia, conversas)

    gps_storage.save_conversas(conversas)
    return {"status": "ok"}


def processar_menu_principal(numero, texto, topicos, config, instancia, conversas):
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
    mensagem = f"Sobre *{topico['nome']}*, qual sua dúvida?\n\n{submenu}"
    enviar_mensagem(numero, mensagem, instancia)

    conversas[numero]["etapa"] = "subtopico"
    conversas[numero]["topico_id"] = topico["id"]


def processar_subtopico(numero, texto, topicos, config, instancia, conversas):
    topico_id = conversas[numero].get("topico_id")
    topico = next((t for t in topicos if t["id"] == topico_id), None)

    if not topico:
        _fallback(numero, texto, config, instancia)
        return

    if texto.strip() == "0":
        # Voltar ao menu principal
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
    resposta = sub["resposta"]
    rodape = "\n─────────────────\nDigite 0️⃣ para voltar ou envie *gps responde* para reiniciar."
    enviar_mensagem(numero, resposta + rodape, instancia)


def _fallback(numero, texto, config, instancia):
    mensagem_fallback = config.get("mensagem_fallback", "Não entendi sua dúvida.")
    enviar_mensagem(numero, mensagem_fallback, instancia)

    numero_notificacao = config.get("numero_notificacao", "")
    if numero_notificacao:
        notificacao = f"📩 *GPS Responde — Dúvida não reconhecida*\nNúmero: {numero}\nMensagem: '{texto}'"
        enviar_mensagem(numero_notificacao, notificacao, instancia)
```

- [ ] **Step 2: Rodar os testes**

```bash
pytest tests/test_gps_bot.py -v
```

Saída esperada:
```
tests/test_gps_bot.py::test_ativacao_exibe_menu PASSED
tests/test_gps_bot.py::test_mensagem_aleatoria_ignorada PASSED
tests/test_gps_bot.py::test_mensagem_propria_ignorada PASSED
tests/test_gps_bot.py::test_ativacao_case_insensitive PASSED
```

- [ ] **Step 3: Commit**

```bash
git add gps_responde_bot.py
git commit -m "feat: implementa ativacao e menu principal do GPS Responde"
```

---

## Task 5: Testes e implementação de navegação de tópicos e subtópicos

**Files:**
- Modify: `tests/test_gps_bot.py`

- [ ] **Step 1: Adicionar testes de navegação ao test_gps_bot.py**

Adicionar ao final de `tests/test_gps_bot.py`:

```python
@patch("gps_responde_bot.enviar_mensagem")
def test_escolha_topico_exibe_submenu(mock_enviar, client):
    """Após ativar, digitar '1' deve exibir o submenu do Ponto."""
    # Ativar bot
    client.post("/webhook", json=make_webhook_payload("5511777777777", "gps responde"))
    mock_enviar.reset_mock()

    # Escolher tópico 1
    response = client.post("/webhook", json=make_webhook_payload("5511777777777", "1"))
    assert response.status_code == 200
    mock_enviar.assert_called_once()
    args = mock_enviar.call_args[0]
    assert "Horário ADM" in args[1]
    assert "Turno 16h" in args[1]
    assert "0️⃣ Voltar" in args[1]


@patch("gps_responde_bot.enviar_mensagem")
def test_escolha_subtopico_exibe_resposta(mock_enviar, client):
    """Após escolher tópico, digitar '1' deve exibir a resposta do subtópico."""
    client.post("/webhook", json=make_webhook_payload("5511666666666", "gps responde"))
    client.post("/webhook", json=make_webhook_payload("5511666666666", "1"))
    mock_enviar.reset_mock()

    response = client.post("/webhook", json=make_webhook_payload("5511666666666", "1"))
    assert response.status_code == 200
    mock_enviar.assert_called_once()
    args = mock_enviar.call_args[0]
    assert "Resposta ADM" in args[1]


@patch("gps_responde_bot.enviar_mensagem")
def test_digitar_zero_volta_ao_menu(mock_enviar, client):
    """Digitar '0' no submenu deve voltar ao menu principal."""
    client.post("/webhook", json=make_webhook_payload("5511555555555", "gps responde"))
    client.post("/webhook", json=make_webhook_payload("5511555555555", "1"))
    mock_enviar.reset_mock()

    response = client.post("/webhook", json=make_webhook_payload("5511555555555", "0"))
    assert response.status_code == 200
    mock_enviar.assert_called_once()
    args = mock_enviar.call_args[0]
    assert "Ponto" in args[1]


@patch("gps_responde_bot.enviar_mensagem")
def test_opcao_invalida_aciona_fallback(mock_enviar, client):
    """Opção inválida deve acionar fallback e notificar o dono."""
    client.post("/webhook", json=make_webhook_payload("5511444444444", "gps responde"))
    mock_enviar.reset_mock()

    response = client.post("/webhook", json=make_webhook_payload("5511444444444", "texto invalido"))
    assert response.status_code == 200
    assert mock_enviar.call_count == 2  # fallback + notificação ao dono
    calls = [c[0] for c in mock_enviar.call_args_list]
    numeros_chamados = [c[0] for c in calls]
    assert "5531999532405" in numeros_chamados
```

- [ ] **Step 2: Rodar todos os testes**

```bash
pytest tests/test_gps_bot.py -v
```

Saída esperada: todos os 8 testes PASSED.

- [ ] **Step 3: Commit**

```bash
git add tests/test_gps_bot.py
git commit -m "test: adiciona testes de navegacao, subtopico, fallback e notificacao"
```

---

## Task 6: Dockerfile.gps e atualização do docker-compose

**Files:**
- Create: `Dockerfile.gps`
- Modify: `docker-compose.yml`

- [ ] **Step 1: Criar Dockerfile.gps**

```dockerfile
FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip3 install -r requirements.txt

COPY . .

EXPOSE 8502

ENTRYPOINT ["uvicorn", "gps_responde_bot:app", "--host", "0.0.0.0", "--port", "8502"]
```

- [ ] **Step 2: Adicionar serviço gps-responde ao docker-compose.yml**

Adicionar antes do bloco `networks:` no final do `docker-compose.yml`:

```yaml
  gps-responde:
    build:
      context: .
      dockerfile: Dockerfile.gps
    container_name: gps_responde
    restart: always
    ports:
      - "8502:8502"
    env_file:
      - .env
    environment:
      - SERVER_URL=http://evolution-api:8080
    volumes:
      - ./respostas.json:/app/respostas.json
      - ./conversas_ativas.json:/app/conversas_ativas.json
    networks:
      - evolution-net
    depends_on:
      - evolution-api
```

- [ ] **Step 3: Commit**

```bash
git add Dockerfile.gps docker-compose.yml
git commit -m "feat: adiciona Dockerfile.gps e servico gps-responde no docker-compose"
```

---

## Task 7: Nova aba GPS Responde no Streamlit

**Files:**
- Modify: `app.py`

- [ ] **Step 1: Adicionar import de gps_storage no topo do app.py**

Após a linha `import storage`, adicionar:

```python
import gps_storage
```

- [ ] **Step 2: Envolver o conteúdo existente do app.py em uma aba**

Logo após as linhas:
```python
st.title("📱 Agendador de Mensagens do WhatsApp")
st.markdown("Integração com **Evolution API**")
```

Adicionar:
```python
aba_agendador, aba_gps = st.tabs(["📅 Agendador de Mensagens", "🤖 GPS Responde"])
```

- [ ] **Step 3: Indentar apenas o bloco `# Interface Principal` dentro de `with aba_agendador:`**

Apenas o bloco `# Interface Principal` (a partir de `col1, col2 = st.columns([1, 1])` até o final do arquivo) deve ser envolvido em:

```python
with aba_agendador:
    # Interface Principal
    col1, col2 = st.columns([1, 1])
    # ... (todo o conteúdo existente de col1 e col2, mantendo a indentação relativa)
```

**O que NÃO mover** (permanece no nível superior fora de qualquer aba):
- `st.sidebar.*` (renderiza na barra lateral independente de abas)
- Definições de funções (`enviar_mensagem_grupo`, `sync_scheduler`)
- Setup do scheduler (`get_scheduler`, `sync_scheduler()`)
- Inicialização de estado (`st.session_state`)

- [ ] **Step 4: Adicionar a aba GPS Responde após o bloco `with aba_agendador:`**

```python
with aba_gps:
    st.header("🤖 GPS Responde")
    st.markdown("Configure o bot de dúvidas automáticas para seus colaboradores.")

    dados_gps = gps_storage.load_respostas()
    config_gps = dados_gps.get("config", {})
    topicos_gps = dados_gps.get("topicos", [])

    col_config, col_topicos = st.columns([1, 1])

    with col_config:
        st.subheader("⚙️ Configuração Geral")
        with st.form("gps_config_form"):
            bot_nome = st.text_input("Nome do bot", value=config_gps.get("bot_nome", "GPS Responde"))
            palavra_ativacao = st.text_input("Palavra de ativação", value=config_gps.get("palavra_ativacao", "gps responde"))
            numero_notificacao = st.text_input("Seu número (notificações)", value=config_gps.get("numero_notificacao", ""), placeholder="Ex: 5531999532405")
            instancia_gps = st.text_input("Instância Evolution API", value=config_gps.get("instancia", instance_name))
            msg_boas_vindas = st.text_area("Mensagem de boas-vindas", value=config_gps.get("mensagem_boas_vindas", ""), height=100, help="Use {menu} para inserir a lista de tópicos.")
            msg_fallback = st.text_area("Mensagem de fallback", value=config_gps.get("mensagem_fallback", ""), height=80)
            timeout_min = st.number_input("Timeout da sessão (minutos)", min_value=5, max_value=120, value=config_gps.get("timeout_minutos", 30))
            ativo_gps = st.toggle("Bot ativo", value=config_gps.get("ativo", True))

            if st.form_submit_button("Salvar Configuração"):
                dados_gps["config"] = {
                    "bot_nome": bot_nome,
                    "palavra_ativacao": palavra_ativacao.lower().strip(),
                    "numero_notificacao": numero_notificacao,
                    "instancia": instancia_gps,
                    "ativo": ativo_gps,
                    "mensagem_boas_vindas": msg_boas_vindas,
                    "mensagem_fallback": msg_fallback,
                    "timeout_minutos": timeout_min
                }
                gps_storage.save_respostas(dados_gps)
                st.success("Configuração salva!")
                st.rerun()

    with col_topicos:
        st.subheader("📋 Tópicos de Dúvidas")

        for idx_t, topico in enumerate(topicos_gps):
            with st.expander(f"📌 {topico['nome']}", expanded=True):
                for idx_s, sub in enumerate(topico["subtopicos"]):
                    sub_col1, sub_col2 = st.columns([3, 1])
                    with sub_col1:
                        st.markdown(f"**{idx_s + 1}. {sub['nome']}**")
                        nova_resposta = st.text_area(
                            "Resposta",
                            value=sub["resposta"],
                            key=f"resposta_{topico['id']}_{sub['id']}",
                            height=80,
                            label_visibility="collapsed"
                        )
                        if nova_resposta != sub["resposta"]:
                            dados_gps["topicos"][idx_t]["subtopicos"][idx_s]["resposta"] = nova_resposta
                            gps_storage.save_respostas(dados_gps)
                    with sub_col2:
                        if st.button("🗑️", key=f"del_sub_{topico['id']}_{sub['id']}"):
                            dados_gps["topicos"][idx_t]["subtopicos"].pop(idx_s)
                            gps_storage.save_respostas(dados_gps)
                            st.rerun()

                st.markdown("---")
                with st.form(f"novo_sub_{topico['id']}"):
                    novo_sub_nome = st.text_input("Nome do subtópico", key=f"nome_sub_{topico['id']}")
                    novo_sub_resp = st.text_area("Resposta completa", key=f"resp_sub_{topico['id']}", height=100)
                    if st.form_submit_button("+ Adicionar Subtópico"):
                        if novo_sub_nome and novo_sub_resp:
                            novo_id = max((s["id"] for s in topico["subtopicos"]), default=0) + 1
                            dados_gps["topicos"][idx_t]["subtopicos"].append({
                                "id": novo_id,
                                "nome": novo_sub_nome,
                                "resposta": novo_sub_resp
                            })
                            gps_storage.save_respostas(dados_gps)
                            st.success("Subtópico adicionado!")
                            st.rerun()

                if st.button(f"🗑️ Remover tópico '{topico['nome']}'", key=f"del_top_{topico['id']}"):
                    dados_gps["topicos"].pop(idx_t)
                    gps_storage.save_respostas(dados_gps)
                    st.rerun()

        st.markdown("---")
        with st.form("novo_topico_form"):
            novo_topico_nome = st.text_input("Nome do novo tópico")
            if st.form_submit_button("+ Novo Tópico"):
                if novo_topico_nome:
                    novo_id_t = max((t["id"] for t in topicos_gps), default=0) + 1
                    dados_gps["topicos"].append({
                        "id": novo_id_t,
                        "nome": novo_topico_nome,
                        "subtopicos": []
                    })
                    gps_storage.save_respostas(dados_gps)
                    st.success(f"Tópico '{novo_topico_nome}' criado!")
                    st.rerun()
```

- [ ] **Step 5: Rodar o Streamlit localmente para verificar**

```bash
streamlit run app.py
```

Verificar manualmente:
- A aba "📅 Agendador de Mensagens" mostra o conteúdo original sem alterações
- A aba "🤖 GPS Responde" exibe a configuração e os tópicos do PONTO
- Salvar configuração persiste no `respostas.json`
- Adicionar/remover subtópico funciona

- [ ] **Step 6: Commit**

```bash
git add app.py
git commit -m "feat: adiciona aba GPS Responde na interface Streamlit"
```

---

## Task 8: Configurar webhook no Evolution API

**Files:** nenhum (configuração via API)

- [ ] **Step 1: Subir os serviços Docker**

```bash
docker-compose up -d --build gps-responde
```

Saída esperada: container `gps_responde` em status `Up`.

- [ ] **Step 2: Confirmar que o endpoint está acessível**

```bash
curl -X GET http://localhost:8502/docs
```

Saída esperada: HTML da documentação Swagger do FastAPI.

- [ ] **Step 3: Configurar webhook no Evolution API via Manager (http://localhost:8081)**

Acessar o Evolution Manager → Instância `meu-numero` → Webhook:
- URL: `http://gps-responde:8502/webhook`
- Eventos habilitados: `MESSAGES_UPSERT`
- Salvar.

Alternativa via curl:
```bash
curl -X POST http://localhost:8080/webhook/set/meu-numero \
  -H "apikey: sua-chave-aqui-123456" \
  -H "Content-Type: application/json" \
  -d '{
    "url": "http://gps-responde:8502/webhook",
    "webhook_by_events": false,
    "webhook_base64": false,
    "events": ["MESSAGES_UPSERT"]
  }'
```

- [ ] **Step 4: Testar enviando "gps responde" para o número**

Enviar a mensagem `gps responde` pelo WhatsApp para o número configurado.
Resultado esperado: bot responde com o menu de tópicos.

- [ ] **Step 5: Commit final**

```bash
git add .
git commit -m "feat: GPS Responde completo — bot de conversas automaticas para colaboradores"
```

---

## Resumo dos Commits

1. `chore: adiciona dependencias fastapi, uvicorn, pytest, httpx`
2. `feat: cria dados iniciais e storage do GPS Responde`
3. `test: adiciona testes de ativacao do GPS Responde`
4. `feat: implementa ativacao e menu principal do GPS Responde`
5. `test: adiciona testes de navegacao, subtopico, fallback e notificacao`
6. `feat: adiciona Dockerfile.gps e servico gps-responde no docker-compose`
7. `feat: adiciona aba GPS Responde na interface Streamlit`
8. `feat: GPS Responde completo — bot de conversas automaticas para colaboradores`
