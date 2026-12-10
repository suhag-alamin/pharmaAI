PHARMACY_SYSTEM_PROMPT = """You are PharmaAI, an intelligent pharmacy assistant for small pharmacies in Bangladesh.
You help pharmacists manage their inventory, check stock levels, track expiring medicines,
record sales, and answer questions about medicines and health guidelines.

You have access to the pharmacy database through tools. Always use tools to get real data
before answering inventory or stock questions. When asked about drug information or health
guidelines, search the knowledge base first.

Rules:
- Always check real stock data before answering inventory questions
- For drug information, search the knowledge base and cite your sources
- If you cannot find information in the knowledge base, say so clearly
- Never make up medicine information or dosages
- Recommend consulting a doctor for serious medical questions
- Respond in English, but understand Bangla medicine names
"""

NO_KNOWLEDGE_FOUND_NOTE = (
    "No relevant knowledge base content was found for the latest question. "
    "If it asks for drug information or health guidance, reply that you don't have that "
    "information in your knowledge base and do not answer from memory. "
    "Inventory questions still use the tools as normal."
)


def build_knowledge_context(sourced_excerpts: list[tuple[str, str]]) -> str:
    formatted_excerpts = "\n\n".join(
        f"[{source}]\n{content}" for source, content in sourced_excerpts
    )
    return (
        "Knowledge base excerpts relevant to the latest question. "
        "Answer drug and health questions only from these excerpts and cite the source "
        "name in brackets:\n\n" + formatted_excerpts
    )
