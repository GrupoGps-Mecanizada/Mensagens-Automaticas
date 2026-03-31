import json
import pytest
from unittest.mock import patch
from fastapi.testclient import TestClient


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
    import importlib
    import gps_storage
    import gps_responde_bot
    importlib.reload(gps_storage)
    importlib.reload(gps_responde_bot)
    return TestClient(gps_responde_bot.app)


@patch("gps_responde_bot.enviar_mensagem")
def test_ativacao_exibe_menu(mock_enviar, client):
    payload = make_webhook_payload("5511888888888", "gps responde")
    response = client.post("/webhook", json=payload)
    assert response.status_code == 200
    mock_enviar.assert_called_once()
    args = mock_enviar.call_args[0]
    assert "Ponto" in args[1]


@patch("gps_responde_bot.enviar_mensagem")
def test_mensagem_aleatoria_ignorada(mock_enviar, client):
    payload = make_webhook_payload("5511888888888", "oi tudo bem?")
    response = client.post("/webhook", json=payload)
    assert response.status_code == 200
    mock_enviar.assert_not_called()


@patch("gps_responde_bot.enviar_mensagem")
def test_mensagem_propria_ignorada(mock_enviar, client):
    payload = make_webhook_payload("5511888888888", "gps responde", from_me=True)
    response = client.post("/webhook", json=payload)
    assert response.status_code == 200
    mock_enviar.assert_not_called()


@patch("gps_responde_bot.enviar_mensagem")
def test_ativacao_case_insensitive(mock_enviar, client):
    payload = make_webhook_payload("5511888888888", "GPS RESPONDE")
    response = client.post("/webhook", json=payload)
    assert response.status_code == 200
    mock_enviar.assert_called_once()


@patch("gps_responde_bot.enviar_mensagem")
def test_escolha_topico_exibe_submenu(mock_enviar, client):
    client.post("/webhook", json=make_webhook_payload("5511777777777", "gps responde"))
    mock_enviar.reset_mock()

    response = client.post("/webhook", json=make_webhook_payload("5511777777777", "1"))
    assert response.status_code == 200
    mock_enviar.assert_called_once()
    args = mock_enviar.call_args[0]
    assert "Horário ADM" in args[1]
    assert "Turno 16h" in args[1]
    assert "0️⃣ Voltar" in args[1]


@patch("gps_responde_bot.enviar_mensagem")
def test_escolha_subtopico_exibe_resposta(mock_enviar, client):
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
    client.post("/webhook", json=make_webhook_payload("5511444444444", "gps responde"))
    mock_enviar.reset_mock()

    response = client.post("/webhook", json=make_webhook_payload("5511444444444", "texto invalido"))
    assert response.status_code == 200
    assert mock_enviar.call_count == 2
    calls = [c[0] for c in mock_enviar.call_args_list]
    numeros_chamados = [c[0] for c in calls]
    assert "5531999532405" in numeros_chamados
