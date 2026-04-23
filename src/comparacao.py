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


def melhor_match(nome, lista):
    if not lista:
        return None, 0

    resultado = process.extractOne(nome, lista, scorer=fuzz.WRatio)

    if not resultado:
        return None, 0

    match, score, _ = resultado

    if score < 85:
        resultado = process.extractOne(nome, lista, scorer=fuzz.WRatio)
        if not resultado:
            return None, score
        match, score, _ = resultado

    return match, score


# -----------------------------
# paths
# -----------------------------
BASE_DIR = Path(__file__).resolve().parent.parent

hd = pd.read_csv(BASE_DIR / "data/raw/HD_MUNICIPIO_202508191027.csv", dtype=str)
hd1 = pd.read_csv(BASE_DIR / "data/raw/HD_MUNICIPIO_202508191027.csv", dtype=str)
dtb = pd.read_csv(BASE_DIR / "data/raw/RELATORIO_DTB_BRASIL_2024_DISTRITOS.csv", skiprows=6, dtype=str)

# -----------------------------
# limpeza
# -----------------------------
hd = normalizar_colunas(hd)
hd1 = normalizar_colunas(hd1)
dtb = normalizar_colunas(dtb)

mapa_uf = {
    "acre": "AC",
    "alagoas": "AL",
    "amapa": "AP",
    "amazonas": "AM",
    "bahia": "BA",
    "ceara": "CE",
    "distrito federal": "DF",
    "espirito santo": "ES",
    "goias": "GO",
    "maranhao": "MA",
    "mato grosso": "MT",
    "mato grosso do sul": "MS",
    "minas gerais": "MG",
    "para": "PA",
    "paraiba": "PB",
    "parana": "PR",
    "pernambuco": "PE",
    "piaui": "PI",
    "rio de janeiro": "RJ",
    "rio grande do norte": "RN",
    "rio grande do sul": "RS",
    "rondonia": "RO",
    "roraima": "RR",
    "santa catarina": "SC",
    "sao paulo": "SP",
    "sergipe": "SE",
    "tocantins": "TO"
}

dtb = dtb[dtb["uf"].notna()]
dtb = dtb.loc[:, ~dtb.columns.str.contains("^unnamed")]

hd["uf"] = hd["uf"].str.upper().str.strip()
hd1["uf"] = hd1["uf"].str.upper().str.strip()
dtb["uf"] = dtb["nome_uf"].apply(normalizar).map(mapa_uf)
dtb = dtb.drop(columns=[
    "codigo_de_distrito_completo.1",
    "nome_distrito.1"
], errors="ignore")

# -----------------------------
# normalização interna (NÃO altera original)
# -----------------------------
hd["nome_norm"] = hd["nome"].apply(normalizar)
hd1["nome_norm"] = hd["nome"].apply(normalizar)

dtb["distrito_norm"] = dtb["nome_distrito"].apply(normalizar)
dtb["municipio_norm"] = dtb["nome_municipio"].apply(normalizar)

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
erros_hd = []
erros_hd1 = []

def validar_match(nome, match):
    return nome in match or match in nome

def resolver(row, erros):
    uf = row["uf"]
    nome = row["nome_norm"]

    base = base_por_uf.get(uf)

    if not base:
        erros.append((uf, nome, "UF não encontrada"))
        return None

    # -------------------------
    # listas
    # -------------------------
    lista_mun = [m["municipio_norm"] for m in base["municipios"]]
    lista_dist = [d["distrito_norm"] for d in base["distritos"]]

    # -------------------------
    # 1. MATCH EXATO (PRIORIDADE MÁXIMA)
    # -------------------------
    if nome in lista_mun:
        registro = next(m for m in base["municipios"] if m["municipio_norm"] == nome)
        return registro["codigo_municipio_completo"]

    if nome in lista_dist:
        registro = next(d for d in base["distritos"] if d["distrito_norm"] == nome)
        return registro["codigo_de_distrito_completo"]

    # -------------------------
    # 2. FUZZY MATCH
    # -------------------------
    match_mun, score_mun = melhor_match(nome, lista_mun)
    match_dist, score_dist = melhor_match(nome, lista_dist)

    # -------------------------
    # 3. MATCH FORTE (ALTA CONFIANÇA)
    # -------------------------
    if score_mun >= 90 and validar_match(nome, match_mun):
        registro = next(m for m in base["municipios"] if m["municipio_norm"] == match_mun)
        return registro["codigo_municipio_completo"]

    if score_dist >= 90 and validar_match(nome, match_dist):
        registro = next(d for d in base["distritos"] if d["distrito_norm"] == match_dist)
        return registro["codigo_de_distrito_completo"]

    # -------------------------
    # 4. ZONA CINZENTA (NÃO CONFIA)
    # -------------------------
    if (75 <= score_mun < 90) or (75 <= score_dist < 90):
        erros.append((uf, nome, f"suspeito (mun:{score_mun}, dist:{score_dist})"))
        return None

    # -------------------------
    # 5. ERRO TOTAL
    # -------------------------
    erros.append((uf, nome, f"fraco (mun:{score_mun}, dist:{score_dist})"))
    return None


# -----------------------------
# aplicar
# -----------------------------
hd["codigo_ibge"] = hd.apply(lambda row: resolver(row, erros_hd), axis=1)
hd1["codigo_ibge"] = hd1.apply(lambda row: resolver(row, erros_hd1), axis=1)

# -----------------------------
# relatório de erros
# -----------------------------
df_erros_hd = pd.DataFrame(erros_hd, columns=["uf", "nome", "motivo"])
df_erros_hd1 = pd.DataFrame(erros_hd1, columns=["uf", "nome", "motivo"])

# -----------------------------
# remove colunas técnicas
# -----------------------------
hd1_output = hd1.drop(columns=["nome_norm"], errors="ignore")

# -----------------------------
# salvar
# -----------------------------
output_path = BASE_DIR / "data/output/HD_MUNICIPIO_CORRIGIDO.csv"
output_path1 = BASE_DIR / "data/output/HD_MUNICIPIO_OFICIAL.csv"
erro_path_hd = BASE_DIR / "data/output/ERROS_MATCH_HD.csv"
erro_path_hd1 = BASE_DIR / "data/output/ERROS_MATCH_HD1.csv"

hd.to_csv(output_path, index=False, encoding="utf-8")
hd1_output.to_csv(output_path1, index=False, encoding="utf-8")
df_erros_hd.to_csv(erro_path_hd, index=False, encoding="utf-8")
df_erros_hd1.to_csv(erro_path_hd1, index=False, encoding="utf-8")

# -----------------------------
# logs
# -----------------------------
print("Arquivo gerado:", output_path)
print("Erros HD:", len(df_erros_hd))
print("Erros HD1:", len(df_erros_hd1))
print("Códigos únicos:", hd["codigo_ibge"].nunique())
print("Códigos únicos tabela oficial:", hd1["codigo_ibge"].nunique())

