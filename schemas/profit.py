from pydantic import BaseModel, Field
from typing import Literal

class ProfitInput(BaseModel):
    selling_price:float = Field(
        ...,
        gt=0,
        description="售价，必须大于0，单位：元"
    )
    product_cost:float = Field(
        ...,
        gt=0,
        description="进价，必须大于0，单位：元"
    )
    shipping_cost:float = Field(
        ...,
        ge=0,
        description="运费，大于等于0，单位：元"
    )
    platform_fee_rate:float = Field(
        ...,
        ge=0,
        lt=1,
        description="平台服务费率，大于0且小于1,0到1之间的小数比例，例如5%请传0.05"
    )
    return_rate:float = Field(
        ...,
        ge=0,
        lt=1,
        description="退货率，大于等于0且小于1,0到1之间的小数比例，例如5%请传0.05"
    )

class ProfitOutput(BaseModel):
    net_profit_per_order:float = Field(
        ...,
        description="扣除退货损耗与扣点后的单均真实净利，单位：元"
    )
    net_margin:float = Field(
        ...,
        le=1,
        description="真实净利率,大于等于0且小于等于1,0到1之间的小数比例，例如5%请传0.05"
    )
    break_even_price:float = Field(
        ...,
        ge=0,
        description="保本最低售价，单位：元"
    )
    risk_level:Literal["RED","YELLOW","GREEN"] = Field(
        ...,
        description="红黄绿灯风险评级"
    )
