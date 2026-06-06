"""
向量化模块
调用通义千问 Embedding API 将文本转化为向量
"""

import os
from typing import List, Optional
import dashscope
from dashscope import TextEmbedding


# 从 .env 加载 API Key
def load_api_key():
    """从 .env 文件加载 DASHSCOPE_API_KEY 并设置到 dashscope"""
    env_path = os.path.join(os.path.dirname(__file__), ".env")
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line.startswith("DASHSCOPE_API_KEY="):
                    key = line.split("=", 1)[1].strip()
                    dashscope.api_key = key
                    os.environ["DASHSCOPE_API_KEY"] = key
                    return key
    # 如果环境变量已设置
    env_key = os.environ.get("DASHSCOPE_API_KEY")
    if env_key:
        dashscope.api_key = env_key
    return env_key


# 初始化 API Key
load_api_key()


def get_embedding(
    text: str,
    model: str = "text-embedding-v3",
) -> Optional[List[float]]:
    """
    将单条文本转化为向量

    Args:
        text: 输入文本
        model: 通义千问 Embedding 模型名

    Returns:
        向量列表，失败返回 None
    """
    try:
        resp = TextEmbedding.call(
            model=model,
            input=text,
        )
        if resp.status_code == 200:
            return resp.output["embeddings"][0]["embedding"]
        else:
            print(f"Embedding API 调用失败: {resp.status_code} - {resp.message}")
            return None
    except Exception as e:
        print(f"Embedding 异常: {e}")
        return None


def get_embeddings_batch(
    texts: List[str],
    model: str = "text-embedding-v3",
    batch_size: int = 10,
) -> List[Optional[List[float]]]:
    """
    批量将文本转化为向量

    Args:
        texts: 文本列表
        model: 通义千问 Embedding 模型名
        batch_size: 每批处理数量

    Returns:
        向量列表，对应每个文本
    """
    all_embeddings = []
    for i in range(0, len(texts), batch_size):
        batch = texts[i : i + batch_size]
        try:
            resp = TextEmbedding.call(
                model=model,
                input=batch,
            )
            if resp.status_code == 200:
                batch_embeddings = [
                    item["embedding"] for item in resp.output["embeddings"]
                ]
                all_embeddings.extend(batch_embeddings)
                print(f"  ✓ 已处理 {i + len(batch)}/{len(texts)} 条")
            else:
                print(f"批量 Embedding 失败: {resp.status_code} - {resp.message}")
                all_embeddings.extend([None] * len(batch))
        except Exception as e:
            print(f"批量 Embedding 异常: {e}")
            all_embeddings.extend([None] * len(batch))

    return all_embeddings


if __name__ == "__main__":
    # 测试
    test_text = "核聚变是未来清洁低碳能源的核心发展方向"
    emb = get_embedding(test_text)
    if emb:
        print(f"向量维度: {len(emb)}")
        print(f"前10个值: {emb[:10]}")
