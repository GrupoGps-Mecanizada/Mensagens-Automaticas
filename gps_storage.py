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
