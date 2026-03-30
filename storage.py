import json
import os

STORAGE_FILE = "schedules.json"

def load_jobs():
    """Carrega os agendamentos do arquivo JSON."""
    if not os.path.exists(STORAGE_FILE):
        return []
    try:
        with open(STORAGE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print(f"Erro ao carregar agendamentos: {e}")
        return []

def save_jobs(jobs):
    """Salva os agendamentos no arquivo JSON."""
    try:
        with open(STORAGE_FILE, "w", encoding="utf-8") as f:
            json.dump(jobs, f, indent=4, ensure_ascii=False)
    except Exception as e:
        print(f"Erro ao salvar agendamentos: {e}")
