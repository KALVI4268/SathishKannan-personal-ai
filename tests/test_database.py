from app.database import Database
from app.search import rank_documents, tokenize


def test_conversation_messages_and_cascade(tmp_path):
    database = Database(tmp_path / "test.db")
    conversation = database.create_conversation("Test")
    database.add_message(conversation["id"], "user", "Hello")
    database.add_message(conversation["id"], "assistant", "Vanakkam")
    assert [item["role"] for item in database.get_messages(conversation["id"])] == ["user", "assistant"]
    assert database.delete_conversation(conversation["id"]) is True
    assert database.get_messages(conversation["id"]) == []


def test_memory_crud_search_and_export(tmp_path):
    database = Database(tmp_path / "test.db")
    item = database.add_memory("preference", "Respond in Tamil", {"owner": True})
    assert database.list_memories("Tamil")[0]["id"] == item["id"]
    updated = database.update_memory(item["id"], content="Respond in Tamil Unicode")
    assert updated["content"] == "Respond in Tamil Unicode"
    assert database.export_memories()[0]["metadata"] == {"owner": True}
    assert database.delete_memory(item["id"]) is True


def test_knowledge_retrieval(tmp_path):
    database = Database(tmp_path / "test.db")
    database.add_knowledge("TNPSC", "Tamil Nadu public service examination")
    database.add_knowledge("Cooking", "Rice recipe")
    context = database.retrieve_context("TNPSC exam", limit=2)
    assert context[0]["kind"] == "knowledge"
    assert "TNPSC" in context[0]["content"] or "TNPSC" in context[0]["title"]


def test_search_tokenizes_unicode():
    assert "தமிழ்" in tokenize("வணக்கம் தமிழ்")
    ranked = rank_documents(
        "Tamil",
        [{"id": 1, "text": "Tamil language"}, {"id": 2, "text": "Cooking rice"}],
    )
    assert ranked[0]["id"] == 1
