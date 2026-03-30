# Dockerfile
FROM python:3.11-slim

WORKDIR /app

# Instalar dependências do sistema necessárias para compilar pacotes se preciso
RUN apt-get update && apt-get install -y \
    build-essential \
    curl \
    software-properties-common \
    git \
    && rm -rf /var/lib/apt/lists/*

# Copiar arquivos de requisitos e instalar
COPY requirements.txt .
RUN pip3 install -r requirements.txt

# Copiar o resto do código
COPY . .

# Expor a porta do Streamlit
EXPOSE 8501

# Rodar a aplicação
ENTRYPOINT ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0"]
