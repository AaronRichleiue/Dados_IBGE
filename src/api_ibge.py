# import requests
# import csv

# ufs = [
# "AC","AL","AP","AM","BA","CE","DF","ES","GO","MA",
# "MT","MS","MG","PA","PB","PR","PE","PI","RJ","RN",
# "RS","RO","RR","SC","SP","SE","TO"
# ]

# dados = []

# for uf in ufs:

#     url = f"https://servicodados.ibge.gov.br/api/v1/localidades/estados/{uf}/municipios"

#     response = requests.get(url)
#     municipios = response.json()

#     for m in municipios:

#         linha = {
#             "UF": m["microrregiao"]["mesorregiao"]["UF"]["id"],
#             "Nome_UF": m["microrregiao"]["mesorregiao"]["UF"]["nome"],
#             "Região Geográfica Intermediária": m["regiao-intermediaria"]["id"],
#             "Nome Região Geográfica Intermediária": m["regiao-intermediaria"]["nome"],
#             "Região Geográfica Imediata": m["regiao-imediata"]["id"],
#             "Nome Região Geográfica Imediata": m["regiao-imediata"]["nome"],
#             "Código Município Completo": m["id"],
#             "Nome_Município": m["nome"]
#         }

#         dados.append(linha)


# with open("municipios_ibge.csv", "w", newline="", encoding="utf-8") as arquivo:

#     colunas = [
#         "UF",
#         "Nome_UF",
#         "Região Geográfica Intermediária",
#         "Nome Região Geográfica Intermediária",
#         "Região Geográfica Imediata",
#         "Nome Região Geográfica Imediata",
#         "Código Município Completo",
#         "Nome_Município"
#     ]

#     writer = csv.DictWriter(arquivo, fieldnames=colunas)
#     writer.writeheader()
#     writer.writerows(dados)