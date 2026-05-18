# embedding_utils.py
from sentence_transformers import SentenceTransformer, util
from nltk.tokenize import sent_tokenize

# Initialize SBERT
sbert_model = SentenceTransformer('all-MiniLM-L6-v2')

def chunk_text(text, max_chunk_size=500):
    sentences = sent_tokenize(text)
    chunks = []
    current_chunk = ""

    for sentence in sentences:
        if not sentence.strip():  
            continue

        if len(current_chunk) + len(sentence) + 1 <= max_chunk_size:
            current_chunk += " " + sentence
        else:
            if current_chunk.strip():  
                chunks.append(current_chunk.strip())
            current_chunk = sentence  
    if current_chunk.strip():
        chunks.append(current_chunk.strip())

    return chunks

def embed_chunks(chunks):
    embeddings = sbert_model.encode(chunks, convert_to_tensor=True)
    return embeddings

def find_similar_chunks(query, chunks, chunk_embeddings, top_k=3):

    query_embedding = sbert_model.encode(query, convert_to_tensor=True)
    
    similarities = util.cos_sim(query_embedding, chunk_embeddings)[0]
    
    top_k_indices = similarities.topk(top_k).indices

    # --- Backend Output ---
    print("\n[Backend Info] Retrieved Chunks for Query:", query)

    most_relevant_chunk = chunks[top_k_indices[0].item()] 
    most_relevant_similarity_score = similarities[top_k_indices[0]].item()  

    for i in top_k_indices:
        similarity_score = similarities[i].item()  
        chunk_text = chunks[i.item()]  

        print(f"- Similarity: {similarity_score:.4f} | Chunk: {chunk_text[:100].replace('\n', ' ')}...")

    print("[Backend Info] Retrieval Done.\n")

    return [chunks[i] for i in top_k_indices], most_relevant_chunk, most_relevant_similarity_score
