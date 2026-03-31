import logging
import os
import pandas as pd
from telegram import Update
from telegram.ext import Application, MessageHandler, filters, ContextTypes
from config import TELEGRAM_TOKEN
import database
import llm_service

# Configuração de Logs
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)


async def processar_mensagem(update: Update, context: ContextTypes.DEFAULT_TYPE):
    texto = update.message.text
    usuario = update.message.from_user.first_name

    if not texto:
        return

    texto_lower = texto.lower()

    # --- CONFIRMAÇÃO DE EXCLUSÃO ---
    if context.user_data.get("confirmar_exclusao"):
        categoria = context.user_data["confirmar_exclusao"]

        if texto_lower == "sim":
            sucesso = database.gerenciar_categoria(categoria, "desativar")

            if sucesso:
                await update.message.reply_text(
                    f"❌ Categoria '{categoria.capitalize()}' desativada."
                )
            else:
                await update.message.reply_text("Erro ao excluir categoria.")

        else:
            await update.message.reply_text("Operação cancelada 👍")

        context.user_data.pop("confirmar_exclusao", None)
        return

    # --- IA ---
    dados = llm_service.interpretar_mensagem(texto)

    print("DEBUG IA:", dados)

    if not dados:
        await update.message.reply_text("Desculpe, não entendi. Pode repetir?")
        return

    intencao = dados.get("intencao")

    # --- APRESENTAÇÃO ---
    if intencao == "apresentacao":
        await update.message.reply_text(
            "Opa companheiro(a), meu nome é Lula, vim te ajudar a controlar seus gastos e atuar como registrador financeiro, "
            "voce pode registrar aqui lançamentos e regates, criar e remover categorias, acompanhar o saldo das categorias e extratos mensais! "
            "Prazer em te conhecer Calanguinho"
        )

    # --- REGISTRO ---
    elif intencao == "registro":
        try:
            database.inserir_transacao(
                usuario=usuario,
                tipo=dados["tipo"],
                categoria=dados["categoria"].lower(),
                valor=float(dados["valor"]),
                descricao="Texto"
            )

            icone = "🟢" if dados["tipo"] == "entrada" else "🔴"

            await update.message.reply_text(
                f"{icone} Registro feito!\n"
                f"Categoria: {dados['categoria'].capitalize()}\n"
                f"Valor: R$ {dados['valor']:.2f}"
            )

        except Exception as e:
            print(e)
            await update.message.reply_text("Erro ao registrar 😕")

    # --- GERENCIAR CATEGORIA ---
    elif intencao == "gerenciar_categoria":
        acao = dados["acao"]
        categoria = dados["categoria"].lower()

        if acao == "desativar":
            context.user_data["confirmar_exclusao"] = categoria

            await update.message.reply_text(
                f"⚠️ Tem certeza que deseja excluir '{categoria.capitalize()}'?\n"
                "Digite 'sim' para confirmar ou 'não' para cancelar."
            )
            return

        sucesso = database.gerenciar_categoria(categoria, acao)

        if sucesso:
            await update.message.reply_text(
                f"✅ Categoria '{categoria.capitalize()}' criada!"
            )
        else:
            await update.message.reply_text("Erro ao atualizar categoria.")

    # --- CONSULTA SALDO ---
    elif intencao == "consulta_saldo":
        await update.message.reply_text("📊 Calculando saldo...")

        df = database.obter_extrato_mes_atual()

        if df.empty:
            await update.message.reply_text("Nenhuma transação neste mês.")
            return

        # 🔥 FILTRO DE CATEGORIAS ATIVAS
        categorias_ativas = database.obter_categorias_ativas()
        df = df[df['categoria'].isin(categorias_ativas)]

        df['valor_net'] = df.apply(
            lambda x: x['valor'] if x['tipo'] == 'entrada' else -x['valor'],
            axis=1
        )

        resumo = df.groupby('categoria')['valor_net'].sum().reset_index()

        total = 0
        linhas = []

        for _, row in resumo.iterrows():
            cat = row['categoria'].capitalize()
            val = row['valor_net']
            total += val

            icone = "💰" if val >= 0 else "📉"
            linhas.append(f"{icone} {cat}: R$ {val:.2f}")

        texto_saldo = "📊 **SALDO POR CATEGORIA**\n\n"
        texto_saldo += "\n".join(linhas)
        texto_saldo += f"\n\n**Total: R$ {total:.2f}**"

        await update.message.reply_text(texto_saldo, parse_mode="Markdown")

    # --- CONSULTA EXTRATO ---
    elif intencao == "consulta_extrato":
        await update.message.reply_text("📊 Calculando extrato...")

        df = database.obter_extrato_mes_atual()

        if df.empty:
            await update.message.reply_text("Nenhuma transação neste mês.")
            return

        # 🔥 FILTRO DE CATEGORIAS ATIVAS
        categorias_ativas = database.obter_categorias_ativas()
        df = df[df['categoria'].isin(categorias_ativas)]

        resumo = df.groupby(['tipo', 'categoria'])['valor'].sum().reset_index()

        entradas = 0
        saidas = 0
        linhas = []

        for _, row in resumo.iterrows():
            cat = row['categoria'].capitalize()
            val = row['valor']

            if row['tipo'] == "entrada":
                entradas += val
                linhas.append(f"🟢 {cat}: R$ {val:.2f}")
            else:
                saidas += val
                linhas.append(f"🔴 {cat}: R$ {val:.2f}")

        texto = "📊 **RESUMO FINANCEIRO**\n\n"
        texto += "\n".join(linhas)
        texto += (
            f"\n\n**Totais:**\n"
            f"🟢 Entradas: R$ {entradas:.2f}\n"
            f"🔴 Saídas: R$ {saidas:.2f}"
        )

        await update.message.reply_text(texto, parse_mode="Markdown")

    # --- FALLBACK ---
    else:
        await update.message.reply_text("Não entendi 🤔")
async def lidar_com_voz(update: Update, context: ContextTypes.DEFAULT_TYPE):
    usuario = update.message.from_user.first_name

    arquivo_voz = await update.message.voice.get_file()
    caminho_arquivo = f"vozes/{arquivo_voz.file_unique_id}.ogg"

    os.makedirs("vozes", exist_ok=True)
    await arquivo_voz.download_to_drive(caminho_arquivo)

    await update.message.reply_text("Escutando... 🎧")

    dados = llm_service.interpretar_audio(caminho_arquivo)

    if dados and dados.get("valor") is not None:
        database.inserir_transacao(
            usuario=usuario,
            tipo=dados["tipo"],
            categoria=dados["categoria"].lower(),
            valor=float(dados["valor"]),
            descricao="[Comando de Voz]"
        )

        icone = "🟢" if dados["tipo"] == "entrada" else "🔴"

        await update.message.reply_text(
            f"{icone} Áudio registrado!\n"
            f"Categoria: {dados['categoria'].capitalize()}\n"
            f"Valor: R$ {dados['valor']:.2f}"
        )
    else:
        await update.message.reply_text(
            "Não entendi o valor ou categoria 🧐\n"
            "Tente: 'Gastei 30 reais em transporte'"
        )


def main():
    database.inicializar_banco()

    app = Application.builder().token(TELEGRAM_TOKEN).build()

    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, processar_mensagem))
    app.add_handler(MessageHandler(filters.VOICE, lidar_com_voz))

    print("🚀 Bot rodando em modo Profissional!")
    app.run_polling()


if __name__ == '__main__':
    main()