"""双路 RAG 检索服务 -- 候选人检索 + 历史标杆检索"""

import logging

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.services.embedding import EmbeddingService

logger = logging.getLogger(__name__)

# Rank Fusion 常量
FUSION_K = 60


def _rank_fusion(vector_rank: int, bm25_rank: int, alpha: float) -> float:
    """Reciprocal Rank Fusion: 结合向量和 BM25 排名"""
    return alpha / (FUSION_K + vector_rank) + (1.0 - alpha) / (FUSION_K + bm25_rank)


def _serialize_embedding(embedding: list[float]) -> bytes:
    """将 float 列表编码为 sqlite-vec BLOB"""
    import sqlite_vec

    return sqlite_vec.serialize_float32(embedding)


def _build_in_params(prefix: str, items: list) -> tuple[str, dict]:
    """构建动态 IN (:p0, :p1, ...) 参数，避免使用数据库特定的数组语法"""
    if not items:
        raise ValueError("_build_in_params called with empty list — caller must guard this path")
    placeholders = ", ".join(f":{prefix}_{i}" for i in range(len(items)))
    params = {f"{prefix}_{i}": v for i, v in enumerate(items)}
    return f"({placeholders})", params


def _row_value(row, index: int, name: str):
    if hasattr(row, name):
        return getattr(row, name)
    return row[index]


def _collect_vector_ranks(rows) -> dict[str, tuple[int, float, str, str]]:
    """Collect first vector hit per resume, skipping invalid sqlite-vec scores."""
    vector_ranks: dict[str, tuple[int, float, str, str]] = {}
    rank = 0
    for row in rows:
        cosine_sim = _row_value(row, 3, "cosine_sim")
        if cosine_sim is None:
            continue
        rid = str(_row_value(row, 0, "resume_id"))
        if rid not in vector_ranks:
            rank += 1
            vector_ranks[rid] = (
                rank,
                float(cosine_sim),
                _row_value(row, 1, "chunk_type"),
                _row_value(row, 2, "chunk_text"),
            )
    return vector_ranks


def _collect_similar_jd_map(rows) -> dict[str, dict]:
    """Collect similar JD metadata, skipping invalid sqlite-vec scores."""
    similar_jd_map: dict[str, dict] = {}
    for row in rows:
        similarity = _row_value(row, 2, "similarity")
        if similarity is None:
            continue
        jd_id = str(_row_value(row, 0, "jd_id"))
        similar_jd_map[jd_id] = {
            "jd_title": _row_value(row, 1, "jd_title"),
            "similarity": float(similarity),
        }
    return similar_jd_map


async def ensure_fts5_tables(session: AsyncSession):
    """创建 FTS5 全文搜索虚拟表及同步触发器（幂等）"""
    # resume_chunks FTS5
    await session.execute(text("""
        CREATE VIRTUAL TABLE IF NOT EXISTS resume_chunks_fts USING fts5(
            chunk_id, chunk_text
        )
    """))
    # 索引已有数据
    await session.execute(text("""
        INSERT OR IGNORE INTO resume_chunks_fts(chunk_id, chunk_text)
        SELECT id, chunk_text FROM resume_chunks
    """))
    # 同步触发器
    await session.execute(text("DROP TRIGGER IF EXISTS rc_fts_insert"))
    await session.execute(text("DROP TRIGGER IF EXISTS rc_fts_delete"))
    await session.execute(text("DROP TRIGGER IF EXISTS rc_fts_update"))
    await session.execute(text("""
        CREATE TRIGGER rc_fts_insert AFTER INSERT ON resume_chunks
        BEGIN
            INSERT INTO resume_chunks_fts(chunk_id, chunk_text)
            VALUES (new.id, new.chunk_text);
        END
    """))
    await session.execute(text("""
        CREATE TRIGGER rc_fts_delete AFTER DELETE ON resume_chunks
        BEGIN
            DELETE FROM resume_chunks_fts
            WHERE chunk_id = old.id;
        END
    """))
    await session.execute(text("""
        CREATE TRIGGER rc_fts_update AFTER UPDATE ON resume_chunks
        BEGIN
            DELETE FROM resume_chunks_fts
            WHERE chunk_id = old.id;
            INSERT INTO resume_chunks_fts(chunk_id, chunk_text)
            VALUES (new.id, new.chunk_text);
        END
    """))

    # jd_chunks FTS5
    await session.execute(text("""
        CREATE VIRTUAL TABLE IF NOT EXISTS jd_chunks_fts USING fts5(
            chunk_id, chunk_text
        )
    """))
    await session.execute(text("""
        INSERT OR IGNORE INTO jd_chunks_fts(chunk_id, chunk_text)
        SELECT id, chunk_text FROM jd_chunks
    """))
    await session.execute(text("DROP TRIGGER IF EXISTS jdc_fts_insert"))
    await session.execute(text("DROP TRIGGER IF EXISTS jdc_fts_delete"))
    await session.execute(text("DROP TRIGGER IF EXISTS jdc_fts_update"))
    await session.execute(text("""
        CREATE TRIGGER jdc_fts_insert AFTER INSERT ON jd_chunks
        BEGIN
            INSERT INTO jd_chunks_fts(chunk_id, chunk_text)
            VALUES (new.id, new.chunk_text);
        END
    """))
    await session.execute(text("""
        CREATE TRIGGER jdc_fts_delete AFTER DELETE ON jd_chunks
        BEGIN
            DELETE FROM jd_chunks_fts
            WHERE chunk_id = old.id;
        END
    """))
    await session.execute(text("""
        CREATE TRIGGER jdc_fts_update AFTER UPDATE ON jd_chunks
        BEGIN
            DELETE FROM jd_chunks_fts
            WHERE chunk_id = old.id;
            INSERT INTO jd_chunks_fts(chunk_id, chunk_text)
            VALUES (new.id, new.chunk_text);
        END
    """))
    await session.commit()


def _sanitize_fts5_query(text: str) -> str:
    """将用户文本包裹为 FTS5 字面量短语，避免 - 等特殊字符被解析为列名"""
    escaped = text.replace('"', '""')
    return f'"{escaped}"'


class SearchService:
    """混合检索 + 双路 RAG"""

    def __init__(self, embedding_svc: EmbeddingService):
        self.emb = embedding_svc
        self.alpha = settings.hybrid_alpha

    async def search_candidates(
        self,
        session: AsyncSession,
        jd_embedding: list[float],
        jd_text: str = "",
        top_k: int = None,
        resume_statuses: list[str] | None = None,
    ) -> list[dict]:
        """
        路径①：候选人检索 — JD 向量 + BM25 混合搜索简历库

        返回: [{resume_id, chunk_type, similarity_score, chunk_text}]
        """
        if top_k is None:
            top_k = settings.top_k_candidates
        if resume_statuses is None:
            resume_statuses = ["candidate"]

        query_vec = _serialize_embedding(jd_embedding)
        bm25_query = _sanitize_fts5_query(jd_text[:1000]) if jd_text else ""
        in_clause_status, status_params = _build_in_params("status", resume_statuses)

        # 向量搜索
        vector_query = text(f"""
            WITH scored AS (
                SELECT rc.resume_id, rc.chunk_type, rc.chunk_text,
                       1.0 - vec_distance_cosine(rc.embedding, :query_vec) AS cosine_sim
                FROM resume_chunks rc
                JOIN resumes r ON r.id = rc.resume_id
                WHERE rc.embedding IS NOT NULL
                  AND r.status IN {in_clause_status}
            )
            SELECT resume_id, chunk_type, chunk_text, cosine_sim
            FROM scored
            WHERE cosine_sim IS NOT NULL
            ORDER BY cosine_sim DESC
            LIMIT :limit
        """)

        vector_result = await session.execute(
            vector_query, {"query_vec": query_vec, "limit": top_k * 3, **status_params}
        )

        # BM25 搜索
        bm25_result = None
        if bm25_query.strip():
            bm25_query_sql = text(f"""
                SELECT fts.chunk_id, rc.resume_id, rc.chunk_type, rc.chunk_text,
                       bm25(resume_chunks_fts, 0) AS bm25_score
                FROM resume_chunks_fts fts
                JOIN resume_chunks rc ON rc.id = fts.chunk_id
                JOIN resumes r ON r.id = rc.resume_id
                WHERE resume_chunks_fts MATCH :jd_text
                  AND r.status IN {in_clause_status}
                ORDER BY bm25_score
                LIMIT :limit
            """)
            bm25_result = await session.execute(
                bm25_query_sql, {"jd_text": bm25_query, "limit": top_k * 3, **status_params}
            )

        # 按 resume_id 聚合并分配排名
        vector_ranks = _collect_vector_ranks(vector_result.fetchall())

        bm25_ranks: dict[str, int] = {}
        if bm25_result is not None:
            rank = 0
            for row in bm25_result.fetchall():
                rid = str(row[1])
                if rid not in bm25_ranks:
                    rank += 1
                    bm25_ranks[rid] = rank

        # Rank Fusion
        all_ids = set(vector_ranks.keys()) | set(bm25_ranks.keys())
        fusion_scores: list[tuple[str, float, str, str]] = []
        for rid in all_ids:
            v_rank = vector_ranks[rid][0] if rid in vector_ranks else FUSION_K * 3
            b_rank = bm25_ranks[rid] if rid in bm25_ranks else FUSION_K * 3
            fusion = _rank_fusion(v_rank, b_rank, self.alpha)
            chunk_type = vector_ranks[rid][2] if rid in vector_ranks else "unknown"
            chunk_text = vector_ranks[rid][3] if rid in vector_ranks else ""
            fusion_scores.append((rid, fusion, chunk_type, chunk_text))

        fusion_scores.sort(key=lambda x: x[1], reverse=True)

        result = [
            {
                "resume_id": rid,
                "chunk_type": chunk_type,
                "chunk_text": chunk_text,
                "score": score,
            }
            for rid, score, chunk_type, chunk_text in fusion_scores[:top_k]
        ]

        logger.info(f"路径① 候选人检索: {len(fusion_scores)} 融合候选 → {len(result)} 取 top_k")
        return result

    async def search_benchmarks(
        self,
        session: AsyncSession,
        jd_embedding: list[float],
        top_k: int = None,
    ) -> list[dict]:
        """
        路径②：历史标杆检索 — JD 向量搜索相似历史 JD，找到成功入职简历

        返回: [{jd_id, jd_title, resume_id, structured_data, similarity_score}]
        """
        if top_k is None:
            top_k = settings.top_k_benchmarks

        query_vec = _serialize_embedding(jd_embedding)

        # 用窗口函数替代 DISTINCT ON
        query = text("""
            WITH scored AS (
                SELECT jc.jd_id, j.title AS jd_title,
                       1.0 - vec_distance_cosine(jc.embedding, :query_vec) AS similarity
                FROM jd_chunks jc
                JOIN jds j ON jc.jd_id = j.id
                WHERE jc.embedding IS NOT NULL
            ),
            best_per_jd AS (
                SELECT jd_id, jd_title, similarity,
                       ROW_NUMBER() OVER (
                           PARTITION BY jd_id
                           ORDER BY similarity DESC
                       ) AS rn
                FROM scored
                WHERE similarity IS NOT NULL
            )
            SELECT jd_id, jd_title, similarity
            FROM best_per_jd
            WHERE rn = 1
            ORDER BY similarity DESC
            LIMIT :limit
        """)

        result = await session.execute(
            query, {"query_vec": query_vec, "limit": top_k * 10}
        )
        similar_jd_rows = result.fetchall()

        if not similar_jd_rows:
            logger.info("路径② 历史标杆检索: 未找到相似历史 JD")
            return []

        similar_jd_map = _collect_similar_jd_map(similar_jd_rows)
        if not similar_jd_map:
            logger.info("路径② 历史标杆检索: 相似历史 JD 均无有效向量分数")
            return []
        jd_ids = list(similar_jd_map.keys())

        # 批量查询 — 用 IN 替代 ANY
        in_clause, in_params = _build_in_params("jd", jd_ids)
        hh_query = text(f"""
            SELECT hh.jd_id, hh.resume_id, j.title AS jd_title
            FROM historical_hires hh
            JOIN jds j ON hh.jd_id = j.id
            WHERE hh.jd_id IN {in_clause}
            ORDER BY hh.created_at DESC
            LIMIT :limit
        """)

        result = await session.execute(
            hh_query, {**in_params, "limit": top_k}
        )
        hire_rows = result.fetchall()

        if not hire_rows:
            return []

        # 批量获取所有简历的结构化数据
        resume_ids = [row[1] for row in hire_rows]
        in_clause2, in_params2 = _build_in_params("rid", resume_ids)
        resume_query = text(f"""
            SELECT r.id, r.structured_data
            FROM resumes r
            WHERE r.id IN {in_clause2}
        """)
        resume_result = await session.execute(
            resume_query, in_params2
        )
        resume_map = {str(row[0]): row[1] for row in resume_result.fetchall()}

        benchmarks = []
        for row in hire_rows:
            jd_id = str(row[0])
            resume_id = str(row[1])
            jd_title = row[2] or similar_jd_map.get(jd_id, {}).get("jd_title", "")
            benchmarks.append({
                "jd_id": jd_id,
                "jd_title": jd_title,
                "resume_id": resume_id,
                "structured_data": resume_map.get(resume_id),
                "similarity": similar_jd_map.get(jd_id, {}).get("similarity", 0),
            })

        logger.info(f"路径② 历史标杆检索: 找到 {len(benchmarks)} 个历史标杆")
        return benchmarks[:top_k]

    async def search_outcome_benchmarks(
        self,
        session: AsyncSession,
        jd_embedding: list[float],
        outcomes: list[str],
        top_k: int = None,
    ) -> list[dict]:
        """Search historical candidate outcomes for similar JDs."""
        if top_k is None:
            top_k = settings.top_k_benchmarks
        if not outcomes:
            return []

        query_vec = _serialize_embedding(jd_embedding)

        similar_query = text("""
            WITH scored AS (
                SELECT jc.jd_id, j.title AS jd_title,
                       1.0 - vec_distance_cosine(jc.embedding, :query_vec) AS similarity
                FROM jd_chunks jc
                JOIN jds j ON jc.jd_id = j.id
                WHERE jc.embedding IS NOT NULL
            ),
            best_per_jd AS (
                SELECT jd_id, jd_title, similarity,
                       ROW_NUMBER() OVER (
                           PARTITION BY jd_id
                           ORDER BY similarity DESC
                       ) AS rn
                FROM scored
                WHERE similarity IS NOT NULL
            )
            SELECT jd_id, jd_title, similarity
            FROM best_per_jd
            WHERE rn = 1
            ORDER BY similarity DESC
            LIMIT :limit
        """)
        result = await session.execute(
            similar_query, {"query_vec": query_vec, "limit": top_k * 10}
        )
        similar_jd_rows = result.fetchall()
        if not similar_jd_rows:
            return []

        similar_jd_map = _collect_similar_jd_map(similar_jd_rows)
        if not similar_jd_map:
            return []
        jd_ids = list(similar_jd_map.keys())

        in_clause_jd, params_jd = _build_in_params("jd", jd_ids)
        in_clause_out, params_out = _build_in_params("out", outcomes)
        all_params = {**params_jd, **params_out, "limit": top_k}

        outcome_query = text(f"""
            SELECT co.jd_id, co.resume_id, co.outcome, co.reason,
                   co.decision_notes, j.title AS jd_title
            FROM candidate_outcomes co
            JOIN jds j ON co.jd_id = j.id
            WHERE co.jd_id IN {in_clause_jd}
              AND co.outcome IN {in_clause_out}
            ORDER BY co.created_at DESC
            LIMIT :limit
        """)
        result = await session.execute(outcome_query, all_params)
        outcome_rows = result.fetchall()
        if not outcome_rows:
            return []

        resume_ids = [row[1] for row in outcome_rows]
        in_clause_rid, params_rid = _build_in_params("rid", resume_ids)
        resume_query = text(f"""
            SELECT r.id, r.structured_data
            FROM resumes r
            WHERE r.id IN {in_clause_rid}
        """)
        resume_result = await session.execute(resume_query, params_rid)
        resume_map = {str(row[0]): row[1] for row in resume_result.fetchall()}

        benchmarks = []
        for row in outcome_rows:
            jd_id = str(row[0])
            resume_id = str(row[1])
            benchmarks.append({
                "jd_id": jd_id,
                "jd_title": row[5] or similar_jd_map.get(jd_id, {}).get("jd_title", ""),
                "resume_id": resume_id,
                "outcome": row[2],
                "reason": row[3] or "",
                "decision_notes": row[4] or "",
                "structured_data": resume_map.get(resume_id),
                "similarity": similar_jd_map.get(jd_id, {}).get("similarity", 0),
            })

        logger.info("Outcome benchmark search found %s examples for %s", len(benchmarks), outcomes)
        return benchmarks[:top_k]


def get_search_service(embedding_svc: EmbeddingService) -> SearchService:
    return SearchService(embedding_svc)
