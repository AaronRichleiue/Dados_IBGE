# Escolhe a imagem oficial do Python
FROM python:3.12-slim

# Definir diretório de trabalho dentro do container
WORKDIR /app

# Copiar o CSV e o script Python para dentro do container
COPY requirements.txt .

# Instalar pandas
RUN pip install --no-cache-dir -r requirements.txt

#copiar restante do projeto
COPY . .

CMD ["bash"]
