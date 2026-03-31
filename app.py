import streamlit as st
import requests
import time
from dotenv import load_dotenv
import os
import datetime
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger
import storage
import gps_storage

# Carregar configurações do .env
load_dotenv()

API_URL = os.getenv("SERVER_URL", "http://localhost:8080")
API_KEY = os.getenv("AUTHENTICATION_API_KEY", "")

st.set_page_config(page_title="Agendador WhatsApp", page_icon="📱", layout="wide")

st.title("📱 Agendador de Mensagens do WhatsApp")
st.markdown("Integração com **Evolution API**")

# Sidebar
st.sidebar.header("🔧 Configuração da Instância")
instance_name = st.sidebar.text_input("Nome da Instância", value="meu-numero", help="O mesmo nome criado no Evolution Manager")

# Função para enviar a mensagem
def enviar_mensagem_grupo(instancia, group_id, mensagem):
    url = f"{API_URL}/message/sendText/{instancia}"
    payload = {
        "number": group_id,
        "text": mensagem
    }
    headers = {
        "apikey": API_KEY,
        "Content-Type": "application/json"
    }

    try:
        response = requests.post(url, json=payload, headers=headers)
        response.raise_for_status()
        print(f"[{datetime.datetime.now()}] Mensagem enviada para {group_id}")
        return True, response.json()
    except Exception as e:
        print(f"[{datetime.datetime.now()}] Erro ao tentar enviar mensagem: {str(e)}")
        return False, str(e)

# --- Scheduler Setup ---
@st.cache_resource
def get_scheduler():
    scheduler = BackgroundScheduler()
    scheduler.start()
    return scheduler

scheduler = get_scheduler()

# Função para sincronizar o APScheduler com os JOBS salvos
def sync_scheduler():
    # Remover todos os jobs atuais para não ter duplicidade após sync
    for job in scheduler.get_jobs():
        scheduler.remove_job(job.id)

    jobs = storage.load_jobs()
    for job in jobs:
        if not job.get('active', True):
            continue

        try:
            job_id = str(job['id'])
            time_parts = job['time'].split(':')
            hour = int(time_parts[0])
            minute = int(time_parts[1])

            if job['type'] == 'daily':
                scheduler.add_job(
                    enviar_mensagem_grupo,
                    trigger=CronTrigger(hour=hour, minute=minute),
                    args=[instance_name, job['group'], job['message']],
                    id=job_id,
                    name=job['message'][:20],
                    replace_existing=True
                )
            elif job['type'] == 'weekly':
                # days no formato 'mon,tue,wed'
                days_str = ",".join(job['days'])
                scheduler.add_job(
                    enviar_mensagem_grupo,
                    trigger=CronTrigger(day_of_week=days_str, hour=hour, minute=minute),
                    args=[instance_name, job['group'], job['message']],
                    id=job_id,
                    name=job['message'][:20],
                    replace_existing=True
                )
            elif job['type'] == 'once':
                run_date = f"{job['date']} {job['time']}:00"
                scheduler.add_job(
                    enviar_mensagem_grupo,
                    trigger=DateTrigger(run_date=run_date),
                    args=[instance_name, job['group'], job['message']],
                    id=job_id,
                    name=job['message'][:20],
                    replace_existing=True
                )
        except Exception as e:
            print(f"Erro ao agendar job {job.get('id')}: {e}")

# Sincroniza logo no início
if 'scheduler_synced' not in st.session_state:
    sync_scheduler()
    st.session_state.scheduler_synced = True

# Inicializa o estado onde guardaremos as mensagens
if 'jobs' not in st.session_state:
    st.session_state.jobs = storage.load_jobs()

# Abas principais
aba_agendador, aba_gps = st.tabs(["📅 Agendador de Mensagens", "🤖 GPS Responde"])

with aba_agendador:
    # Interface Principal
    col1, col2 = st.columns([1, 1])

    with col1:
        st.header("📝 Nova Mensagem")
        target_group = st.text_input("ID do Grupo / Contato", placeholder="Ex: 120363xxxxxxx@g.us", help="Grupos terminam em @g.us / Contatos terminam em @s.whatsapp.net")
        message_text = st.text_area("Mensagem", height=150)

        st.markdown("---")
        st.subheader("🚀 Teste de Envio Rápido")
        if st.button("Testar Envio Agora"):
            if target_group and message_text:
                with st.spinner("Enviando..."):
                    success, result = enviar_mensagem_grupo(instance_name, target_group, message_text)
                    if success:
                        st.success("Mensagem enviada com sucesso!")
                    else:
                        st.error(f"Erro ao enviar: {result}")
            else:
                st.error("Preencha o ID do Grupo e a Mensagem para testar.")

        st.markdown("---")
        st.subheader("⏰ Agendamento")
        with st.form("new_message_form"):
            schedule_type = st.selectbox("Tipo de Agendamento", ["Diário", "Semanal (Dias da Semana)", "Data Única"])

            days_of_week = []
            target_date = None

            if schedule_type == "Semanal (Dias da Semana)":
                days_map = {"Segunda": "mon", "Terça": "tue", "Quarta": "wed", "Quinta": "thu", "Sexta": "fri", "Sábado": "sat", "Domingo": "sun"}
                selected_days = st.multiselect("Selecione os dias", list(days_map.keys()), default=list(days_map.keys()))
                days_of_week = [days_map[d] for d in selected_days]

            elif schedule_type == "Data Única":
                target_date = st.date_input("Selecione a data")

            schedule_time = st.time_input("Horário de Envio")
            submitted = st.form_submit_button("Criar Agendamento")

            if submitted:
                if target_group and message_text:
                    time_str = schedule_time.strftime("%H:%M")

                    new_job = {
                        "id": int(time.time()),
                        "group": target_group,
                        "message": message_text,
                        "time": time_str,
                        "active": True
                    }

                    if schedule_type == "Diário":
                        new_job["type"] = "daily"
                    elif schedule_type == "Semanal (Dias da Semana)":
                        new_job["type"] = "weekly"
                        new_job["days"] = days_of_week
                    elif schedule_type == "Data Única":
                        new_job["type"] = "once"
                        new_job["date"] = target_date.strftime("%Y-%m-%d")

                    # Salvar e atualizar
                    st.session_state.jobs.append(new_job)
                    storage.save_jobs(st.session_state.jobs)
                    sync_scheduler() # Recarrega no scheduler
                    st.success("Agendamento criado com sucesso!")
                    st.rerun()
                else:
                    st.error("Por favor, preencha o ID do Grupo e a Mensagem!")

    with col2:
        st.header("📋 Mensagens Programadas")
        if not st.session_state.jobs:
            st.info("Nenhuma mensagem agendada.")
        else:
            for idx, job in enumerate(st.session_state.jobs):
                tipo_label = "Todo dia" if job['type'] == 'daily' else ("Semanal" if job['type'] == 'weekly' else f"Data: {job.get('date')}")
                with st.expander(f"🕒 {job['time']} - {tipo_label} - {job['group'][:15]}...", expanded=False):
                    st.text(job['message'])
                    if job['type'] == 'weekly':
                        st.caption(f"Dias: {', '.join(job['days'])}")

                    if st.button("Remover", key=f"remove_{job['id']}"):
                        st.session_state.jobs.pop(idx)
                        storage.save_jobs(st.session_state.jobs)
                        sync_scheduler()
                        st.rerun()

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
            timeout_min = st.number_input("Timeout da sessão (minutos)", min_value=5, max_value=120, value=int(config_gps.get("timeout_minutos", 30)))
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
