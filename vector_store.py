"""
向量存储与检索模块
使用 FAISS 存储向量并支持相似度检索
"""

import os
import pickle
import numpy as np
from typing import List, Dict, Optional, Tuple
import faiss


class VectorStore:
    """向量存储与检索类"""

    def __init__(self, dimension: int = 1024):
        """
        Args:
            dimension: 向量维度（text-embedding-v3 默认 1024）
        """
        self.dimension = dimension
        self.index = faiss.IndexFlatIP(dimension)  # 内积相似度（余弦相似度）
        self.texts: List[str] = []       # 原始文本
        self.sources: List[str] = []     # 来源标题
        self.ids: List[int] = []         # ID 列表

    def add_vectors(
        self,
        embeddings: List[List[float]],
        texts: List[str],
        sources: List[str],
    ) -> None:
        """
        添加向量到索引

        Args:
            embeddings: 向量列表
            texts: 对应的文本列表
            sources: 对应的来源列表
        """
        if not embeddings:
            return

        vectors = np.array(embeddings).astype(np.float32)
        # FAISS 内积需要 L2 归一化以实现余弦相似度
        faiss.normalize_L2(vectors)

        start_id = len(self.ids)
        self.index.add(vectors)

        for i in range(len(embeddings)):
            self.ids.append(start_id + i)
            self.texts.append(texts[i])
            self.sources.append(sources[i])

        print(f"  ✓ 已添加 {len(embeddings)} 条向量，总计 {len(self.ids)} 条")

    def search(
        self,
        query_embedding: List[float],
        top_k: int = 5,
    ) -> List[Dict]:
        """
        检索最相似的文本块

        Args:
            query_embedding: 查询向量
            top_k: 返回 top-k 结果

        Returns:
            检索结果列表，每项包含 text, source, score
        """
        if self.index.ntotal == 0:
            return []

        query_vec = np.array([query_embedding]).astype(np.float32)
        faiss.normalize_L2(query_vec)

        scores, indices = self.index.search(query_vec, min(top_k, self.index.ntotal))

        results = []
        for score, idx in zip(scores[0], indices[0]):
            if idx >= 0 and idx < len(self.texts):
                results.append({
                    "text": self.texts[idx],
                    "source": self.sources[idx],
                    "score": float(score),
                })

        return results

    def save(self, directory: str = "vector_data") -> str:
        """
        持久化保存向量索引和元数据

        Args:
            directory: 保存目录

        Returns:
            保存路径
        """
        os.makedirs(directory, exist_ok=True)

        # 保存 FAISS 索引
        index_path = os.path.join(directory, "index.faiss")
        faiss.write_index(self.index, index_path)

        # 保存元数据
        metadata = {
            "texts": self.texts,
            "sources": self.sources,
            "ids": self.ids,
            "dimension": self.dimension,
        }
        meta_path = os.path.join(directory, "metadata.pkl")
        with open(meta_path, "wb") as f:
            pickle.dump(metadata, f)

        print(f"  ✓ 已保存到 {directory}/")
        return directory

    def load(self, directory: str = "vector_data") -> bool:
        """
        加载已保存的向量索引和元数据

        Args:
            directory: 保存目录

        Returns:
            是否加载成功
        """
        index_path = os.path.join(directory, "index.faiss")
        meta_path = os.path.join(directory, "metadata.pkl")

        if not os.path.exists(index_path) or not os.path.exists(meta_path):
            print(f"  ✗ 未找到保存的向量数据: {directory}/")
            return False

        # 加载 FAISS 索引
        self.index = faiss.read_index(index_path)
        self.dimension = self.index.d

        # 加载元数据
        with open(meta_path, "rb") as f:
            metadata = pickle.load(f)
            self.texts = metadata["texts"]
            self.sources = metadata["sources"]
            self.ids = metadata["ids"]

        print(f"  ✓ 已加载 {len(self.ids)} 条向量数据")
        return True

    def clear(self) -> None:
        """清空所有数据"""
        self.index = faiss.IndexFlatIP(self.dimension)
        self.texts.clear()
        self.sources.clear()
        self.ids.clear()
        print("  ✓ 已清空所有向量数据")

    @property
    def count(self) -> int:
        """返回向量数量"""
        return self.index.ntotal


def build_vector_store(
    chunks: List[Dict[str, str]],
    save_dir: str = "vector_data",
) -> VectorStore:
    """
    从 chunks 构建向量存储

    Args:
        chunks: chunker.py 输出的 chunks 列表
        save_dir: 保存目录

    Returns:
        构建好的 VectorStore 实例
    """
    from embedding import get_embeddings_batch

    print("开始构建向量存储...")
    print(f"  共 {len(chunks)} 个文本块")

    texts = [c["text"] for c in chunks]
    sources = [c["source"] for c in chunks]

    # 批量获取向量
    print("  正在调用 Embedding API...")
    embeddings = get_embeddings_batch(texts)

    # 过滤失败的
    valid_data = [
        (emb, txt, src)
        for emb, txt, src in zip(embeddings, texts, sources)
        if emb is not None
    ]

    if not valid_data:
        print("  ✗ 所有 Embedding 均失败！")
        return VectorStore()

    valid_embs, valid_texts, valid_sources = zip(*valid_data)

    # 构建向量存储
    dimension = len(valid_embs[0])
    store = VectorStore(dimension=dimension)
    store.add_vectors(list(valid_embs), list(valid_texts), list(valid_sources))

    # 持久化保存
    store.save(save_dir)

    print(f"向量存储构建完成！共 {store.count} 条有效向量")
    return store


if __name__ == "__main__":
    # 测试
    from chunker import chunk_knowledge_base

    chunks = chunk_knowledge_base()
    store = build_vector_store(chunks)

    # 测试检索
    from embedding import get_embedding
    query = "什么是托卡马克装置？"
    print(f"\n查询: {query}")
    q_emb = get_embedding(query)
    if q_emb:
        results = store.search(q_emb, top_k=3)
        for r in results:
            print(f"\n  来源: {r['source']} (相似度: {r['score']:.4f})")
            print(f"  内容: {r['text'][:100]}...")
