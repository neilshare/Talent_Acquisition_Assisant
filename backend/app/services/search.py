"""双路 RAG 检索服务 -- 候选人检索 + 历史标杆检索"""

import logging
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.services.embedding import EmbeddingService

logger = logging.getLogger(__name__)

# Rank Fusion 常量
FUSION_K = 60


def _rank_fusion(vector_rank: int, bm25_rank: int, alpha: float) -> float:
    """Reciprocal Rank Fusion: 结合向量和 BM25 排名"""
    return alpha / (FUSION_K + vector_rank) + (1.0 - alpha) / (FUSION_K + bm25_rank)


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
    ) -> list[dict]:
        """
        路径①：候选人检索 — JD 向量 + BM25 混合搜索简历库

        返回: [{resume_id, chunk_type, similarity_score, chunk_text}]
        """
        if top_k is None:
            top_k = settings.top_k_candidates

        embedding_str = f"[{','.join(str(x) for x in jd_embedding)}]"
        bm25_query = jd_text[:1000] if jd_text else ""

        # 分别获取向量排名和 BM25 排名
        vector_query = text("""
            SELECT
                rc.resume_id,
                rc.chunk_type,
                rc.chunk_text,
                (1.0 - (rc.embedding <=> :embedding::vector)) AS cosine_sim
            FROM resume_chunks rc
            WHERE rc.embedding IS NOT NULL
            ORDER BY cosine_sim DESC
            LIMIT :limit
        """)

        bm25_query_sql = text("""
            SELECT
                rc.resume_id,
                rc.chunk_type,
                rc.chunk_text,
                ts_rank(
                    to_tsvector('simple'::regconfig, rc.chunk_text),
                    plainto_tsquery('simple'::regconfig, :jd_text)
                ) AS bm25_score
            FROM resume_chunks rc
            WHERE ts_rank(
                    to_tsvector('simple'::regconfig, rc.chunk_text),
                    plainto_tsquery('simple'::regconfig, :jd_text)
                ) > 0
            ORDER BY bm25_score DESC
            LIMIT :limit
        """)

        vector_result = await session.execute(
            vector_query,
            {"embedding": embedding_str, "limit": top_k * 3},
        )
        bm25_result = await session.execute(
            bm25_query_sql,
            {"jd_text": bm25_query, "limit": top_k * 3},
        )

        # 按 resume_id 聚合并分配排名
        vector_ranks: dict[str, tuple[int, float, str, str]] = {}
        rank = 0
        for row in vector_result.fetchall():
            rid = str(row[0])
            if rid not in vector_ranks:
                rank += 1
                vector_ranks[rid] = (rank, float(row[3]), row[1], row[2])

        bm25_ranks: dict[str, int] = {}
        rank = 0
        for row in bm25_result.fetchall():
            rid = str(row[0])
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

        embedding_str = f"[{','.join(str(x) for x in jd_embedding)}]"

        # 使用子查询修复排序：先取每 JD 最佳块，再按全局 similarity 排序
        query = text("""
            WITH best_per_jd AS (
                SELECT DISTINCT ON (jc.jd_id)
                    jc.jd_id,
                    j.title AS jd_title,
                    (1.0 - (jc.embedding <=> :embedding::vector)) AS similarity
                FROM jd_chunks jc
                JOIN jds j ON jc.jd_id = j.id
                WHERE jc.embedding IS NOT NULL
                ORDER BY jc.jd_id, similarity DESC
            )
            SELECT jd_id, jd_title, similarity
            FROM best_per_jd
            ORDER BY similarity DESC
            LIMIT :limit
        """)

        result = await session.execute(
            query, {"embedding": embedding_str, "limit": top_k * 10}
        )
        similar_jd_rows = result.fetchall()

        if not similar_jd_rows:
            logger.info("路径② 历史标杆检索: 未找到相似历史 JD")
            return []

        jd_ids = [row[0] for row in similar_jd_rows]
        similar_jd_map = {
            str(row[0]): {"jd_title": row[1], "similarity": float(row[2])}
            for row in similar_jd_rows
        }

        # 批量查询：使用 IN 子句替代 N+1 循环
        hh_query = text("""
            SELECT
                hh.jd_id,
                hh.resume_id,
                j.title AS jd_title
            FROM historical_hires hh
            JOIN jds j ON hh.jd_id = j.id
            WHERE hh.jd_id = ANY(:jd_ids)
            ORDER BY hh.created_at DESC
            LIMIT :limit
        """)

        result = await session.execute(
            hh_query, {"jd_ids": jd_ids, "limit": top_k}
        )
        hire_rows = result.fetchall()

        if not hire_rows:
            return []

        # 批量获取所有简历的结构化数据
        resume_ids = [row[1] for row in hire_rows]
        resume_query = text("""
            SELECT r.id, r.structured_data
            FROM resumes r
            WHERE r.id = ANY(:resume_ids)
        """)
        resume_result = await session.execute(
            resume_query, {"resume_ids": resume_ids}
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

        embedding_str = f"[{','.join(str(x) for x in jd_embedding)}]"
        similar_query = text("""
            WITH best_per_jd AS (
                SELECT DISTINCT ON (jc.jd_id)
                    jc.jd_id,
                    j.title AS jd_title,
                    (1.0 - (jc.embedding <=> :embedding::vector)) AS similarity
                FROM jd_chunks jc
                JOIN jds j ON jc.jd_id = j.id
                WHERE jc.embedding IS NOT NULL
                ORDER BY jc.jd_id, similarity DESC
            )
            SELECT jd_id, jd_title, similarity
            FROM best_per_jd
            ORDER BY similarity DESC
            LIMIT :limit
        """)
        result = await session.execute(
            similar_query, {"embedding": embedding_str, "limit": top_k * 10}
        )
        similar_jd_rows = result.fetchall()
        if not similar_jd_rows:
            return []

        jd_ids = [row[0] for row in similar_jd_rows]
        similar_jd_map = {
            str(row[0]): {"jd_title": row[1], "similarity": float(row[2])}
            for row in similar_jd_rows
        }

        outcome_query = text("""
            SELECT
                co.jd_id,
                co.resume_id,
                co.outcome,
                co.reason,
                co.decision_notes,
                j.title AS jd_title
            FROM candidate_outcomes co
            JOIN jds j ON co.jd_id = j.id
            WHERE co.jd_id = ANY(:jd_ids)
              AND co.outcome = ANY(:outcomes)
            ORDER BY co.created_at DESC
            LIMIT :limit
        """)
        result = await session.execute(
            outcome_query, {"jd_ids": jd_ids, "outcomes": outcomes, "limit": top_k}
        )
        outcome_rows = result.fetchall()
        if not outcome_rows:
            return []

        resume_ids = [row[1] for row in outcome_rows]
        resume_query = text("""
            SELECT r.id, r.structured_data
            FROM resumes r
            WHERE r.id = ANY(:resume_ids)
        """)
        resume_result = await session.execute(
            resume_query, {"resume_ids": resume_ids}
        )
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
