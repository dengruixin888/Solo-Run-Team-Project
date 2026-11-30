from typing import Literal
from pydantic import BaseModel, Field


class ComplianceInput(BaseModel):
    text: str = Field(
        ...,
        min_length=1,
        description="待审查的商品卖点或小红书文案，必须为非空字符串",
    )
    category: Literal["beauty", "food", "apparel", "general"] = Field(
        default="general",
        description="商品类目：beauty(美妆)、food(食品)、apparel(服饰)、general(通用百货)",
    )


class ComplianceOutput(BaseModel):
    is_compliant: bool = Field(
        ...,
        description="是否合规（未命中任何违禁词为 True，否则为 False）",
    )
    hit_words: list[str] = Field(
        ...,
        description="命中的违禁词列表",
    )
    suggestion: str = Field(
        ...,
        description="审查反馈建议",
    )