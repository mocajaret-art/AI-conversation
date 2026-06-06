"""
知识库构建脚本
运行此脚本将：读取知识库 → 切分 → 向量化 → 存入向量存储
"""

import os
import sys


def main():
    """构建知识库向量存储"""
    print("=" * 50)
    print("  知识库向量存储构建工具")
    print("=" * 50)

    # 1. 加载 API Key
    print("\n[1/4] 加载 API Key...")
    from embedding import load_api_key
    load_api_key()
    print("  ✓ API Key 已加载")

    # 2. 切分知识库
    print("\n[2/4] 切分知识库...")
    from chunker import chunk_knowledge_base
    chunks = chunk_knowledge_base()
    print(f"  ✓ 共切分为 {len(chunks)} 个文本块")

    # 3. 构建向量存储
    print("\n[3/4] 构建向量存储（调用 Embedding API）...")
    from vector_store import build_vector_store
    store = build_vector_store(chunks, save_dir="vector_data")

    if store.count == 0:
        print("\n  ✗ 构建失败！请检查 API Key 和网络连接。")
        sys.exit(1)

    # 4. 测试检索
    print("\n[4/4] 测试检索...")
    from embedding import get_embedding
    test_queries = [
        "什么是托卡马克装置？",
        "核聚变有哪些技术瓶颈？",
        "劳森判据是什么？",
    ]

    for query in test_queries:
        print(f"\n  查询: {query}")
        q_emb = get_embedding(query)
        if q_emb:
            results = store.search(q_emb, top_k=2)
            for r in results:
                print(f"    → [{r['source']}] (相似度: {r['score']:.4f})")
                print(f"       {r['text'][:60]}...")

    print("\n" + "=" * 50)
    print("  知识库构建完成！")
    print(f"  向量数量: {store.count}")
    print("  数据保存位置: vector_data/")
    print("=" * 50)


if __name__ == "__main__":
    main()
