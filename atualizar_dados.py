import json
import os
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from google import genai


def buscar_bcb():
    """Busca o último valor de Selic (432), IPCA 12m (13522) e CDI (4389)."""
    series = {"selic": 432, "ipca": 13522, "cdi": 4389}
    indicadores = {}
    for nome, codigo in series.items():
        url = f"https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados/ultimos/1?formato=json"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=15) as resp:
                dados = json.loads(resp.read().decode("utf-8"))
                indicadores[nome] = {
                    "v": float(dados[0]["valor"]),
                    "d": dados[0]["data"],
                }
        except Exception as e:
            print(f"Erro ao buscar {nome}: {e}")
    return indicadores


def buscar_rss():
    """Lê as manchetes mais recentes do feed RSS da Agência Brasil (Economia)."""
    url = "https://agenciabrasil.ebc.com.br/rss/economia/feed.xml"
    itens = []
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            xml_data = resp.read()
        root = ET.fromstring(xml_data)
        for item in root.findall("./channel/item")[:10]:
            titulo = item.findtext("title") or ""
            descricao = item.findtext("description") or ""
            itens.append({"titulo": titulo.strip(), "descricao": descricao.strip()})
    except Exception as e:
        print(f"Erro ao ler RSS: {e}")
    return itens


def traduzir_noticias(itens_rss):
    """Usa o Gemini para escolher e traduzir 3 notícias para linguagem simples."""
    if not itens_rss:
        return []

    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    prompt = f"""
Você é um educador financeiro para iniciantes. Abaixo está uma lista de manchetes de economia do Brasil.
Escolha as 3 notícias mais relevantes para quem está começando a investir e reescreva cada uma em linguagem simples, sem jargões.

Responda APENAS com um JSON válido (sem blocos markdown ```json), exatamente neste formato de lista:
[
  {{
    "t": "Título simples e claro",
    "f": "Agência Brasil",
    "o": "O que aconteceu em 1 ou 2 frases curtas",
    "p": "Por que isso importa para quem está começando a investir"
  }}
]

Notícias:
{json.dumps(itens_rss, ensure_ascii=False)}
"""
    resp = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
    )
    texto = resp.text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    return json.loads(texto)


def main():
    # Carrega o arquivo anterior como backup caso alguma API falhe no dia
    if os.path.exists("dados.json"):
        with open("dados.json", "r", encoding="utf-8") as f:
            atual = json.load(f)
    else:
        atual = {"ind": {}, "news": [], "atualizado_em": ""}

    ind_novos = buscar_bcb()
    if ind_novos:
        atual["ind"].update(ind_novos)

    rss = buscar_rss()
    try:
        noticias = traduzir_noticias(rss)
        if noticias:
            atual["news"] = noticias
    except Exception as e:
        print(f"Erro ao traduzir notícias: {e}")

    atual["atualizado_em"] = datetime.now().strftime("%d/%m/%Y %H:%M")

    with open("dados.json", "w", encoding="utf-8") as f:
        json.dump(atual, f, ensure_ascii=False, indent=2)
    print("dados.json atualizado com sucesso!")


if __name__ == "__main__":
    main()
