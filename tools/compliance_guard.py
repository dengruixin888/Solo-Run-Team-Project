from pydantic import ValidationError
from schemas.compliance import ComplianceInput, ComplianceOutput

# 通用广告法极限词
GENERAL_BANNED_WORDS: list[str] = [
    "最",
    "第一",
    "顶级",
    "国家级",
    "绝对",
    "100%",
    "永久",
]

# 各商品类目高危词
CATEGORY_BANNED_WORDS: dict[str, list[str]] = {
    "beauty": ["换肤", "医美级", "根治", "美白特证"],
    "food": ["减肥", "排毒", "治病"],
    "apparel": ["专柜正品", "零起球"],
    "general": [],
}


def check_compliance(params: ComplianceInput) -> ComplianceOutput:
    # 合并通用词库与对应类目词库
    target_words = GENERAL_BANNED_WORDS + CATEGORY_BANNED_WORDS.get(params.category, [])

    # 扫描文案中命中的违禁词
    hit_words = [word for word in target_words if word in params.text]

    if not hit_words:
        return ComplianceOutput(
            is_compliant=True,
            hit_words=[],
            suggestion="文案合规，未命中违禁词，可直接发布。",
        )

    hit_str = "、".join(hit_words)
    return ComplianceOutput(
        is_compliant=False,
        hit_words=hit_words,
        suggestion=f"命中以下违禁词：{hit_str}。请删改上述违规词后重新提交合规检查。",
    )


if __name__ == "__main__":
    print(ComplianceInput.model_json_schema())

    # 1. 合规文案测试（使用默认 category="general"）
    ok_input = ComplianceInput(text="这款保湿面霜质地清爽，日常补水很舒服。")
    print("合规测试:", check_compliance(ok_input))

    # 2. 违规文案测试（同时命中通用词 + 美妆类目词）
    bad_input = ComplianceInput(
        text="全网第一好用的精华，医美级换肤效果，100%有效！",
        category="beauty",
    )
    print("违规测试:", check_compliance(bad_input))

    # 3. 边界测试：空字符串应触发 ValidationError
    try:
        ComplianceInput(text="", category="food")
    except ValidationError as e:
        print("成功拦截空文案:\n", e)