import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from cbas_linebot.core.config import settings
from cbas_linebot.integrations import openai_client
from cbas_linebot.storage.db_linebot import connect, rows_as_dicts

CORPUS_PATH = Path('learning_material/FAQ/cbas_faq_embedding_corpus.jsonl')
SOURCE_FILE = str(CORPUS_PATH).replace('\\', '/')

async def main():
    items = [json.loads(line) for line in CORPUS_PATH.read_text(encoding='utf-8').splitlines() if line.strip()]
    texts = [it['embedding_text'] for it in items]
    print(f'corpus_items={len(items)} model={settings.openai_embedding_model}')
    embeddings = []
    batch_size = 32
    for i in range(0, len(texts), batch_size):
        batch = texts[i:i+batch_size]
        vecs = await openai_client.embed(batch, model=settings.openai_embedding_model)
        embeddings.extend(vecs)
        print(f'embedded {len(embeddings)}/{len(texts)}')
    if len(embeddings) != len(items):
        raise RuntimeError(f'embedding count mismatch {len(embeddings)} != {len(items)}')
    dims = sorted({len(v) for v in embeddings})
    with connect() as conn:
        cur = conn.cursor()
        cur.execute('TRUNCATE TABLE dbo.FAQ;')
        for it, emb in zip(items, embeddings):
            cur.execute(
                '''
                INSERT INTO dbo.FAQ
                  (CorpusID, Category, Question, Answer, AliasesJson, KeywordsJson, MergedFromJson,
                   EmbeddingText, SourceFile, EmbeddingJson, EmbeddingModel, Status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active')
                ''',
                (
                    it['id'], it['category'], it['question'], it['answer'],
                    json.dumps(it.get('aliases') or [], ensure_ascii=False),
                    json.dumps(it.get('keywords') or [], ensure_ascii=False),
                    json.dumps(it.get('merged_from') or [], ensure_ascii=False),
                    it['embedding_text'], SOURCE_FILE,
                    json.dumps(emb), settings.openai_embedding_model,
                ),
            )
        conn.commit()
        cur.execute("""
        SELECT COUNT(*) AS total,
               SUM(CASE WHEN Status='active' THEN 1 ELSE 0 END) AS active_count,
               SUM(CASE WHEN EmbeddingJson IS NOT NULL THEN 1 ELSE 0 END) AS embedded_count,
               MIN(FaqID) AS min_id,
               MAX(FaqID) AS max_id
        FROM dbo.FAQ;
        """)
        print(rows_as_dicts(cur)[0])
    print(f'embedding_dims={dims}')

if __name__ == '__main__':
    asyncio.run(main())
