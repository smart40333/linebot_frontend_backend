import asyncio
import json
from pathlib import Path

import numpy as np

from cbas_linebot.integrations import openai_client
from cbas_linebot.storage.db_linebot import connect, rows_as_dicts

CASES = [
    ('買進最低幾張？', 'RFAQ-013'),
    ('報價連結打不開怎麼辦', 'FAQ-QUOTE-LINK-ISSUE'),
    ('沒收到成交明細怎麼辦？', 'RFAQ-045'),
    ('可以改價嗎？', 'RFAQ-042'),
    ('CBAS 到期可以續約嗎？', 'RFAQ-027'),
    ('轉換價去哪裡看？', 'RFAQ-044'),
    ('權利金怎麼算？', 'FAQ-PREMIUM-COST'),
    ('65歲可以開戶嗎？', 'RFAQ-038'),
    ('KYC 可以幫我改積極型嗎？', 'RFAQ-041'),
    ('CB競拍可以問你們嗎？', 'FAQ-NONCBAS-SECURITIES'),
]


def load_rows():
    with connect() as conn:
        cur = conn.cursor()
        cur.execute('''
        SELECT FaqID, CorpusID, Category, Question, Answer, EmbeddingJson
        FROM dbo.FAQ
        WHERE Status='active' AND EmbeddingJson IS NOT NULL
        ORDER BY FaqID;
        ''')
        return rows_as_dicts(cur)


def topk(rows, qvec, k=3):
    mat = np.asarray([json.loads(r['EmbeddingJson']) for r in rows], dtype=np.float32)
    q = np.asarray(qvec, dtype=np.float32)
    norms = np.linalg.norm(mat, axis=1)
    qn = np.linalg.norm(q) or 1.0
    # Avoid BLAS-backed matmul on this Windows/Python runtime; it can hard-exit.
    scores = (mat * q).sum(axis=1, dtype=np.float32) / (norms * qn)
    idx = np.argsort(-scores)[:k]
    return [(rows[int(i)], float(scores[int(i)])) for i in idx]

async def main():
    rows = load_rows()
    qvecs = await openai_client.embed([q for q,_ in CASES])
    lines=[]
    top1=0; top3=0
    lines.append('# FAQ retrieval smoke test')
    lines.append('')
    lines.append(f'- active_rows: {len(rows)}')
    lines.append(f'- cases: {len(CASES)}')
    lines.append('')
    for (query, expected), qvec in zip(CASES, qvecs):
        hits = topk(rows, qvec, 3)
        ids=[r['CorpusID'] for r,_ in hits]
        pass1 = ids[0] == expected
        pass3 = expected in ids
        top1 += int(pass1); top3 += int(pass3)
        lines.append(f'## {query}')
        lines.append(f'- expected: `{expected}`')
        lines.append(f'- result: top1={"PASS" if pass1 else "FAIL"}, top3={"PASS" if pass3 else "FAIL"}')
        for rank,(r,score) in enumerate(hits,1):
            lines.append(f"- top{rank}: `{r['CorpusID']}` score={score:.4f}｜{r['Category']}｜{r['Question']}")
        lines.append('')
    lines.insert(3, f'- top1_pass: {top1}/{len(CASES)}')
    lines.insert(4, f'- top3_pass: {top3}/{len(CASES)}')
    out=Path('tools/db/faq_retrieval_smoke_report.md')
    out.write_text('\n'.join(lines).rstrip()+'\n', encoding='utf-8')
    print(str(out))
    print(f'top1_pass={top1}/{len(CASES)} top3_pass={top3}/{len(CASES)}')

if __name__ == '__main__':
    asyncio.run(main())
