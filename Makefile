up:
	docker compose up -d --build

down:
	docker compose down

run:
	docker exec -it python-etl python src/comparacao.py
# 	docker exec -it python-etl python src/api_ibge.py

# Só precisa colocar make antes de cada comando para usar, make up, make down e make run.