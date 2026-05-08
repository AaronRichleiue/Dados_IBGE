# # Carregar a tabela
# tabela = pd.read_csv("arquivos.py/HD_MUNICIPIO_202508191027.csv")

# # Escolher a coluna para verificar repetições (exemplo: coluna "C")
# coluna = "CODIGO_IBGE"

# # Contar quantas vezes cada valor aparece
# contagem = tabela[coluna].value_counts()

# # Filtrar apenas os valores que aparecem mais de uma vez
# repetidos = contagem[contagem > 1]

# # Mostrar no terminal
# print("Valores repetidos encontrados na coluna", coluna, ":")
# print(repetidos)

# # # Se quiser salvar em CSV
# repetidos.to_csv("valores_repetidos.csv")

#  docker run --rm -v $(pwd):/app python-pandas   
# docker build -t python-pandas .



# tabela1 = pd.read_csv("arquivos.py/HD_MUNICIPIO_202508191027.csv")
# tabela2 = pd.read_csv("arquivos.py/RELATORIO_DTB_BRASIL_2024_DISTRITOS.csv")
 

# # Junta as duas colunas em uma só e remove os iguais
# diferentes = pd.concat([
#     tabela1[["CODIGO_IBGE"]].rename(columns={"Código de Distrito Completo": "CODIGO"}),
#     tabela2[["Código de Distrito Completo"]].rename(columns={"CODIGO_IBGE": "CODIGO"})
# ]).drop_duplicates(keep=False)

# # Mostra no terminal
# print("Valores diferentes encontrados:")
# print(diferentes)

# # Salva em CSV
# diferentes.to_csv("valores_diferentes.csv", index=False)


import pandas as pd
from pathlib import Path
from unidecode import unidecode
from rapidfuzz import process, fuzz
from datetime import datetime

# -----------------------------
# util
# -----------------------------
def normalizar(texto):
    return unidecode(str(texto)).lower().strip() if pd.notna(texto) else ""


def normalizar_colunas(df):
    df.columns = (
        df.columns
        .map(unidecode)
        .str.lower()
        .str.strip()
        .str.replace(" ", "_")
    )
    return df

# -----------------------------
# limpeza semântica
# -----------------------------
STOPWORDS = {"do", "da", "dos", "das", "de"}

def limpar_nome(nome):
    tokens = nome.split()
    tokens = [t for t in tokens if t not in STOPWORDS]
    return " ".join(tokens)

# -----------------------------
# fuzzy combinado + heurística
# -----------------------------
def melhor_match(nome, lista):
    if not lista:
        return None, 0


    melhor = None
    melhor_score = 0

    tokens_nome = set(nome.split())

    for candidato in lista:
        candidato_limpo = limpar_nome(candidato)

        
        score_w = fuzz.WRatio(nome, candidato_limpo)
        score_t = fuzz.token_set_ratio(nome, candidato_limpo)

        score = max(score_w, score_t)

        # heurística: interseção de palavras
        tokens_cand = set(candidato_limpo.split())
        if not (tokens_nome & tokens_cand):
            score -= 5

        # heurística: diferença de tamanho
        if abs(len(nome) - len(candidato_limpo)) > 5:
            score -= 5
        score = max(score, 0)

        if score > melhor_score:
            melhor_score = score
            melhor = candidato  # mantém original

    return melhor, melhor_score


# -----------------------------
# paths
# -----------------------------
BASE_DIR = Path(__file__).resolve().parent.parent

hd = pd.read_csv(BASE_DIR / "data/raw/HD_MUNICIPIO_202508191027.csv", dtype=str)
dtb = pd.read_csv(BASE_DIR / "data/raw/RELATORIO_DTB_BRASIL_2024_DISTRITOS.csv", skiprows=6, dtype=str)

# -----------------------------
# limpeza
# -----------------------------
hd = normalizar_colunas(hd)
dtb = normalizar_colunas(dtb)

mapa_uf = {
    "acre": "AC","alagoas": "AL","amapa": "AP","amazonas": "AM","bahia": "BA",
    "ceara": "CE","distrito federal": "DF","espirito santo": "ES","goias": "GO",
    "maranhao": "MA","mato grosso": "MT","mato grosso do sul": "MS",
    "minas gerais": "MG","para": "PA","paraiba": "PB","parana": "PR",
    "pernambuco": "PE","piaui": "PI","rio de janeiro": "RJ",
    "rio grande do norte": "RN","rio grande do sul": "RS",
    "rondonia": "RO","roraima": "RR","santa catarina": "SC",
    "sao paulo": "SP","sergipe": "SE","tocantins": "TO"
}

dtb["uf"] = dtb["nome_uf"].apply(normalizar).map(mapa_uf)
dtb = dtb.loc[:, ~dtb.columns.str.contains("^unnamed")]

hd["uf"] = hd["uf"].str.upper().str.strip()
dtb = dtb[dtb["uf"].notna()]

# -----------------------------
# filtro de nomes inválidos
# -----------------------------
def nome_valido(nome):
    nome = str(nome).lower()

    if any(x in nome for x in [
        "linha", "km", "quilometro", "quadra", "lote", "/", "z/"
    ]):
        return False

    if any(char.isdigit() for char in nome):
        return False

    return True

# -----------------------------
# normalização interna 
# -----------------------------
hd["nome_norm"] = hd["nome"].apply(normalizar).apply(limpar_nome)

dtb["distrito_norm"] = dtb["nome_distrito"].apply(normalizar).apply(limpar_nome)
dtb["municipio_norm"] = dtb["nome_municipio"].apply(normalizar).apply(limpar_nome)

# -----------------------------
# index por UF
# -----------------------------
base_por_uf = {}

for uf, grupo in dtb.groupby("uf"):
    base_por_uf[uf] = {
        "distritos": grupo[
            ["distrito_norm", "codigo_de_distrito_completo", "nome_distrito"]
        ].to_dict("records"),

        "municipios": grupo[
            ["municipio_norm", "codigo_municipio_completo", "nome_municipio"]
        ].drop_duplicates().to_dict("records")
    }


# -----------------------------
# matching
# -----------------------------
def resolver(row):
    uf = row["uf"]
    nome = row["nome_norm"]

    base = base_por_uf.get(uf)

    if not base:
        return None, "erro", 0, None, None

    lista_mun = [m["municipio_norm"] for m in base["municipios"]]
    lista_dist = [d["distrito_norm"] for d in base["distritos"]]

    # match exato
    if nome in lista_mun:
        registro = next(m for m in base["municipios"] if m["municipio_norm"] == nome)
        return (
            row["codigo_ibge"],
            "municipio",
            100,
            registro["nome_municipio"],
            registro["codigo_municipio_completo"]
        )

    if nome in lista_dist:
        registro = next(d for d in base["distritos"] if d["distrito_norm"] == nome)
        return (
            row["codigo_ibge"],
            "distrito",
            100,
            registro["nome_distrito"],
            registro["codigo_de_distrito_completo"]
        )

    # fuzzy
    match_mun, score_mun = melhor_match(nome, lista_mun)
    match_dist, score_dist = melhor_match(nome, lista_dist)

    # selecionar melhor
    if score_mun >= score_dist:
        best_match = match_mun
        best_score = score_mun
        tipo_base = "municipio"
        registro = next((m for m in base["municipios"] if m["municipio_norm"] == match_mun), None)
        codigo = registro["codigo_municipio_completo"] if registro else None
        nome_original = registro["nome_municipio"] if registro else None
    else:
        best_match = match_dist
        best_score = score_dist
        tipo_base = "distrito"
        registro = next((d for d in base["distritos"] if d["distrito_norm"] == match_dist), None)
        codigo = registro["codigo_de_distrito_completo"] if registro else None
        nome_original = registro["nome_distrito"] if registro else None

    # nao encontrado (muito fraco)
    if best_score < 40:
        return row["codigo_ibge"], "nao_encontrado", best_score, nome_original, codigo

    # match confiavel
    if best_score >= 96:
        return row["codigo_ibge"], tipo_base, best_score, nome_original, codigo

    # suspeito 
    return row["codigo_ibge"], "suspeito", best_score, nome_original, codigo



# -----------------------------
# aplicar
# -----------------------------
resultado = hd.apply(resolver, axis=1)

hd["codigo_ibge"] = [r[0] for r in resultado]
hd["tipo_match"] = [r[1] for r in resultado]
hd["score"] = [r[2] for r in resultado]
hd["match_sugerido"] = [r[3] for r in resultado]
hd["codigo_sugerido"] = [r[4] for r in resultado]

# -----------------------------
# estrutura final
# -----------------------------
colunas_finais = [
    "municipio",
    "uf",
    "nome",
    "verbairro",
    "verlog",
    "cep",
    "desvinc_bairro_logr",
    "codigo_ibge",
    "tipo_match",
    "score",
    "match_sugerido",
    "codigo_sugerido"
]

hd_final = hd[colunas_finais]

# -----------------------------
# relatório de erros
# -----------------------------
df_erros_hd = hd_final[
    hd_final["tipo_match"].isin(["suspeito", "nao_encontrado", "erro"])
].copy()

# priorização
df_erros_hd["qtd"] = df_erros_hd.groupby("municipio")["municipio"].transform("count")
df_erros_hd = df_erros_hd.sort_values(by=["qtd", "score"], ascending=[False, True])

# -----------------------------
# salvar
# -----------------------------
timestamp = datetime.now().strftime("%Y%m%d_%H%M")

output_path = BASE_DIR / f"data/output/HD_MUNICIPIO_FINAL_{timestamp}.csv"
erro_path_hd = BASE_DIR / f"data/output/ERROS_MATCH_HD_{timestamp}.csv"

hd_final.to_csv(output_path, index=False, encoding="utf-8")
df_erros_hd.to_csv(erro_path_hd, index=False, encoding="utf-8")

# -----------------------------
# logs
# -----------------------------
print("Arquivo gerado:", output_path)
print("Total para revisão:", len(df_erros_hd))
print("Taxa de match automático: {:.2f}%".format(
    hd["codigo_ibge"].notna().mean() * 100
))

