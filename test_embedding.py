import os

os.environ["USE_TF"] = "0"

from sentence_transformers import SentenceTransformer


model = SentenceTransformer(
    "BAAI/bge-small-en-v1.5"
)

text = [
    "Ibuprofen is a nonsteroidal anti-inflammatory drug."
]

embedding = model.encode(
    text,
    normalize_embeddings=True
)

print("Embedding shape:")
print(embedding.shape)

print("\nFirst 10 values:")
print(embedding[0][:10])