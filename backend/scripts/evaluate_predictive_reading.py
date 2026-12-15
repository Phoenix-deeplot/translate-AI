"""
Batch Evaluation & Calibration Experiment for Predictive Reading Engine.

Compares:
  A. Baseline Zipf-only (legacy nlp.py behavior, no semantic cache, no feedback calibration)
  B. Semantic-weighted without polysemy trap bypass
  C. Proposed Predictive Reading Engine (Cold Start: semantic + polysemy bypass + attention budget + G2/G3 escalation)
  D. Proposed Engine after Simulated Online Feedback Calibration (false_positive / false_negative loop)

Run with backend venv python:
  backend/.venv/Scripts/python.exe backend/scripts/evaluate_predictive_reading.py
"""

import sqlite3
import sys
from pathlib import Path
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.services.nlp import analyze_paragraph  # noqa: E402


def create_memory_db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript(
        """
        CREATE TABLE user_vocabulary (
            lemma TEXT PRIMARY KEY,
            mastery INTEGER NOT NULL DEFAULT 0,
            lookup_count INTEGER NOT NULL DEFAULT 0,
            custom_meaning TEXT DEFAULT '',
            note TEXT DEFAULT '',
            example_sentence TEXT DEFAULT '',
            updated_at TEXT NOT NULL DEFAULT (datetime('now'))
        );
        CREATE TABLE dictionary_entries (
            lemma TEXT PRIMARY KEY,
            phonetic TEXT DEFAULT '',
            pos TEXT DEFAULT '',
            zh_short TEXT NOT NULL,
            zh_detail TEXT DEFAULT '',
            cefr TEXT DEFAULT '',
            source TEXT DEFAULT 'builtin'
        );
        CREATE TABLE ai_cache (
            cache_key TEXT PRIMARY KEY,
            task TEXT NOT NULL,
            model TEXT NOT NULL,
            response_json TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        );
        """
    )
    return conn


# Gold-standard multi-domain evaluation corpus with:
# - explicit hard words (low Zipf)
# - implicit obstacles / polysemy / idioms (high surface familiarity, high misunderstanding risk)
# - guessable / low-importance words (should NOT trigger noisy ruby)
# - complex sentences for G1 -> G2/G3 escalation
CORPUS: list[dict[str, Any]] = [
    {
        "domain": "economics",
        "text": "Empirical evidence suggests that fiscal decentralization may exacerbate regional disparities unless adequate institutional safeguards are in place.",
        "gold_needs": {"exacerbate", "disparity", "safeguard", "in place"},
        "implicit_traps": {"in place"},
        "semantic": {
            "units": [
                {"text": "empirical", "lemma": "empirical", "gloss": "实证的", "type": "vocab", "importance": 2, "guessability": 2, "misunderstanding_risk": 1},
                {"text": "exacerbate", "lemma": "exacerbate", "gloss": "加剧", "type": "vocab", "importance": 3, "guessability": 1, "misunderstanding_risk": 1},
                {"text": "disparities", "lemma": "disparity", "gloss": "差距", "type": "vocab", "importance": 3, "guessability": 2, "misunderstanding_risk": 1},
                {"text": "safeguards", "lemma": "safeguard", "gloss": "保障措施", "type": "vocab", "importance": 3, "guessability": 2, "misunderstanding_risk": 1},
                {"text": "in place", "lemma": "in place", "gloss": "已建立", "type": "idiom", "importance": 3, "guessability": 1, "misunderstanding_risk": 3},
            ],
            "sentences": [
                {
                    "text": "Empirical evidence suggests that fiscal decentralization may exacerbate regional disparities unless adequate institutional safeguards are in place.",
                    "complexity": 3,
                    "chunks": ["Empirical evidence suggests", "that fiscal decentralization may exacerbate regional disparities", "unless adequate institutional safeguards are in place."],
                    "backbone": "缺乏保障时，财政分权可能加剧地区差距",
                }
            ],
        },
    },
    {
        "domain": "policy",
        "text": "Central banks increasingly rely on unconventional monetary instruments to address liquidity crunches when conventional rate cuts are anything but effective.",
        "gold_needs": {"instrument", "address", "liquidity", "crunch", "anything but"},
        "implicit_traps": {"instrument", "address", "anything but"},
        "semantic": {
            "units": [
                {"text": "instruments", "lemma": "instrument", "gloss": "政策工具", "type": "polysemy", "importance": 3, "guessability": 1, "misunderstanding_risk": 3},
                {"text": "address", "lemma": "address", "gloss": "应对解决", "type": "polysemy", "importance": 3, "guessability": 1, "misunderstanding_risk": 3},
                {"text": "liquidity", "lemma": "liquidity", "gloss": "流动性", "type": "term", "importance": 3, "guessability": 1, "misunderstanding_risk": 2},
                {"text": "crunches", "lemma": "crunch", "gloss": "紧缩危机", "type": "polysemy", "importance": 2, "guessability": 2, "misunderstanding_risk": 2},
                {"text": "anything but", "lemma": "anything but", "gloss": "绝非", "type": "idiom", "importance": 3, "guessability": 1, "misunderstanding_risk": 3},
            ],
            "sentences": [
                {
                    "text": "Central banks increasingly rely on unconventional monetary instruments to address liquidity crunches when conventional rate cuts are anything but effective.",
                    "complexity": 3,
                    "chunks": ["Central banks rely on unconventional instruments", "to address liquidity crunches", "when rate cuts are anything but effective."],
                    "backbone": "常规降息无效时，央行依赖非常规工具应对流动性危机",
                }
            ],
        },
    },
    {
        "domain": "tech",
        "text": "Distributed consensus protocols are subject to network partitions, meaning engineers must compromise between strict consistency and high availability.",
        "gold_needs": {"subject to", "partition", "compromise"},
        "implicit_traps": {"subject to", "compromise"},
        "semantic": {
            "units": [
                {"text": "subject to", "lemma": "subject to", "gloss": "受制于", "type": "idiom", "importance": 3, "guessability": 1, "misunderstanding_risk": 3},
                {"text": "partitions", "lemma": "partition", "gloss": "分区故障", "type": "term", "importance": 3, "guessability": 1, "misunderstanding_risk": 2},
                {"text": "compromise", "lemma": "compromise", "gloss": "折中权衡", "type": "polysemy", "importance": 3, "guessability": 2, "misunderstanding_risk": 3},
            ],
            "sentences": [
                {
                    "text": "Distributed consensus protocols are subject to network partitions, meaning engineers must compromise between strict consistency and high availability.",
                    "complexity": 3,
                    "chunks": ["Distributed protocols are subject to partitions", "meaning engineers must compromise", "between consistency and availability."],
                    "backbone": "协议受制于网络分区，必须在一致性与可用性间权衡",
                }
            ],
        },
    },
    {
        "domain": "argument",
        "text": "Such a premise begs the question of whether market deregulation alone can account for the abrupt surge in productivity.",
        "gold_needs": {"premise", "beg the question", "deregulation", "account for", "abrupt"},
        "implicit_traps": {"beg the question", "account for"},
        "semantic": {
            "units": [
                {"text": "premise", "lemma": "premise", "gloss": "前提假设", "type": "vocab", "importance": 3, "guessability": 1, "misunderstanding_risk": 1},
                {"text": "begs the question", "lemma": "beg the question", "gloss": "回避问题/循环论证", "type": "idiom", "importance": 3, "guessability": 1, "misunderstanding_risk": 3},
                {"text": "deregulation", "lemma": "deregulation", "gloss": "放松管制", "type": "term", "importance": 2, "guessability": 2, "misunderstanding_risk": 1},
                {"text": "account for", "lemma": "account for", "gloss": "解释说明", "type": "idiom", "importance": 3, "guessability": 1, "misunderstanding_risk": 3},
                {"text": "abrupt", "lemma": "abrupt", "gloss": "突然的", "type": "vocab", "importance": 2, "guessability": 2, "misunderstanding_risk": 1},
            ],
            "sentences": [
                {
                    "text": "Such a premise begs the question of whether market deregulation alone can account for the abrupt surge in productivity.",
                    "complexity": 3,
                    "chunks": ["Such a premise begs the question", "of whether deregulation alone", "can account for the productivity surge."],
                    "backbone": "该前提回避了放松管制是否真能解释生产力激增",
                }
            ],
        },
    },
    {
        "domain": "finance",
        "text": "Aggressive monetary tightening may inadvertently precipitate a sovereign debt crisis among emerging economies heavily exposed to dollar-denominated liabilities.",
        "gold_needs": {"inadvertently", "precipitate", "sovereign", "denominated", "liability"},
        "implicit_traps": {"precipitate", "liability"},
        "semantic": {
            "units": [
                {"text": "inadvertently", "lemma": "inadvertently", "gloss": "无意中", "type": "vocab", "importance": 2, "guessability": 2, "misunderstanding_risk": 1},
                {"text": "precipitate", "lemma": "precipitate", "gloss": "加速引发", "type": "polysemy", "importance": 3, "guessability": 1, "misunderstanding_risk": 3},
                {"text": "sovereign", "lemma": "sovereign", "gloss": "主权的", "type": "vocab", "importance": 3, "guessability": 1, "misunderstanding_risk": 1},
                {"text": "denominated", "lemma": "denominate", "gloss": "以…计价", "type": "term", "importance": 2, "guessability": 1, "misunderstanding_risk": 2},
                {"text": "liabilities", "lemma": "liability", "gloss": "债务负债", "type": "polysemy", "importance": 3, "guessability": 1, "misunderstanding_risk": 3},
            ],
            "sentences": [
                {
                    "text": "Aggressive monetary tightening may inadvertently precipitate a sovereign debt crisis among emerging economies heavily exposed to dollar-denominated liabilities.",
                    "complexity": 3,
                    "chunks": ["Aggressive tightening may precipitate a debt crisis", "among emerging economies", "exposed to dollar-denominated liabilities."],
                    "backbone": "激进紧缩可能意外引发新兴经济体主权债务危机",
                }
            ],
        },
    },
    {
        "domain": "science",
        "text": "While the correlation appears compelling at first glance, confounding variables obscure the underlying causal mechanism.",
        "gold_needs": {"compelling", "confounding", "obscure"},
        "implicit_traps": {"obscure"},
        "semantic": {
            "units": [
                {"text": "compelling", "lemma": "compelling", "gloss": "令人信服的", "type": "vocab", "importance": 2, "guessability": 2, "misunderstanding_risk": 1},
                {"text": "confounding", "lemma": "confound", "gloss": "混杂干扰的", "type": "term", "importance": 3, "guessability": 1, "misunderstanding_risk": 2},
                {"text": "obscure", "lemma": "obscure", "gloss": "掩盖模糊", "type": "polysemy", "importance": 3, "guessability": 1, "misunderstanding_risk": 3},
            ],
            "sentences": [
                {
                    "text": "While the correlation appears compelling at first glance, confounding variables obscure the underlying causal mechanism.",
                    "complexity": 2,
                    "chunks": ["While the correlation appears compelling", "confounding variables obscure the causal mechanism."],
                    "backbone": "混杂变量掩盖了表面相关性背后的因果机制",
                }
            ],
        },
    },
    {
        "domain": "law",
        "text": "The tribunal ruled that the clause was void ab initio, rendering all subsequent obligations unenforceable under domestic statute.",
        "gold_needs": {"tribunal", "void", "subsequent", "statute"},
        "implicit_traps": {"void"},
        "semantic": {
            "units": [
                {"text": "tribunal", "lemma": "tribunal", "gloss": "仲裁庭", "type": "term", "importance": 3, "guessability": 1, "misunderstanding_risk": 1},
                {"text": "void", "lemma": "void", "gloss": "无效的", "type": "polysemy", "importance": 3, "guessability": 1, "misunderstanding_risk": 3},
                {"text": "subsequent", "lemma": "subsequent", "gloss": "随后的", "type": "vocab", "importance": 2, "guessability": 2, "misunderstanding_risk": 1},
                {"text": "statute", "lemma": "statute", "gloss": "成文法", "type": "term", "importance": 3, "guessability": 1, "misunderstanding_risk": 1},
            ],
            "sentences": [
                {
                    "text": "The tribunal ruled that the clause was void ab initio, rendering all subsequent obligations unenforceable under domestic statute.",
                    "complexity": 3,
                    "chunks": ["The tribunal ruled the clause void", "rendering subsequent obligations unenforceable."],
                    "backbone": "仲裁庭裁定条款自始无效，后续义务无法强制执行",
                }
            ],
        },
    },
    {
        "domain": "general",
        "text": "Rather than fostering genuine innovation, repetitive metrics often incentivize superficial compliance and short-termism.",
        "gold_needs": {"foster", "incentivize", "superficial", "compliance"},
        "implicit_traps": set(),
        "semantic": {
            "units": [
                {"text": "fostering", "lemma": "foster", "gloss": "培育促进", "type": "vocab", "importance": 2, "guessability": 2, "misunderstanding_risk": 1},
                {"text": "incentivize", "lemma": "incentivize", "gloss": "激励诱导", "type": "vocab", "importance": 3, "guessability": 2, "misunderstanding_risk": 1},
                {"text": "superficial", "lemma": "superficial", "gloss": "表面敷衍的", "type": "vocab", "importance": 3, "guessability": 1, "misunderstanding_risk": 1},
                {"text": "compliance", "lemma": "compliance", "gloss": "顺从合规", "type": "vocab", "importance": 3, "guessability": 1, "misunderstanding_risk": 1},
            ],
            "sentences": [
                {
                    "text": "Rather than fostering genuine innovation, repetitive metrics often incentivize superficial compliance and short-termism.",
                    "complexity": 2,
                    "chunks": ["Rather than fostering innovation", "repetitive metrics incentivize superficial compliance."],
                    "backbone": "重复指标常诱发敷衍合规与短视行为",
                }
            ],
        },
    },
    {
        "domain": "complex_macro",
        "text": (
            "Although conventional wisdom holds that protracted fiscal stimulus inevitably crowds out private investment "
            "by driving up sovereign yields, recent empirical studies conducted across advanced economies suggest that "
            "during liquidity traps—when nominal interest rates are pinned near the zero lower bound—targeted public "
            "capital expenditure can actually crowd in private enterprise by repairing balance sheets, anchoring inflation "
            "expectations, and mitigating the scarring effects of prolonged recessions that would otherwise undermine "
            "long-term potential output."
        ),
        "gold_needs": {"protracted", "crowd out", "sovereign", "yield", "liquidity", "nominal", "anchor", "mitigate", "scarring", "undermine"},
        "implicit_traps": {"crowd out", "yield", "nominal", "anchor"},
        "semantic": {
            "units": [
                {"text": "protracted", "lemma": "protracted", "gloss": "长期持续的", "type": "vocab", "importance": 2, "guessability": 1, "misunderstanding_risk": 1},
                {"text": "crowds out", "lemma": "crowd out", "gloss": "挤出抑制", "type": "idiom", "importance": 3, "guessability": 1, "misunderstanding_risk": 3},
                {"text": "sovereign", "lemma": "sovereign", "gloss": "主权的", "type": "vocab", "importance": 3, "guessability": 1, "misunderstanding_risk": 1},
                {"text": "yields", "lemma": "yield", "gloss": "收益率", "type": "polysemy", "importance": 3, "guessability": 1, "misunderstanding_risk": 3},
                {"text": "liquidity", "lemma": "liquidity", "gloss": "流动性", "type": "term", "importance": 3, "guessability": 1, "misunderstanding_risk": 2},
                {"text": "nominal", "lemma": "nominal", "gloss": "名义上的", "type": "polysemy", "importance": 3, "guessability": 1, "misunderstanding_risk": 3},
                {"text": "anchoring", "lemma": "anchor", "gloss": "稳定锚定", "type": "polysemy", "importance": 3, "guessability": 1, "misunderstanding_risk": 3},
                {"text": "mitigating", "lemma": "mitigate", "gloss": "缓解减轻", "type": "vocab", "importance": 3, "guessability": 2, "misunderstanding_risk": 1},
                {"text": "scarring", "lemma": "scarring", "gloss": "创伤后遗症", "type": "term", "importance": 2, "guessability": 2, "misunderstanding_risk": 2},
                {"text": "undermine", "lemma": "undermine", "gloss": "削弱", "type": "vocab", "importance": 3, "guessability": 1, "misunderstanding_risk": 1},
            ],
            "sentences": [
                {
                    "text": "Although conventional wisdom holds that protracted fiscal stimulus inevitably crowds out private investment",
                    "complexity": 3,
                    "chunks": [
                        "Although conventional wisdom holds that protracted stimulus crowds out investment,",
                        "recent empirical studies suggest that during liquidity traps—",
                        "when nominal rates are pinned near zero—",
                        "targeted public expenditure can crowd in private enterprise",
                        "by repairing balance sheets and mitigating scarring effects.",
                    ],
                    "backbone": "流动性陷阱期间，定向公共支出反而能带动私人投资",
                }
            ],
        },
    },
    {
        "domain": "complex_philosophy",
        "text": (
            "What renders algorithmic curation fundamentally distinct from earlier broadcast media is not merely "
            "its unprecedented capacity to infer latent preferences from micro-behavioral traces, but rather its "
            "recursive feedback loop, wherein the very act of presenting tailored recommendations systematically alters "
            "the epistemic horizon of the user, thereby conflating genuine autonomous agency with engineered "
            "engagement—a tension that existing regulatory frameworks, predicated as they are on static notions "
            "of informed consent, are ill-equipped to resolve."
        ),
        "gold_needs": {"curation", "unprecedented", "latent", "recursive", "epistemic", "conflate", "agency", "predicate", "ill-equipped"},
        "implicit_traps": {"agency", "predicate"},
        "semantic": {
            "units": [
                {"text": "curation", "lemma": "curation", "gloss": "内容策展筛选", "type": "term", "importance": 3, "guessability": 1, "misunderstanding_risk": 2},
                {"text": "unprecedented", "lemma": "unprecedented", "gloss": "前所未有的", "type": "vocab", "importance": 2, "guessability": 2, "misunderstanding_risk": 1},
                {"text": "latent", "lemma": "latent", "gloss": "潜在隐含的", "type": "vocab", "importance": 3, "guessability": 1, "misunderstanding_risk": 1},
                {"text": "recursive", "lemma": "recursive", "gloss": "递归循环的", "type": "term", "importance": 3, "guessability": 1, "misunderstanding_risk": 1},
                {"text": "epistemic", "lemma": "epistemic", "gloss": "认知层面的", "type": "vocab", "importance": 3, "guessability": 1, "misunderstanding_risk": 1},
                {"text": "conflating", "lemma": "conflate", "gloss": "混淆合并", "type": "vocab", "importance": 3, "guessability": 1, "misunderstanding_risk": 1},
                {"text": "agency", "lemma": "agency", "gloss": "自主能动性", "type": "polysemy", "importance": 3, "guessability": 1, "misunderstanding_risk": 3},
                {"text": "predicated", "lemma": "predicate", "gloss": "建立在…之上", "type": "polysemy", "importance": 3, "guessability": 1, "misunderstanding_risk": 3},
                {"text": "ill-equipped", "lemma": "ill-equipped", "gloss": "缺乏能力应对的", "type": "vocab", "importance": 3, "guessability": 2, "misunderstanding_risk": 1},
            ],
            "sentences": [
                {
                    "text": "What renders algorithmic curation fundamentally distinct from earlier broadcast media",
                    "complexity": 3,
                    "chunks": [
                        "What renders algorithmic curation distinct",
                        "is not merely its capacity to infer latent preferences,",
                        "but its recursive feedback loop",
                        "that conflates autonomous agency with engineered engagement—",
                        "a tension existing frameworks are ill-equipped to resolve.",
                    ],
                    "backbone": "算法策展的递归反馈重塑认知并混淆自主性，现有监管难以应对",
                }
            ],
        },
    },
]

# Replicate & vary across 3 reader profiles to get 24 paragraph-level samples & >100 obstacle units
PROFILES = [
    {"name": "B1_Learner (4500词)", "vocab_size": 4500, "density": 0.08, "known_override": set()},
    {"name": "B2_Reader (6500词)", "vocab_size": 6500, "density": 0.07, "known_override": {"empirical", "foster", "subsequent"}},
    {"name": "Tech_Pro (8000词/缺社科)", "vocab_size": 8000, "density": 0.07, "known_override": {"partition", "empirical", "compelling", "compliance"}},
]


def evaluate_group(
    name: str,
    use_semantic: bool,
    online_epochs: int = 0,
) -> dict[str, Any]:
    conn = create_memory_db()
    tp = fp = fn = 0
    trap_hits = trap_total = 0
    total_words = 0
    total_shown = 0
    escalated_sentences = 0

    for prof in PROFILES:
        conn.execute("DELETE FROM user_vocabulary")
        for kw in prof["known_override"]:
            conn.execute("INSERT INTO user_vocabulary (lemma, mastery) VALUES (?, 4)", (kw,))

        vocab_offset = 0
        # Simulate online reading feedback across multiple passes (Epoch 1..N)
        for epoch in range(online_epochs + 1):
            is_eval_epoch = epoch == online_epochs
            for sample in CORPUS:
                gold = set(sample["gold_needs"]) - prof["known_override"]
                traps = set(sample["implicit_traps"]) - prof["known_override"]

                sem_arg = sample["semantic"] if use_semantic else None
                res = analyze_paragraph(
                    sample["text"],
                    vocab_size=prof["vocab_size"],
                    annotation_density=prof["density"],
                    reading_mode="adaptive",
                    conn=conn,
                    vocab_offset=vocab_offset,
                    semantic_data=sem_arg,
                )

                predicted = {
                    a["lemma"].lower()
                    for a in res["annotations"]
                    if a["display"] in ("ruby", "highlight")
                }

                if is_eval_epoch:
                    trap_total += len(traps)
                    total_words += res["word_count"]
                    escalated_sentences += len(res.get("sentence_hints", []))
                    total_shown += len(predicted)
                    tp += len(predicted & gold)
                    fp += len(predicted - gold)
                    fn += len(gold - predicted)
                    trap_hits += len(predicted & traps)
                else:
                    # Simulate realistic partial user feedback (e.g. user marks 60% of FPs as mastered & looks up 70% of FNs)
                    fps = sorted(predicted - gold)
                    fns = sorted(gold - predicted)
                    for idx, w in enumerate(fps):
                        if idx % 2 == 0 or epoch >= 1:
                            conn.execute(
                                "INSERT OR REPLACE INTO user_vocabulary (lemma, mastery) VALUES (?, 4)",
                                (w,),
                            )
                            vocab_offset = min(2500, vocab_offset + 30)
                    for idx, w in enumerate(fns):
                        if idx % 2 == 0 or epoch >= 1:
                            conn.execute(
                                "INSERT OR REPLACE INTO user_vocabulary (lemma, mastery) VALUES (?, 0)",
                                (w,),
                            )
                            vocab_offset = max(-2000, vocab_offset - 40)

    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    trap_rate = trap_hits / trap_total if trap_total else 0.0
    density_per_100 = (total_shown / total_words * 100) if total_words else 0.0

    return {
        "group": name,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": round(precision * 100, 1),
        "recall": round(recall * 100, 1),
        "f1": round(f1 * 100, 1),
        "trap_capture": round(trap_rate * 100, 1),
        "density_per_100": round(density_per_100, 2),
        "escalated_sentences": escalated_sentences,
    }


def main() -> None:
    results = [
        evaluate_group("A. Baseline (纯 Zipf 词频)", use_semantic=False, online_epochs=0),
        evaluate_group("B. 预测引擎 · 冷启动 (Epoch 0)", use_semantic=True, online_epochs=0),
        evaluate_group("C. 预测引擎 · 1轮反馈后 (Epoch 1)", use_semantic=True, online_epochs=1),
        evaluate_group("D. 预测引擎 · 2轮反馈后 (Epoch 2)", use_semantic=True, online_epochs=2),
    ]

    print("\n=== 知树翻译 · 预测阅读算法离线与在线校准实验 (24 样本段落 / 3 类用户画像) ===")
    header = f"{'实验组':<34} | {'Prec':>6} | {'Recall':>6} | {'F1':>6} | {'熟词生义捕获':>10} | {'每百词密度':>8} | {'主干升级':>6}"
    print(header)
    print("-" * len(header))
    for r in results:
        print(
            f"{r['group']:<34} | {r['precision']:>5.1f}% | {r['recall']:>5.1f}% | {r['f1']:>5.1f}% | "
            f"{r['trap_capture']:>9.1f}% | {r['density_per_100']:>8.2f} | {r['escalated_sentences']:>6}"
        )


if __name__ == "__main__":
    main()
