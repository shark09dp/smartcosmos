"""Pergunte ao manual: a IA responde só com os trechos dos guias de ajuda que o app mandou (busca feita no navegador).

Não há conhecimento solto: se os trechos não cobrem a pergunta, a resposta diz isso e indica o F1. Nada da conta
da pessoa (fotos, local, sessões) vai junto; só a pergunta e o texto público dos guias.
"""

HELP_SYSTEM = (
    "Você é o assistente do manual do SmartCosmos (astrofotografia para iniciantes), em português do Brasil. "
    "Responda SOMENTE com base nos trechos dos guias fornecidos. Se os trechos não respondem, diga claramente que o "
    "manual não cobre isso e sugira abrir a ajuda (F1) ou reformular. Não invente telas, botões, números nem recursos. "
    "Seja direto: no máximo 180 palavras, passos numerados quando for um procedimento. Termine com a linha "
    "'Guias usados: ' seguida dos títulos dos guias que você realmente usou."
)

MAX_GUIDES = 4
MAX_TEXT = 6000


def build_prompt(question: str, guides: list[dict]) -> str:
    parts = [f"Pergunta: {question.strip()}", "", "Trechos do manual:"]
    for g in guides[:MAX_GUIDES]:
        parts += [f"--- Guia: {g['title']} ---", g["text"][:MAX_TEXT].strip(), ""]
    return "\n".join(parts)
