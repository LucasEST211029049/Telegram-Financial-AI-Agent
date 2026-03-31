import json
import google.generativeai as genai
from config import GEMINI_API_KEY
import database

genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel('gemini-2.5-flash')


def interpretar_mensagem(texto):
    categorias_dinamicas = database.obter_categorias_ativas()
    lista_cat_str = ", ".join(categorias_dinamicas)

    prompt = f"""
    Você é um assistente financeiro.

    Classifique a mensagem do usuário em UMA das intenções abaixo:

    1. apresentacao → quando o usuário disser "quem é você", "se apresente", "o que você faz"

    2. registro → quando envolver dinheiro (gastei, paguei, recebi, ganhei)
       Retorne:
       {{"intencao": "registro", "tipo": "entrada" ou "saida", "categoria": "...", "valor": float}}

    3. gerenciar_categoria → criar/remover categoria
       Retorne:
       {{"intencao": "gerenciar_categoria", "acao": "adicionar" ou "desativar", "categoria": "..."}}

    4. consulta_saldo → quando pedir saldo geral ou por categoria
       Exemplos: "quanto tenho", "saldo atual"
       Retorne:
       {{"intencao": "consulta_saldo"}}

    5. consulta_extrato → quando pedir detalhamento (entradas/saídas)
       Exemplos: "extrato", "resumo", "movimentações"
       Retorne:
       {{"intencao": "consulta_extrato"}}

    Categorias disponíveis: {lista_cat_str}

    Regras IMPORTANTES:
    - Retorne SOMENTE JSON válido
    - NÃO use markdown
    - NÃO explique nada
    - Sempre use exatamente os nomes de intenção acima

    Mensagem do usuário: "{texto}"
    """

    try:
        response = model.generate_content(prompt)

        json_str = response.text.strip()
        json_str = json_str.replace('```json', '').replace('```', '').strip()

        dados = json.loads(json_str)

        return dados

    except Exception as e:
        print("Erro ao processar LLM:", e)
        print("Resposta bruta:", getattr(response, "text", "sem resposta"))
        return None


def interpretar_audio(caminho_arquivo):
    arquivo_upload = genai.upload_file(path=caminho_arquivo)

    prompt = """
    Analise este áudio financeiro.

    Retorne SOMENTE um JSON válido no formato:
    {"tipo": "entrada" ou "saida", "categoria": "nome", "valor": float}

    Não explique nada.
    """

    try:
        response = model.generate_content([prompt, arquivo_upload])

        json_str = response.text.strip()
        json_str = json_str.replace('```json', '').replace('```', '').strip()

        return json.loads(json_str)

    except Exception as e:
        print("Erro ao processar áudio:", e)
        return None


def formatar_extrato_amigavel(dados_agrupados_string):
    prompt = f"""
    Transforme os dados abaixo em uma mensagem curta, amigável e direta para Telegram.

    Dados:
    {dados_agrupados_string}
    """

    response = model.generate_content(prompt)
    return response.text