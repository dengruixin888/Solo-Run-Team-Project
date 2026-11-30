from pydantic import ValidationError
from schemas.profit import ProfitInput, ProfitOutput

def calculate_profit(params: ProfitInput) -> ProfitOutput:
    # 1. 有效成交系数 k
    k = (1 - params.return_rate) * (1 - params.platform_fee_rate)
    
    # 2. 有效单均毛收入 & 有效单均总成本
    effective_revenue = params.selling_price * k
    effective_cost = params.product_cost * (1 - params.return_rate) + params.shipping_cost
    
    # 3. 单均真实净利、真实净利率、保本最低售价
    net_profit = round(effective_revenue - effective_cost, 2)
    net_margin = round(net_profit / params.selling_price, 4)
    break_even_price = round(effective_cost / k, 2)
    
    # 4. 风险灯号判定
    if net_profit <= 0:
        risk_level = "RED"
    elif net_margin < 0.15:
        risk_level = "YELLOW"
    else:
        risk_level = "GREEN"
        
    return ProfitOutput(
        net_profit_per_order=net_profit,
        net_margin=net_margin,
        break_even_price=break_even_price,
        risk_level=risk_level,
    )

if __name__ == "__main__":
    print(ProfitInput.model_json_schema())
    # params = ProfitInput(selling_price=100, product_cost=30, shipping_cost=6, platform_fee_rate=0.05, return_rate=0.20)
    # result = calculate_profit(params)
    # print(result)
    # try:
    #     ProfitInput(selling_price=100, product_cost=30, shipping_cost=6, platform_fee_rate=0.05, return_rate=20)
    # except ValidationError as e:
    #     print(e)