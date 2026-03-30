# GPS Responde — Design Spec
**Data:** 2026-03-30
**Projeto:** Mensagens-Automaticas (WhatsApp via Evolution API)

---

## Visão Geral

Adicionar ao sistema existente de alertas agendados uma nova funcionalidade chamada **GPS Responde**: um bot de conversas guiadas por etapas que responde dúvidas dos colaboradores via WhatsApp.

O sistema de alertas atual **não é alterado**. O GPS Responde é uma ramificação independente que roda em paralelo.

---

## Restrições e Decisões

| Decisão | Escolha |
|---|---|
| Número/instância | Mesmo número corporativo já usado para alertas |
| Ativação do bot | Palavra-chave: `gps responde` (case-insensitive) |
| Fluxo de conversa | Guiado por etapas com menu numerado |
| Fallback (não reconhecido) | Avisa colaborador + notifica o dono no mesmo número |
| Gerenciamento | Nova aba na interface Streamlit existente |
| Arquitetura | Webhook FastAPI separado + Streamlit compartilhando JSON |

---

## Arquitetura

```
┌─────────────────────────────────────────────────────┐
│                  docker-compose                      │
│                                                      │
│  [Evolution API :8080] ──webhook──► [GPS Responde   │
│         │                            FastAPI :8502]  │
│         │                                │           │
│  [Message Scheduler                  respostas.json  │
│   Streamlit :8501] ◄──gerencia──────────┘           │
└─────────────────────────────────────────────────────┘
```

### Novos arquivos

| Arquivo | Responsabilidade |
|---|---|
| `gps_responde_bot.py` | Servidor FastAPI, recebe webhook, gerencia fluxo de conversa, envia respostas |
| `respostas.json` | Fluxos de conversa cadastrados (tópicos, subtópicos, respostas) |
| `conversas_ativas.json` | Estado atual de cada conversa por número (expira em 30 min) |

### Arquivos modificados

| Arquivo | Alteração |
|---|---|
| `app.py` | Nova aba "GPS Responde" com interface de gerenciamento |
| `docker-compose.yml` | Novo serviço `gps-responde` (FastAPI :8502) |
| `requirements.txt` | Adicionar `fastapi`, `uvicorn` |
| `Dockerfile.gps` | Novo Dockerfile para o serviço FastAPI (baseado no Python slim, expõe porta 8502) |

---

## Fluxo de Conversa

### Ativação
O bot ignora todas as mensagens até receber a palavra-chave `gps responde`. A verificação é case-insensitive e ignora espaços extras.

### Fluxo principal
```
Colaborador: "gps responde"
Bot: "Olá! Bem-vindo ao *GPS Responde* 👋
     Sobre o que você tem dúvida?

     1️⃣ Ponto

     Digite o número da opção desejada."

Colaborador: "1"
Bot: "Sobre *Ponto*, qual sua dúvida?

     1️⃣ Horário ADM
     2️⃣ Turno 16 horas
     3️⃣ Turno 4x4

     0️⃣ Voltar"

Colaborador: "2"
Bot: [Resposta completa sobre Turno 16 horas cadastrada no painel]
     "─────────────────
     Digite 0️⃣ para voltar ao menu ou
     envie *gps responde* para reiniciar."
```

### Fallback (opção não reconhecida)
```
Colaborador: "não sei o que fazer"
Bot: "Não entendi sua dúvida 😕
     Vou encaminhar para o responsável.
     Aguarde!"

[Bot envia notificação para o número do dono]:
"📩 GPS Responde — Dúvida não reconhecida
 Número: 5511999999999
 Mensagem: 'não sei o que fazer'"
```

### Expiração de sessão
- Se o colaborador não responder em **30 minutos**, o estado da conversa é zerado
- Na próxima mensagem, o bot ignora (aguarda nova ativação com `gps responde`)

---

## Estrutura de Dados

### `respostas.json`
```json
{
  "config": {
    "bot_nome": "GPS Responde",
    "palavra_ativacao": "gps responde",
    "numero_notificacao": "5511999999999",
    "instancia": "meu-numero",
    "ativo": true,
    "mensagem_boas_vindas": "Olá! Bem-vindo ao *GPS Responde* 👋\nSobre o que você tem dúvida?",
    "mensagem_fallback": "Não entendi sua dúvida 😕\nVou encaminhar para o responsável. Aguarde!",
    "timeout_minutos": 30
  },
  "topicos": [
    {
      "id": 1,
      "nome": "Ponto",
      "emoji": "1️⃣",
      "subtopicos": [
        {
          "id": 1,
          "nome": "Horário ADM",
          "resposta": "O horário administrativo é..."
        },
        {
          "id": 2,
          "nome": "Turno 16 horas",
          "resposta": "O turno de 16 horas funciona da seguinte forma..."
        },
        {
          "id": 3,
          "nome": "Turno 4x4",
          "resposta": "O turno 4x4 consiste em..."
        }
      ]
    }
  ]
}
```

### `conversas_ativas.json`
```json
{
  "5511999999999": {
    "etapa": "subtopico",
    "topico_id": 1,
    "ultimo_contato": "2026-03-30T10:00:00"
  }
}
```

Valores possíveis de `etapa`:
- `"menu_principal"` — colaborador ativou o bot, aguardando escolha de tópico
- `"subtopico"` — colaborador escolheu um tópico, aguardando escolha de subtópico (`topico_id` preenchido)

Conversas sem estado (não ativadas) não aparecem no arquivo.

---

## Interface Streamlit — Nova Aba GPS Responde

### Layout (duas colunas)

**Coluna esquerda — Configuração Geral**
- Nome do bot
- Palavra de ativação (padrão: `gps responde`)
- Seu número para notificações
- Mensagem de boas-vindas (editável)
- Mensagem de fallback (editável)
- Timeout de sessão em minutos
- Toggle Ativar/Desativar

**Coluna direita — Gerenciamento de Fluxos**
```
📋 Tópicos Cadastrados
├── 📌 PONTO
│   ├── 1. Horário ADM       [Editar] [Remover]
│   ├── 2. Turno 16 horas    [Editar] [Remover]
│   └── 3. Turno 4x4         [Editar] [Remover]
│   └── [+ Subtópico]
└── [+ Novo Tópico]
```

Alterações são salvas em `respostas.json` imediatamente. O bot usa as respostas atualizadas sem reiniciar.

---

## Serviço FastAPI (`gps_responde_bot.py`)

### Endpoint principal
```
POST /webhook
```
Recebe o payload do webhook do Evolution API com a mensagem recebida.

### Lógica de processamento
1. Extrair número do remetente e texto da mensagem
2. Ignorar mensagens de grupos (apenas conversas diretas)
3. Ignorar mensagens do próprio número (evitar loop)
4. Verificar se há conversa ativa para o número (e se não expirou)
5. Se não há conversa ativa: verificar se a mensagem contém a palavra de ativação
6. Se ativado: mostrar menu principal e salvar estado
7. Se em conversa: processar opção digitada e avançar no fluxo
8. Se opção inválida: fallback + notificar dono

### Envio de mensagens
Reutiliza a mesma lógica do `app.py` (POST para `/message/sendText/{instancia}` do Evolution API).

---

## docker-compose — Novo Serviço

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

O webhook deve ser configurado no Evolution API apontando para `http://gps-responde:8502/webhook`.

---

## Configuração do Webhook no Evolution API

Após subir o serviço, configurar via API ou Manager:
- URL: `http://gps-responde:8502/webhook`
- Eventos: `MESSAGES_UPSERT` (mensagens recebidas)
- Instância: a mesma usada nos alertas

---

## Fora do Escopo (versão inicial)

- Múltiplos idiomas
- Histórico de conversas com relatórios
- Integração com banco de dados (JSON é suficiente)
- Autenticação de colaboradores
- Suporte a imagens/documentos nas respostas
