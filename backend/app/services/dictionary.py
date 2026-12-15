import sqlite3
from typing import Optional

from ..database import get_db

# Starter academic, economics, finance, governance, and tech vocabulary
STARTER_DICTIONARY: list[tuple[str, str, str, str, str, str]] = [
    ("decentralization", "/diːˌsentrəlaɪˈzeɪʃən/", "n.", "分权；去中心化", "将权力或决策权从中央转移至地方或分布式节点", "C1"),
    ("fiscal", "/ˈfɪskəl/", "adj.", "财政的", "与政府税收、支出和国库相关的", "C1"),
    ("incentive", "/ɪnˈsentɪv/", "n.", "激励；动机", "促使人或机构采取特定行动的刺激因素", "B2"),
    ("jurisdiction", "/ˌdʒʊərɪsˈdɪkʃən/", "n.", "管辖权；辖区", "司法或行政权力所及的范围或地区", "C1"),
    ("exacerbate", "/ɪɡˈzæsərbeɪt/", "v.", "加剧；恶化", "使问题、糟糕局势或负面情绪进一步恶化", "C1"),
    ("disparity", "/dɪˈspærəti/", "n.", "差距；不平等", "两组事物或群体之间显著的差异", "C1"),
    ("safeguard", "/ˈseɪfɡɑːrd/", "n./v.", "保障措施；保护", "用于防止风险、滥用或损失的制度或措施", "B2"),
    ("adequate", "/ˈædɪkwət/", "adj.", "充分的；足够的", "在数量或质量上满足特定需求的", "B2"),
    ("institutional", "/ˌɪnstɪˈtjuːʃənəl/", "adj.", "制度的；机构的", "与社会体制、法律规范或组织机构相关的", "B2"),
    ("equity", "/ˈekwəti/", "n.", "股权；公平", "1. 公司股份/净资产；2. 公正与公平", "C1"),
    ("liquidity", "/lɪˈkwɪdəti/", "n.", "流动性", "资产快速转化为现金而不损失价值的能力", "C1"),
    ("inflation", "/ɪnˈfleɪʃən/", "n.", "通货膨胀", "物价总水平持续上涨、货币购买力下降", "B2"),
    ("monetary", "/ˈmʌnɪteri/", "adj.", "货币的", "与货币发行、利率和中央银行政策相关的", "C1"),
    ("volatility", "/ˌvɒləˈtɪləti/", "n.", "波动性", "价格或局势剧烈且不可预测的变化程度", "C1"),
    ("sovereign", "/ˈsɒvrɪn/", "adj./n.", "主权的；主权国家", "拥有最高独立统治权力的", "C1"),
    ("subsidy", "/ˈsʌbsədi/", "n.", "补贴；津贴", "政府为支持特定行业或群体提供的财政资金", "C1"),
    ("tariff", "/ˈtærɪf/", "n.", "关税", "政府对进出口商品征收的税费", "B2"),
    ("allocate", "/ˈæləkeɪt/", "v.", "分配；配置", "将资源、资金或时间按计划分派给特定用途", "B2"),
    ("constraint", "/kənˈstreɪnt/", "n.", "约束；限制", "限制行动自由或系统能力的条件", "B2"),
    ("empirical", "/ɪmˈpɪrɪkəl/", "adj.", "实证的；经验的", "基于观察、实验数据而非纯理论推导的", "C1"),
    ("hypothesis", "/haɪˈpɒθəsɪs/", "n.", "假设", "有待通过数据或实验进一步验证的解释", "B2"),
    ("paradigm", "/ˈpærədaɪm/", "n.", "范式；典范", "某一学科或行业内公认的思维框架或模式", "C1"),
    ("trajectory", "/trəˈdʒektəri/", "n.", "轨迹；趋势", "事物随时间演变的路径或发展方向", "C1"),
    ("resilience", "/rɪˈzɪliəns/", "n.", "韧性；恢复力", "系统或经济体在遭受冲击后快速恢复的能力", "C1"),
    ("leverage", "/ˈlevərɪdʒ/", "n./v.", "杠杆；撬动", "借用外部资源或负债放大收益的能力", "C1"),
    ("mitigate", "/ˈmɪtɪɡeɪt/", "v.", "缓解；减轻", "降低风险、伤害或负面影响的严重程度", "C1"),
    ("proliferate", "/prəˈlɪfəreɪt/", "v.", "激增；扩散", "数量或规模在短时间内迅速增加", "C2"),
    ("bottleneck", "/ˈbɒtəlnek/", "n.", "瓶颈", "限制整个流程效率或产能的关键障碍", "C1"),
    ("infrastructure", "/ˈɪnfrəstrʌktʃər/", "n.", "基础设施", "支撑社会或系统运转的底层设施", "B2"),
    ("regulatory", "/ˈreɡjələtəri/", "adj.", "监管的", "与政府制定规则并监督执行相关的", "C1"),
    ("governance", "/ˈɡʌvərnəns/", "n.", "治理", "组织、公司或国家的管理方式与权力制衡", "C1"),
    ("accountability", "/əˌkaʊntəˈbɪləti/", "n.", "问责制；责任", "对决策和结果承担解释与负责的义务", "C1"),
    ("autonomous", "/ɔːˈtɒnəməs/", "adj.", "自主的；自治的", "能够独立决策和运行而不受外部控制的", "C1"),
    ("latent", "/ˈleɪtənt/", "adj.", "潜在的；隐含的", "存在但尚未显现或激活的", "C1"),
    ("throughput", "/ˈθruːpʊt/", "n.", "吞吐量", "系统在单位时间内处理的数据或任务总量", "C1"),
    ("scalable", "/ˈskeɪləbəl/", "adj.", "可扩展的", "能够随着需求增长而平滑扩容的", "C1"),
    ("asymmetric", "/ˌeɪsɪˈmetrɪk/", "adj.", "不对称的", "双方在信息、地位或结构上不对等的", "C1"),
    ("equilibrium", "/ˌiːkwɪˈlɪbriəm/", "n.", "均衡；平衡", "供需或各方力量相互抵消达到的稳定状态", "C1"),
    ("externalities", "/ˌekstɜːrˈnælətiz/", "n.", "外部性", "经济活动对未参与交易的第三方产生的影响", "C2"),
    ("externality", "/ˌekstɜːrˈnæləti/", "n.", "外部性", "经济活动对第三方产生的溢出效应（正或负）", "C2"),
    ("compelling", "/kəmˈpelɪŋ/", "adj.", "有说服力的", "论据充分、令人信服或极具吸引力的", "C1"),
    ("nuance", "/ˈnjuːɑːns/", "n.", "细微差别", "含义、态度或数据中微妙但重要的区别", "C1"),
    ("ambiguous", "/æmˈbɪɡjuəs/", "adj.", "模棱两可的", "存在多种解释、不够明确的", "C1"),
    ("consensus", "/kənˈsensəs/", "n.", "共识", "群体内部普遍达成的共同意见", "B2"),
    ("deteriorate", "/dɪˈtɪəriəreɪt/", "v.", "恶化；退化", "状况、质量或关系持续变差", "C1"),
    ("scrutiny", "/ˈskruːtəni/", "n.", "严格审查", "仔细、深入地检查与审视", "C1"),
    ("unprecedented", "/ʌnˈpresɪdentɪd/", "adj.", "史无前例的", "此前从未发生或出现过的", "B2"),
    ("catalyst", "/ˈkætəlɪst/", "n.", "催化剂", "加速变革或事件发生的关键因素", "C1"),
    ("stagnation", "/stæɡˈneɪʃən/", "n.", "停滞", "经济或发展长期缺乏增长与活力", "C1"),
    ("consolidation", "/kənˌsɒlɪˈdeɪʃən/", "n.", "整合；并购", "行业内多家企业合并或资源集中", "C1"),
    # Core high-frequency function & general academic words (so clicking basic words always works offline)
    ("be", "/biː/", "v.", "是；存在", "系动词原形（am / is / are / was / were / been）", "A1"),
    ("was", "/wɒz/", "v.", "是（过去式）", "be 的第一、三人称单数过去式", "A1"),
    ("were", "/wɜːr/", "v.", "是（过去式）", "be 的复数及第二人称过去式；虚拟语气中用于各人称", "A1"),
    ("have", "/hæv/", "v.", "有；已经", "拥有；构成完成时助动词（has / had）", "A1"),
    ("do", "/duː/", "v.", "做；助动词", "执行动作；构成疑问或否定句（does / did）", "A1"),
    ("create", "/kriˈeɪt/", "v.", "创造；产生", "使某事物产生或形成", "A2"),
    ("compete", "/kəmˈpiːt/", "v.", "竞争", "为获得资源、市场或胜利而展开角逐", "B1"),
    ("investment", "/ɪnˈvestmənt/", "n.", "投资", "投入资金以期获得未来收益或增长", "B1"),
    ("local", "/ˈləʊkəl/", "adj.", "地方的；当地的", "属于特定地区或地方政府的", "A2"),
    ("government", "/ˈɡʌvərnmənt/", "n.", "政府", "行使国家或地方行政管理权力的机构", "A2"),
    ("different", "/ˈdɪfrənt/", "adj.", "不同的", "在性质、形式或特征上有所区别的", "A1"),
    ("across", "/əˈkrɒs/", "prep.", "跨越；遍及", "从一边到另一边，或在各个区域之间", "A2"),
    ("however", "/haʊˈevər/", "adv.", "然而；不过", "用于引出转折或对比的观点", "A2"),
    ("without", "/wɪˈðaʊt/", "prep.", "没有；缺乏", "表示缺少某种条件、事物或伴随状态", "A1"),
    ("process", "/ˈprəʊses/", "n./v.", "过程；处理", "一系列连续变化的步骤或流程", "B1"),
    ("may", "/meɪ/", "v.", "可能；可以", "表示可能性或委婉许可的情态动词", "A1"),
    ("regional", "/ˈriːdʒənəl/", "adj.", "区域的；地区的", "与特定地理或行政区域相关的", "B2"),
    ("economic", "/ˌiːkəˈnɒmɪk/", "adj.", "经济的", "与国民经济、生产、分配和消费相关的", "B1"),
    ("weaken", "/ˈwiːkən/", "v.", "削弱；减弱", "使力量、影响力或稳定性下降", "B2"),
    ("macroeconomic", "/ˌmækroʊˌiːkəˈnɒmɪk/", "adj.", "宏观经济的", "涉及整体经济总量、通胀、增长与就业的", "C1"),
    ("stability", "/stəˈbɪləti/", "n.", "稳定性", "保持稳固、不剧烈波动的状态", "B2"),
    ("suggest", "/səˈdʒest/", "v.", "表明；建议", "在学术语境中常指数据或研究“表明、暗示”", "A2"),
    ("subnational", "/ˌsʌbˈnæʃənəl/", "adj.", "地方层级的；次国家级的", "低于中央/联邦政府层级的（如省、州、市）", "C2"),
    ("authority", "/ɔːˈθɒrəti/", "n.", "权威；官方机构", "拥有决策权或管理权的部门（复数常指“当局”）", "B2"),
    ("gain", "/ɡeɪn/", "v./n.", "获得；增长", "取得权力、优势、收益或数量增加", "B1"),
    ("greater", "/ˈɡreɪtər/", "adj.", "更大的", "great 的比较级，程度或规模更高", "A2"),
    ("taxation", "/tækˈseɪʃən/", "n.", "税收制度；征税", "政府向个人或企业征收税款的行为与制度", "C1"),
    ("public", "/ˈpʌblɪk/", "adj./n.", "公共的；公众", "与全体公民或政府事务相关的", "A2"),
    ("expenditure", "/ɪkˈspendɪtʃər/", "n.", "支出；开支", "政府或机构花费的资金总额", "C1"),
    ("improve", "/ɪmˈpruːv/", "v.", "改善；提高", "使质量、效率或状况变得更好", "A2"),
    ("provide", "/prəˈvaɪd/", "v.", "提供", "供应所需物品、条件或信息（provided that 常作“前提是”）", "A2"),
    ("transparent", "/trænsˈpærənt/", "adj.", "透明的；公开的", "规则、流程或信息公开清晰、易于监督", "B2"),
    ("framework", "/ˈfreɪmwɜːrk/", "n.", "框架；体系", "支撑制度、理论或系统的基本结构", "B2"),
    ("clear", "/klɪər/", "adj.", "清晰的；明确的", "容易理解、毫无含糊的", "A1"),
    ("budget", "/ˈbʌdʒɪt/", "n.", "预算", "特定时期内的收入与支出计划", "B1"),
    ("already", "/ɔːlˈredi/", "adv.", "已经", "在当前或某时间点之前就已经完成", "A2"),
    ("rapid", "/ˈræpɪd/", "adj.", "迅速的", "在短时间内快速发生的", "B1"),
    ("technological", "/ˌteknəˈlɒdʒɪkəl/", "adj.", "技术的；科技的", "与科学技术应用相关的", "B2"),
    ("capital", "/ˈkæpɪtəl/", "n.", "资本；首都", "用于投资和生产的资金或资产", "B1"),
    ("structural", "/ˈstrʌktʃərəl/", "adj.", "结构性的", "源于系统深层结构而非短期波动的", "C1"),
    ("policymaker", "/ˈpɒləsiˌmeɪkər/", "n.", "政策制定者", "负责制定政府法规和经济政策的官员", "C1"),
    ("therefore", "/ˈðeərfɔːr/", "adv.", "因此", "用于引出逻辑推论或结果", "B1"),
    ("calibrate", "/ˈkælɪbreɪt/", "v.", "校准；精确调整", "根据反馈精细调节政策力度或仪器参数", "C2"),
    ("instrument", "/ˈɪnstrəmənt/", "n.", "工具；政策手段", "用于实现特定目标的手段或金融工具", "B2"),
    ("sustain", "/səˈsteɪn/", "v.", "维持；支撑", "使某状态长期持续下去", "B2"),
    ("rather", "/ˈrɑːðər/", "adv.", "宁可；相当", "rather than 表示“而不是”", "B1"),
    ("at the same time", "", "phrase", "与此同时", "表示两个情况同时发生或存在对比", "A2"),
    ("in place", "", "phrase", "就位；已建立", "制度、规则或措施已经实施并生效", "B1"),
    ("fiscal decentralization", "", "phrase", "财政分权", "中央向地方政府下放财政收支与税收权力的制度", "C1"),
    ("monetary policy", "", "phrase", "货币政策", "中央银行调节货币供应量与利率以稳定经济的政策", "C1"),
    ("fiscal policy", "", "phrase", "财政政策", "政府通过税收与公共支出调节宏观经济的政策", "C1"),
    ("interest rate", "", "phrase", "利率", "借贷资金的成本或收益率", "B2"),
    ("exchange rate", "", "phrase", "汇率", "两种货币之间的兑换比率", "B2"),
    ("supply chain", "", "phrase", "供应链", "从原材料采购到最终产品交付的完整网络", "B2"),
    ("value chain", "", "phrase", "价值链", "企业或产业中创造附加值的各个环节", "C1"),
    ("market share", "", "phrase", "市场份额", "某企业或产品在总市场规模中所占的比例", "B2"),
    ("economic growth", "", "phrase", "经济增长", "一个经济体产出的商品与服务总量的持续增加", "B1"),
    ("in the long run", "", "phrase", "从长远来看", "在较长时期内最终显现的趋势或结果", "B2"),
    ("in the short run", "", "phrase", "在短期内", "在较短时间跨度内的暂时性表现", "B2"),
    ("in terms of", "", "phrase", "就……而言", "从某个特定角度或维度来衡量", "B1"),
    ("on the other hand", "", "phrase", "另一方面", "用于引出对比或相反的观点", "B1"),
    ("on the contrary", "", "phrase", "恰恰相反", "用于强调与前述观点完全相反的情况", "B2"),
    ("as a result", "", "phrase", "结果；因此", "引出前面原因导致的直接后果", "A2"),
    ("account for", "", "phrase", "占比；解释", "1. 占据一定比例；2. 对某现象作出解释", "B2"),
    ("stem from", "", "phrase", "源于；起因于", "追溯某问题或现象的根本来源", "C1"),
    ("give rise to", "", "phrase", "引发；导致", "使某种情况、争端或结果产生", "C1"),
    ("bring about", "", "phrase", "促成；引起", "导致重大变化或结果发生", "B2"),
    ("carry out", "", "phrase", "执行；开展", "实施计划、研究或政策", "B1"),
    ("take into account", "", "phrase", "考虑到；顾及", "在决策或分析时将某因素纳入考量", "B2"),
    ("with respect to", "", "phrase", "关于；就……而论", "正式书面语中用于引出讨论对象", "C1"),
    ("in accordance with", "", "phrase", "依照；符合", "按照法律、规则或协议的要求", "C1"),
    ("subject to", "", "phrase", "受限于；取决于", "受某项条件、规则或审批制约", "C1"),
    ("prior to", "", "phrase", "在……之前", "正式用语，表示时间或顺序在先", "B2"),
    ("provided that", "", "phrase", "前提是；只要", "引出成立所必须满足的条件", "B2"),
    ("rather than", "", "phrase", "而不是", "用于对比并排除后者", "B1"),
    ("play a role", "", "phrase", "发挥作用", "在某过程或结果中产生一定影响", "B1"),
    ("compete for", "", "phrase", "争夺；竞争", "为获取有限资源或市场机会而竞争", "B2"),
    ("empirical evidence", "", "phrase", "实证依据", "基于实际观测或统计数据而非纯推理的证据", "C1"),
    ("public expenditure", "", "phrase", "公共支出", "政府用于基础设施、教育、医疗等公共事务的开支", "C1"),
    ("institutional safeguards", "", "phrase", "制度保障", "防止权力滥用或系统性风险的正式机制", "C1"),
]


def seed_starter_dictionary() -> None:
    with get_db() as conn:
        conn.executemany(
            """
            INSERT OR IGNORE INTO dictionary_entries (lemma, phonetic, pos, zh_short, zh_detail, cefr, source)
            VALUES (?, ?, ?, ?, ?, ?, 'builtin')
            """,
            STARTER_DICTIONARY,
        )


def lookup_word(lemma: str, conn: Optional[sqlite3.Connection] = None) -> Optional[dict]:
    key = lemma.lower().strip()
    if conn is not None:
        row = conn.execute(
            "SELECT lemma, phonetic, pos, zh_short, zh_detail, cefr, source FROM dictionary_entries WHERE lemma = ?",
            (key,),
        ).fetchone()
        return dict(row) if row else None

    with get_db() as c:
        row = c.execute(
            "SELECT lemma, phonetic, pos, zh_short, zh_detail, cefr, source FROM dictionary_entries WHERE lemma = ?",
            (key,),
        ).fetchone()
        return dict(row) if row else None


def batch_lookup_words(lemmas: list[str], conn: sqlite3.Connection) -> dict[str, dict]:
    if not lemmas:
        return {}
    unique = list({w.lower() for w in lemmas if w})
    placeholders = ",".join("?" for _ in unique)
    rows = conn.execute(
        f"SELECT lemma, phonetic, pos, zh_short, zh_detail, cefr, source FROM dictionary_entries WHERE lemma IN ({placeholders})",
        unique,
    ).fetchall()
    return {row["lemma"]: dict(row) for row in rows}
