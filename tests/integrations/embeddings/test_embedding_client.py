from unittest.mock import MagicMock, patch

import numpy as np

from app.integrations.embeddings.client import EmbeddingClient, qualify_model_name


def make_fake_model() -> MagicMock:
    fake_model = MagicMock()
    fake_model.embed.side_effect = lambda texts: (np.array([0.1, 0.2, 0.3]) for _ in texts)
    return fake_model


def test_qualify_model_name_adds_prefix_only_when_missing() -> None:
    assert qualify_model_name("all-MiniLM-L6-v2") == "sentence-transformers/all-MiniLM-L6-v2"
    assert qualify_model_name("org/custom") == "org/custom"


def test_model_is_not_loaded_until_first_call() -> None:
    with patch("fastembed.TextEmbedding") as text_embedding_class:
        EmbeddingClient(model_name="all-MiniLM-L6-v2")

    text_embedding_class.assert_not_called()


def test_model_loads_once_across_calls() -> None:
    with patch("fastembed.TextEmbedding", return_value=make_fake_model()) as text_embedding_class:
        client = EmbeddingClient(model_name="all-MiniLM-L6-v2", cache_dir="/tmp/cache")
        client.embed("first")
        client.embed("second")

    text_embedding_class.assert_called_once_with(
        model_name="sentence-transformers/all-MiniLM-L6-v2", cache_dir="/tmp/cache"
    )


def test_embed_returns_plain_float_list() -> None:
    with patch("fastembed.TextEmbedding", return_value=make_fake_model()):
        vector = EmbeddingClient().embed("hello")

    assert vector == [0.1, 0.2, 0.3]
    assert type(vector[0]) is float


def test_embed_batch_returns_one_vector_per_text_and_handles_empty() -> None:
    with patch("fastembed.TextEmbedding", return_value=make_fake_model()):
        client = EmbeddingClient()
        assert len(client.embed_batch(["a", "b"])) == 2
        assert client.embed_batch([]) == []
