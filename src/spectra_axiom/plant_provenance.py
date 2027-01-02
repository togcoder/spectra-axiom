"""8D Root-Cause & Configurable Plant Provenance Taxonomy Engine (North Star Destination VII).

Strictly separates:
  - SECTION A (Verified Spectroscopic Evidence): directly measured physical/spectral facts
    (species/family, Ge-vs-Di surface stratification, physical state clues, Golden-Lot trace
    contaminants, process gauge readings).
  - SECTION B (Advisory Plant Root-Cause Hypotheses & Field Verification Checklist):
    configurable factory-context hypotheses (serializable in LocalLabPack JSON) that map
    verified spectroscopic patterns to candidate production-line sources and actionable
    confirmation/falsification checks — NEVER mixed into verified identity labels.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Sequence

from spectra_axiom.diagnostic_codes import render_diagnostic
from spectra_axiom.i18n import SUPPORTED_LANGUAGES, normalize_lang


def _loc(mapping: dict[str, str], lang: str) -> str:
    lc = normalize_lang(lang)
    return str(mapping.get(lc) or mapping.get("en") or mapping.get("vi") or "")


@dataclass
class FieldVerificationStep:
    """Actionable on-floor confirmation and falsification test for a candidate plant root cause."""

    station: dict[str, str]
    action: dict[str, str]
    confirm_criterion: dict[str, str]
    falsify_criterion: dict[str, str]

    def render(self, lang: str = "vi") -> dict[str, str]:
        return {
            "station": _loc(self.station, lang),
            "action": _loc(self.action, lang),
            "confirm_criterion": _loc(self.confirm_criterion, lang),
            "falsify_criterion": _loc(self.falsify_criterion, lang),
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "station": dict(self.station),
            "action": dict(self.action),
            "confirm_criterion": dict(self.confirm_criterion),
            "falsify_criterion": dict(self.falsify_criterion),
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "FieldVerificationStep":
        return cls(
            station=dict(d.get("station", {})),
            action=dict(d.get("action", {})),
            confirm_criterion=dict(d.get("confirm_criterion", {})),
            falsify_criterion=dict(d.get("falsify_criterion", {})),
        )


@dataclass
class PlantProvenanceRule:
    """Configurable plant-level rule mapping verified FTIR evidence to advisory root-cause hypotheses."""

    rule_id: str
    priority: int  # higher = ranked earlier when matched
    # Match conditions (OR within each list; rule triggers if any configured condition hits)
    match_species_keywords: list[str] = field(default_factory=list)
    match_gauge_statuses: list[str] = field(default_factory=list)
    match_optical_flags: list[str] = field(default_factory=list)
    match_trace_clues: list[str] = field(default_factory=list)
    physical_form_clue: dict[str, str] = field(default_factory=dict)
    hypothesis_title: dict[str, str] = field(default_factory=dict)
    likely_sources: dict[str, str] = field(default_factory=dict)
    risk_impact: dict[str, str] = field(default_factory=dict)
    verification_steps: list[FieldVerificationStep] = field(default_factory=list)
    plant_zone: str = "General Assembly / IQC"

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "priority": int(self.priority),
            "match_species_keywords": list(self.match_species_keywords),
            "match_gauge_statuses": list(self.match_gauge_statuses),
            "match_optical_flags": list(self.match_optical_flags),
            "match_trace_clues": list(self.match_trace_clues),
            "physical_form_clue": dict(self.physical_form_clue),
            "hypothesis_title": dict(self.hypothesis_title),
            "likely_sources": dict(self.likely_sources),
            "risk_impact": dict(self.risk_impact),
            "verification_steps": [s.to_dict() for s in self.verification_steps],
            "plant_zone": self.plant_zone,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "PlantProvenanceRule":
        return cls(
            rule_id=str(d["rule_id"]),
            priority=int(d.get("priority", 50)),
            match_species_keywords=[str(x) for x in d.get("match_species_keywords", [])],
            match_gauge_statuses=[str(x) for x in d.get("match_gauge_statuses", [])],
            match_optical_flags=[str(x) for x in d.get("match_optical_flags", [])],
            match_trace_clues=[str(x) for x in d.get("match_trace_clues", [])],
            physical_form_clue=dict(d.get("physical_form_clue", {})),
            hypothesis_title=dict(d.get("hypothesis_title", {})),
            likely_sources=dict(d.get("likely_sources", {})),
            risk_impact=dict(d.get("risk_impact", {})),
            verification_steps=[FieldVerificationStep.from_dict(s) for s in d.get("verification_steps", [])],
            plant_zone=str(d.get("plant_zone", "General Assembly / IQC")),
        )


@dataclass
class PlantProvenanceTaxonomy:
    """Factory-customizable provenance taxonomy (embeddable inside LocalLabPack JSON)."""

    plant_name: str = "Default Industrial Manufacturing Taxonomy"
    version: str = "1.0"
    rules: list[PlantProvenanceRule] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "plant_name": self.plant_name,
            "version": self.version,
            "rules": [r.to_dict() for r in self.rules],
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "PlantProvenanceTaxonomy":
        return cls(
            plant_name=str(d.get("plant_name", "Custom Plant Taxonomy")),
            version=str(d.get("version", "1.0")),
            rules=[PlantProvenanceRule.from_dict(r) for r in d.get("rules", [])],
        )

    def merge_custom_rules(self, custom_rules: Sequence[PlantProvenanceRule]) -> "PlantProvenanceTaxonomy":
        """Overlay factory-specific custom rules (replacing matching rule_id or appending new)."""
        by_id: dict[str, PlantProvenanceRule] = {r.rule_id: r for r in self.rules}
        for cr in custom_rules:
            by_id[cr.rule_id] = cr
        merged = sorted(by_id.values(), key=lambda r: r.priority, reverse=True)
        return PlantProvenanceTaxonomy(plant_name=self.plant_name, version=self.version, rules=merged)


@dataclass
class ProvenanceHypothesis:
    """One ranked advisory plant root-cause hypothesis (strictly Section B — Advisory Only)."""

    rank: int
    rule_id: str
    advisory_label: str  # Always "ADVISORY_PLANT_HYPOTHESIS_UNVERIFIED"
    plant_zone: str
    matched_evidence_triggers: list[str]
    physical_form_clue: str
    title: str
    likely_sources: str
    risk_impact: str
    verification_checklist: list[dict[str, str]]

    def to_dict(self) -> dict[str, Any]:
        return {
            "rank": self.rank,
            "rule_id": self.rule_id,
            "advisory_label": self.advisory_label,
            "plant_zone": self.plant_zone,
            "matched_evidence_triggers": list(self.matched_evidence_triggers),
            "physical_form_clue": self.physical_form_clue,
            "title": self.title,
            "likely_sources": self.likely_sources,
            "risk_impact": self.risk_impact,
            "verification_checklist": list(self.verification_checklist),
        }


@dataclass
class PlantProvenanceAdvisoryReport:
    """Strictly bifurcated 8D Forensic Evidence (Section A) vs Advisory Provenance (Section B)."""

    lang: str
    taxonomy_name: str
    section_a_heading: str
    section_a_verified_evidence: list[dict[str, str]]
    section_b_heading: str
    section_b_advisory_disclaimer: str
    advisory_disclaimer_code: str
    section_b_hypotheses: list[ProvenanceHypothesis]

    def to_dict(self) -> dict[str, Any]:
        return {
            "lang": self.lang,
            "taxonomy_name": self.taxonomy_name,
            "section_a_heading": self.section_a_heading,
            "section_a_verified_evidence": list(self.section_a_verified_evidence),
            "section_b_heading": self.section_b_heading,
            "section_b_advisory_disclaimer": self.section_b_advisory_disclaimer,
            "advisory_disclaimer_code": self.advisory_disclaimer_code,
            "section_b_hypotheses": [h.to_dict() for h in self.section_b_hypotheses],
        }


def build_default_plant_provenance_taxonomy() -> PlantProvenanceTaxonomy:
    """Return the built-in 10-rule cross-industry FTIR failure-analysis provenance taxonomy (vi/en/ja/zh)."""
    rules = [
        PlantProvenanceRule(
            rule_id="silicone_release_transfer",
            priority=95,
            match_species_keywords=["silicone", "pdms", "siloxane", "polydimethylsiloxane"],
            match_trace_clues=["silicone", "pdms", "si-ch3", "si-o-si"],
            plant_zone="Molding / Bonding / Cleanroom Handling",
            physical_form_clue={
                "vi": "Màng dầu lỏng / vết loang sức căng bề mặt thấp (Si-O-Si / Si-CH₃)",
                "en": "Low-surface-energy liquid oil / spreading film (Si-O-Si / Si-CH3)",
                "ja": "低表面張力オイル膜・転移皮膜 (Si-O-Si / Si-CH3)",
                "zh": "低表面张力液态油膜/迁移痕 (Si-O-Si / Si-CH3)",
            },
            hypothesis_title={
                "vi": "Tạp nhiễm dầu Silicone / chất tách khuôn / găng tay chứa silicone",
                "en": "Silicone / PDMS Mold-Release, Grease, or Glove Transfer Contamination",
                "ja": "シリコーン系離型剤・グリース・手袋由来コンタミネーション仮説",
                "zh": "硅油/脱模剂/含硅手套迁移污染假设",
            },
            likely_sources={
                "vi": "Chất tách khuôn ép nhựa (mold release), găng tay nitrile/latex xử lý bột silicone, mỡ bôi trơn băng tải/xy-lanh khí nén, hoặc khí thải lò sấy keo silicone gần đó.",
                "en": "Injection-molding release spray, silicone-treated handling gloves, pneumatic/conveyor silicone grease, or outgassing from nearby silicone cure ovens.",
                "ja": "成形離型剤スプレー、シリコーン処理手袋、空圧シリンダ・コンベア用シリコーングリース、近接シリコーン硬化炉からのアウトガス。",
                "zh": "注塑脱模剂喷雾、含硅操作手套、气缸/传送带硅脂，或邻近硅胶烘箱挥发物交叉污染。",
            },
            risk_impact={
                "vi": "Gây bong tách keo dán (adhesion failure), mắt cá (fisheye) trên lớp sơn phủ và ngộ độc xúc tác Pt của keo silicone cộng hợp.",
                "en": "Severe adhesive delamination, coating fisheyes/cratering, and Pt-catalyst cure poisoning.",
                "ja": "接着剥離（デラミネーション）、塗装ハジキ、白金触媒系シリコーンの硬化阻害を引き起こす高リスク。",
                "zh": "导致严重脱胶分层、涂层缩孔鱼眼及加成型硅胶铂金催化剂中毒。",
            },
            verification_steps=[
                FieldVerificationStep(
                    station={"vi": "Công đoạn ép nhựa & kho linh kiện", "en": "Molding & Incoming Part Handling", "ja": "成形工程・受入部品取扱", "zh": "注塑工段与来料搬运"},
                    action={"vi": "Đo ATR đối chứng trên lòng khuôn, găng tay công nhân và khay nhựa đựng linh kiện.", "en": "Run comparative ATR-FTIR swabs on mold cavity, operator gloves, and transfer trays.", "ja": "金型キャビティ、作業者手袋、搬送トレイの比較 ATR 測定を実施。", "zh": "对模具型腔、操作手套及周转托盘进行对比 ATR 红外取样。"},
                    confirm_criterion={"vi": "Xuất hiện đỉnh sắc 1260 cm⁻¹ (Si-CH₃) + đôi 1090/1020 cm⁻¹ trên vật tư tiếp xúc.", "en": "Sharp 1260 cm⁻¹ (Si-CH3) + 1090/1020 cm⁻¹ doublet matches contact consumable.", "ja": "接触資材から 1260 cm⁻¹ (Si-CH3) および 1090/1020 cm⁻¹ 二重ピークが一致検出。", "zh": "接触耗材检出匹配的 1260 cm⁻¹ (Si-CH3) 及 1090/1020 cm⁻¹ 双峰。"},
                    falsify_criterion={"vi": "Không thấy đỉnh 1260 cm⁻¹ trên găng tay/khay → chuyển hướng kiểm tra đường khí nén hoặc nhà cung cấp.", "en": "Absence of 1260 cm⁻¹ on gloves/trays → pivot to compressed-air filters or upstream supplier.", "ja": "手袋・トレイで 1260 cm⁻¹ 未検出 → 圧縮空気フィルタまたはサプライヤ工程へ調査移行。", "zh": "手套/托盘未检出 1260 cm⁻¹ → 转查压缩空气过滤器或上游供应商来料。"},
                ),
            ],
        ),
        PlantProvenanceRule(
            rule_id="mineral_talc_silica_dust",
            priority=85,
            match_species_keywords=["talc", "silica", "sio2", "caco3", "calcite", "kaolin", "barium_sulfate"],
            match_trace_clues=["silicate", "carbonate", "talc", "silica"],
            plant_zone="Cleanroom / Grinding / Packaging / Filler Compounding",
            physical_form_clue={
                "vi": "Hạt rắn vô cơ / bụi khoáng mịn (Si-O 1015 cm⁻¹, Mg-OH 3676 cm⁻¹ hoặc CO₃²⁻ 1420/875 cm⁻¹)",
                "en": "Solid inorganic mineral particulates / powder (Si-O, Mg-OH 3676 cm⁻¹, or CO3²⁻ 1420/875 cm⁻¹)",
                "ja": "無機鉱物微粒子・粉塵（Si-O 1015 cm⁻¹ / Mg-OH 3676 cm⁻¹ / CO3²⁻ 1420・875 cm⁻¹）",
                "zh": "固体无机矿物微粒/粉尘（Si-O 1015 cm⁻¹、Mg-OH 3676 cm⁻¹ 或 CO3²⁻ 1420/875 cm⁻¹）",
            },
            hypothesis_title={
                "vi": "Bụi khoáng độn / phấn Talc chống dính / cặn mài cắt vô cơ",
                "en": "Mineral Filler Dust, Anti-Blocking Talc Powder, or Inorganic Abrasive Debris",
                "ja": "無機フィラー粉塵・タルク滑剤・研磨切削クズ混入仮説",
                "zh": "无机填料粉尘/滑石粉防粘剂/研磨无机碎屑假设",
            },
            likely_sources={
                "vi": "Phấn talc chống dính trên dây cao su/găng tay, bụi cắt gọt nhựa độn sợi thủy tinh/khoáng, hoặc đóng vón chất độn CaCO₃/Silica do trộn kém.",
                "en": "Anti-blocking talc on rubber gaskets/gloves, machining dust from glass/mineral-filled housings, or poorly dispersed CaCO3/silica filler agglomerates.",
                "ja": "ゴム部品・手袋のタルク打粉、ガラス・鉱物充填樹脂の切削粉、または CaCO3/シリカフィラーの分散不良凝集。",
                "zh": "橡胶件/手套表面滑石粉、玻纤/矿物填充塑件切削粉尘，或 CaCO3/二氧化硅填料分散不良团聚。",
            },
            risk_impact={
                "vi": "Tạo điểm yếu cơ học (stress concentrator), kẹt khe hở âm học/cơ khí hoặc làm đục bề mặt quang học.",
                "en": "Mechanical crack initiation, acoustic/mechanical gap jamming, or optical haze defects.",
                "ja": "応力集中による割れ、機構・音響ギャップ噛み込み、光学曇りの原因。",
                "zh": "引发应力集中开裂、精密机构/声学间隙卡滞或光学雾度不良。",
            },
            verification_steps=[
                FieldVerificationStep(
                    station={"vi": "Khu cắt gọt / cấp liệu & đóng gói", "en": "Machining, Compounding & Packaging", "ja": "切削・混練・梱包エリア", "zh": "机加工、配料与包装区"},
                    action={"vi": "Kiểm tra phân bố hạt dưới kính hiển vi quang học và so phổ với hạt nhựa gốc chưa gia công.", "en": "Inspect particle morphology microscopically and compare ATR spectrum against virgin resin pellets.", "ja": "光学顕微鏡で粒子形態を確認し、未加工バージンペレットと ATR 比較。", "zh": "显微镜观察颗粒形貌，并与未加工原粒树脂进行 ATR 谱图对比。"},
                    confirm_criterion={"vi": "Hạt khoáng rời trên bề mặt khác công thức nhựa gốc → nguồn bụi ngoại lai từ môi trường/phấn chống dính.", "en": "Loose surface mineral absent in virgin resin → external dust or anti-blocking powder.", "ja": "バージン樹脂に無い遊離鉱物粒子 → 外部粉塵・打粉由来と確定。", "zh": "原粒树脂不含该矿物而表面呈游离颗粒 → 确认来源于外部粉尘或防粘粉。"},
                    falsify_criterion={"vi": "Khoáng nằm đồng nhất trong lõi nhựa gốc → thuộc công thức chất độn chuẩn, kiểm tra lỗi phân tán.", "en": "Mineral present uniformly in bulk resin → native filler formula; inspect compounding dispersion.", "ja": "母材内部にも均一存在 → 正規フィラー処方。混練分散条件を確認。", "zh": "基材内部均匀存在 → 属正常填料配方，需排查造粒分散工艺。"},
                ),
            ],
        ),
        PlantProvenanceRule(
            rule_id="ester_phthalate_plasticizer_bloom",
            priority=90,
            match_species_keywords=["phthalate", "dop", "dinp", "ester", "plasticizer", "eva", "pvc_plasticized"],
            match_trace_clues=["ester", "phthalate", "plasticizer", "c=o"],
            match_optical_flags=["OVERLAYER_SURFACE"],
            plant_zone="Storage / Aging / Adhesive-Polymer Interface",
            physical_form_clue={
                "vi": "Vết dầu/nhờn di cư bề mặt giàu nhóm ester C=O (1725–1740 cm⁻¹)",
                "en": "Migrating oily/tacky ester-rich surface exudate (C=O 1725–1740 cm⁻¹)",
                "ja": "エステル C=O 富有の表面ブリード油膜・粘着滲出物 (1725–1740 cm⁻¹)",
                "zh": "富含酯基 C=O（1725–1740 cm⁻¹）的表面迁移油膜/析出物",
            },
            hypothesis_title={
                "vi": "Di cư chất hóa dẻo (Phthalate/Ester) hoặc dầu cắt gọt ester lên bề mặt",
                "en": "Plasticizer (Phthalate/Ester) Blooming or Ester Lubricant Surface Migration",
                "ja": "可塑剤（フタル酸・エステル系）ブリードアウトまたはエステル系加工油付着仮説",
                "zh": "增塑剂（邻苯二甲酸酯/酯类）表面析出或酯类加工油污染假设",
            },
            likely_sources={
                "vi": "Di cư chất hóa dẻo từ gioăng PVC/cao su mềm/túi đóng gói tiếp xúc ở nhiệt độ cao, hoặc dư lượng dầu cắt gọt/dầu dập gốc ester chưa rửa sạch.",
                "en": "Plasticizer exudation from contacting soft PVC/elastomers/packaging bags during thermal storage, or unwashed ester-based stamping/cutting oil.",
                "ja": "高温保管中の軟質 PVC・エラストマー・梱包袋からの可塑剤移行、または洗浄残りのエステル系プレス・切削油。",
                "zh": "高温存储时软质 PVC/弹性体/包装袋增塑剂迁移，或清洗不彻底的酯类冲压/切削油残留。",
            },
            risk_impact={
                "vi": "Làm mềm và suy giảm lực cắt lớp keo dán, gây nứt ứng suất môi trường (ESC) trên nhựa PC/ABS.",
                "en": "Softens adhesive boundary layers and induces Environmental Stress Cracking (ESC) on PC/ABS.",
                "ja": "接着界面の軟化・剥離、および PC/ABS 樹脂の環境応力割れ (ESC) を誘発。",
                "zh": "软化胶粘界面导致脱胶，并诱发 PC/ABS 塑件环境应力开裂 (ESC)。",
            },
            verification_steps=[
                FieldVerificationStep(
                    station={"vi": "Kho bảo quản nhiệt & công đoạn rửa siêu âm", "en": "Thermal Storage & Ultrasonic Cleaning", "ja": "高温保管・超音波洗浄工程", "zh": "高温存储与超声波清洗工段"},
                    action={"vi": "Đo phân tầng Ge (nông) vs Diamond (sâu) và kiểm tra túi đựng/gioăng cao su tiếp xúc trực tiếp.", "en": "Compare shallow Ge vs deep Diamond ATR spectra and swab contacting bags/elastomers.", "ja": "Ge（極表層）と Diamond（深部）の ATR 比較および接触袋・ゴム部品の分析を実施。", "zh": "对比 Ge（极表层）与 Diamond（深层）ATR 谱图，并对接触包装袋/橡胶件取样。"},
                    confirm_criterion={"vi": "Đỉnh ester 1730 cm⁻¹ trội mạnh trên Ge so với Diamond → xác nhận lớp di cư mỏng trên bề mặt.", "en": "1730 cm⁻¹ ester band strongly enriched in Ge over Diamond confirms surface migration layer.", "ja": "Diamond に比べ Ge で 1730 cm⁻¹ が顕著に強い → 表層ブリード層を確認。", "zh": "Ge 谱中 1730 cm⁻¹ 酯峰显著强于 Diamond 谱 → 确认表面迁移析出层。"},
                    falsify_criterion={"vi": "Tỷ lệ Ge ≈ Diamond → ester thuộc thành phần đồng nhất trong khối vật liệu, không phải nhiễm bề mặt.", "en": "Ge ≈ Diamond ratio indicates bulk ester formulation rather than surface exudate.", "ja": "Ge ≒ Diamond の場合、表面汚染ではなく母材バルク処方成分。", "zh": "Ge 与 Diamond 比例一致 → 属本体配方成分而非表面渗出。"},
                ),
            ],
        ),
        PlantProvenanceRule(
            rule_id="adhesive_undercure_process",
            priority=94,
            match_gauge_statuses=["UNDER_CURED"],
            plant_zone="Dispensing / UV / Thermal Cure Oven",
            physical_form_clue={
                "vi": "Phát hiện nhóm phản ứng chưa đóng rắn hết (Oxirane 915 / -NCO 2270 / Si-H 2160 / C=C 810 cm⁻¹)",
                "en": "Unreacted cure-functional groups detected (Oxirane 915 / -NCO 2270 / Si-H 2160 / C=C 810 cm⁻¹)",
                "ja": "未反応硬化官能基を検出（オキシラン 915 / -NCO 2270 / Si-H 2160 / C=C 810 cm⁻¹）",
                "zh": "检出未反应固化官能团（环氧基 915 / -NCO 2270 / Si-H 2160 / C=C 810 cm⁻¹）",
            },
            hypothesis_title={
                "vi": "Lỗi quy trình đóng rắn keo (sai tỷ lệ trộn A:B, thiếu năng lượng UV/nhiệt hoặc quá hạn dùng)",
                "en": "Adhesive Under-Cure Process Excursion (Off-Ratio Mix, Low UV/Thermal Dose, or Expired Resin)",
                "ja": "接着剤硬化不足プロセス異常（A:B 混合比ずれ・UV/熱量不足・有効期限切れ）仮説",
                "zh": "胶黏剂固化不足工艺异常（A:B 配比偏差、UV/热固化能量不足或过期）假设",
            },
            likely_sources={
                "vi": "Tỷ lệ bơm 2 thành phần A:B lệch chuẩn, đầu trộn tĩnh (static mixer) kém, đèn UV suy giảm cường độ (< mJ/cm²), vùng khuất sáng (shadow zone), lò sấy chưa đủ thời gian/nhiệt độ, hoặc ngộ độc xúc tác.",
                "en": "Off-ratio 2K metering pump, inadequate static mixing, degraded UV lamp intensity or shadow zones, insufficient oven dwell temperature/time, or catalyst poisoning.",
                "ja": "2液混合ポンプ比ずれ、スタティックミキサ不良、UVランプ照度低下・影部、硬化炉温度・時間不足、触媒被毒。",
                "zh": "双组分计量泵配比偏移、静态混合管混合不均、UV 灯衰减或阴影区、烘箱温时不足或催化剂中毒。",
            },
            risk_impact={
                "vi": "Keo dính nhớt, suy giảm độ bền kéo/cắt, bay hơi khí gây ăn mòn/đục linh kiện quang học.",
                "en": "Tacky weak bondline, shear/peel failure, and volatile monomer outgassing onto sensitive parts.",
                "ja": "タック残り・接着強度低下、未反応モノマーのアウトガスによる光学・電気部品汚染。",
                "zh": "胶层发粘、剪切/剥离强度不足，未反应单体挥发污染精密器件。",
            },
            verification_steps=[
                FieldVerificationStep(
                    station={"vi": "Trạm bơm keo & Lò sấy / Đèn UV", "en": "Dispensing Station & Cure Oven / UV Lamp", "ja": "塗布機・UV照射装置・硬化炉", "zh": "点胶工位与 UV/热固化炉"},
                    action={"vi": "Đo năng lượng UV thực tế bằng radiometer / kiểm tra profile nhiệt lò và cân kiểm tra tỷ lệ trộn A:B.", "en": "Verify UV radiometer dose / oven thermocouple profile and gravimetric 2K mix ratio check.", "ja": "UV 積算光量計・炉内温度プロファイル計測および 2液重量混合比チェックを実施。", "zh": "使用 UV 能量计/炉温曲线仪复核固化能量，并称重校验双组分混合比。"},
                    confirm_criterion={"vi": "Sấy bổ sung (post-bake) mẫu lỗi làm giảm mạnh đỉnh phản ứng → xác nhận thiếu liều đóng rắn.", "en": "Post-baking/re-irradiating the failed sample depletes residual band → confirms insufficient cure dose.", "ja": "追硬化（ポストベーク・再照射）で残存ピークが減少 → 硬化エネルギー不足と確定。", "zh": "对不良品补烤/补照后残留反应峰显著下降 → 确认固化能量不足。"},
                    falsify_criterion={"vi": "Sấy bổ sung vẫn còn đỉnh dư không giảm → xác nhận lệch tỷ lệ trộn A:B hoặc ngộ độc xúc tác.", "en": "Residual peak persists after post-cure → confirms off-ratio A:B stoichiometry or catalyst poisoning.", "ja": "追硬化後も残存ピークが減らない → 混合比異常または触媒被毒と確定。", "zh": "补固化后残留峰不降 → 确认 A:B 化学计量比偏移或催化剂中毒。"},
                ),
            ],
        ),
        PlantProvenanceRule(
            rule_id="thermal_uv_oxidative_degradation",
            priority=88,
            match_gauge_statuses=["AGED_OXIDIZED", "HYDROLYZED"],
            plant_zone="Injection Molding / Reflow / Field Reliability",
            physical_form_clue={
                "vi": "Xuất hiện băng oxy hóa C=O (1715 cm⁻¹) hoặc băng thủy phân O-H (3350 cm⁻¹) trên nền nhựa",
                "en": "Oxidative carbonyl (1715 cm⁻¹) or hydrolytic hydroxyl (3350 cm⁻¹) growth on polymer matrix",
                "ja": "樹脂母材上の酸化カルボニル (1715 cm⁻¹) または加水分解 O-H (3350 cm⁻¹) の増大",
                "zh": "聚合物基体出现氧化羰基（1715 cm⁻¹）或水解羟基（3350 cm⁻¹）增长",
            },
            hypothesis_title={
                "vi": "Lão hóa oxy hóa nhiệt / tia UV hoặc suy thoái thủy phân nhựa (quá nhiệt trục vít / dùng nhựa tái sinh)",
                "en": "Thermal/UV Oxidative Degradation or Hydrolytic Chain Scission (Overheating / Excessive Regrind)",
                "ja": "熱・UV酸化劣化または加水分解劣化（成形過熱・再生材過剰配合）仮説",
                "zh": "热/紫外氧化降解或水解断链（注塑过热/回料比例过高）假设",
            },
            likely_sources={
                "vi": "Nhiệt độ nòng ép nhựa hoặc thời gian lưu nhiệt (residence time) quá cao, tỷ lệ nhựa tái sinh (regrind) vượt mức, thiếu phụ gia chống oxy hóa, hoặc lưu kho ẩm nhiệt đối với nhựa PA/PET/PC.",
                "en": "Excessive barrel temperature/residence time, high regrind ratio, depleted antioxidant package, or insufficient pre-drying/humid aging on PA/PET/PC.",
                "ja": "成形シリンダ過熱・滞留時間超過、リグラインド材過剰、酸化防止剤枯渇、または PA/PET/PC の予備乾燥不足・高温高湿劣化。",
                "zh": "注塑炮筒超温/滞留时间过长、水口回料比例过高、抗氧剂消耗，或 PA/PET/PC 预干燥不足/湿热老化。",
            },
            risk_impact={
                "vi": "Nhựa giòn gãy, ố vàng, suy giảm điện trở cách điện và nứt vỡ sớm ngoài hiện trường.",
                "en": "Polymer embrittlement, yellowing, reduced dielectric strength, and premature field fracture.",
                "ja": "樹脂脆化・黄変・絶縁性低下および市場での早期割れ。",
                "zh": "材料发脆开裂、黄变、绝缘性能下降及客户端早期断裂。",
            },
            verification_steps=[
                FieldVerificationStep(
                    station={"vi": "Máy ép nhựa & Phòng thử nghiệm độ tin cậy", "en": "Molding Press & Reliability Lab", "ja": "射出成形機・信頼性試験室", "zh": "注塑机与可靠性实验室"},
                    action={"vi": "So sánh Chỉ số Carbonyl (CI) / Hydroxyl (HI) giữa bề mặt ngoài, lõi cắt ngang và hạt nhựa nguyên sinh.", "en": "Compare CI/HI between outer surface, fresh cross-section core, and virgin pellets.", "ja": "外表面・破断面コア・バージンペレット間で CI/HI を比較測定。", "zh": "对比外表面、新切截面芯部及原粒树脂的 CI/HI 指数。"},
                    confirm_criterion={"vi": "CI/HI cao cả trong lõi → quá nhiệt ép nhựa hoặc trộn regrind; chỉ cao ngoài bề mặt → lão hóa UV/nhiệt môi trường.", "en": "Elevated CI/HI in core confirms thermal/regrind molding abuse; surface-only elevation confirms UV/air aging.", "ja": "コア部も高値 → 成形過熱・再生材。表層のみ高値 → UV・環境酸化。", "zh": "芯部与表层同高 → 注塑过热或回料过多；仅表层升高 → 外部 UV/热氧老化。"},
                    falsify_criterion={"vi": "Hạt nguyên sinh đã có CI/HI cao → lỗi chất lượng lô nguyên liệu đầu vào.", "en": "Virgin pellets already show high CI/HI → incoming resin lot degradation.", "ja": "バージンペレット自体が高値 → 受入原料ロット劣化。", "zh": "原粒树脂本身 CI/HI 偏高 → 确认上游原料批次劣化。"},
                ),
            ],
        ),
        PlantProvenanceRule(
            rule_id="irras_metal_flux_oil_residue",
            priority=92,
            match_species_keywords=["rosin", "flux", "abietic", "carboxylic_acid", "fatty_acid", "stearate"],
            match_optical_flags=["IRRAS_BERREMAN_SHIFT", "OVERLAYER_SURFACE"],
            plant_zone="SMT Reflow / Soldering / Contact Plating",
            physical_form_clue={
                "vi": "Màng mỏng nano (< 100 nm) trên nền kim loại phản xạ (hiệu ứng dịch TO→LO Berreman) hoặc cặn nhựa thông/axit hữu cơ",
                "en": "Nanometric organic/oxide film (< 100 nm) on reflective metal pad (Berreman TO→LO shift) or rosin/organic-acid flux residue",
                "ja": "反射金属パッド上のナノ薄膜 (< 100 nm, Berreman シフト) またはロジン・有機酸フラックス残渣",
                "zh": "反光金属焊盘表面纳米级薄膜（< 100 nm，Berreman 位移）或松香/有机酸助焊剂残留",
            },
            hypothesis_title={
                "vi": "Cặn trợ hàn (Solder Flux / Rosin) hoặc màng dầu/oxit siêu mỏng trên pad hàn & chân tiếp điểm",
                "en": "Solder Flux / Rosin Residue or Ultrathin Organic/Oxide Film on Metal Contacts/Pads",
                "ja": "はんだフラックス・ロジン残渣または金属接点上の極薄有機・酸化被膜仮説",
                "zh": "助焊剂/松香残留或金属触点/焊盘表面超薄有机/氧化膜假设",
            },
            likely_sources={
                "vi": "Dư lượng flux không rửa (no-clean flux) tràn lên vùng tiếp điểm vàng/đồng sau lò reflow, dung môi rửa bảng mạch bị bão hòa cặn, hoặc hơi dầu mạ/dập kim loại.",
                "en": "No-clean solder flux spatter/creep onto Au/Cu contact pads after reflow, saturated PCB wash bath, or stamping lubricant vapor condensation.",
                "ja": "リフロー後の無洗浄フラックス飛散・這い上がり、基板洗浄槽の汚染飽和、またはプレス油ミスト凝縮。",
                "zh": "回流焊后免洗助焊剂飞溅/爬锡至金/铜触点、清洗槽溶剂饱和或冲压油雾冷凝。",
            },
            risk_impact={
                "vi": "Tăng điện trở tiếp xúc (high contact resistance), lỗi bám dây hàn (wire-bond lift) hoặc ăn mòn điện hóa.",
                "en": "Elevated contact resistance, wire-bond/solder non-wetting, or electrochemical migration.",
                "ja": "接触抵抗上昇、ワイヤボンド剥離・はんだ濡れ不良、電気化学マイグレーション。",
                "zh": "导致接触电阻偏高、邦定/焊接不润湿或电化学迁移腐蚀。",
            },
            verification_steps=[
                FieldVerificationStep(
                    station={"vi": "Dây chuyền hàn SMT & Rửa PCB", "en": "SMT Reflow & PCB Cleaning", "ja": "SMT リフロー・基板洗浄工程", "zh": "SMT 回流焊与清洗工段"},
                    action={"vi": "So sánh phổ IRRAS trên pad lỗi với mẫu flux tươi của nhà máy và mẫu đã rửa IPA/plasma.", "en": "Compare IRRAS spectrum on failed pad against fresh line flux and IPA/plasma-cleaned reference pad.", "ja": "不良パッドの IRRAS スペクトルを現行フラックスおよび IPA/プラズマ洗浄品と比較。", "zh": "将不良焊盘 IRRAS 谱图与产线新鲜助焊剂及 IPA/等离子清洗对照样比对。"},
                    confirm_criterion={"vi": "Rửa dung môi loại bỏ được đỉnh C=O/C-H và khôi phục điện trở tiếp xúc → xác nhận cặn hữu cơ/flux.", "en": "Solvent/plasma cleaning removes C=O/C-H peaks and restores low contact resistance → confirms organic/flux film.", "ja": "溶剤・プラズマ洗浄で C=O/C-H が消失し接触抵抗回復 → 有機・フラックス残渣と確定。", "zh": "溶剂/等离子清洗后 C=O/C-H 峰消失且接触电阻恢复 → 确认有机/助焊剂残留。"},
                    falsify_criterion={"vi": "Băng oxit vô cơ vẫn tồn tại sau rửa dung môi → kiểm tra quá trình mạ/oxy hóa kim loại.", "en": "Inorganic oxide LO band persists after solvent wash → investigate plating/oxidation.", "ja": "洗浄後も無機酸化物 LO バンドが残存 → めっき・酸化工程を調査。", "zh": "清洗后无机氧化物 LO 峰仍存在 → 排查电镀或金属氧化问题。"},
                ),
            ],
        ),
        PlantProvenanceRule(
            rule_id="golden_lot_trace_excursion",
            priority=82,
            match_optical_flags=["GLOT_FAIL_OUT_OF_SPEC"],
            match_trace_clues=["aliphatic", "wax", "amide", "aromatic", "fluorocarbon", "nitrile", "sulfon", "phosph"],
            plant_zone="IQC Lot Release / Supplier Change Control (PCN)",
            physical_form_clue={
                "vi": "Tín hiệu dị vật vi lượng (0.5–3%) vượt giới hạn GLRT trên nền lô nhựa đạt chuẩn",
                "en": "Trace foreign anomaly (0.5–3%) exceeding Golden-Lot GLRT bound on passing matrix resin",
                "ja": "正規母材ロット上の微量異物・添加剤変動 (0.5–3%) が Golden-Lot GLRT 限界を超過",
                "zh": "合格基体批次中检出超出 Golden-Lot GLRT 阈值的痕量异物/助剂波动（0.5–3%）",
            },
            hypothesis_title={
                "vi": "Lệch công thức phụ gia lô cung ứng (PCN không khai báo) hoặc nhiễm chéo vi lượng trong dây chuyền",
                "en": "Undeclared Supplier Additive Change (PCN) or Trace Line Cross-Contamination",
                "ja": "サプライヤ未届出の添加剤処方変更 (PCN) または製造ライン微量クロスコンタミ仮説",
                "zh": "供应商未报备助剂配方变更（PCN）或产线痕量交叉污染假设",
            },
            likely_sources={
                "vi": "Nhà cung cấp thay đổi chất trượt (amide slip), chất chống cháy, hoặc nhựa trộn sót trong phễu sấy/máy đùn sau khi đổi mã hàng không súc rửa kỹ.",
                "en": "Supplier change in slip/antistatic/flame-retardant additive package, or incomplete purge of hopper/extruder after product changeover.",
                "ja": "サプライヤによる滑剤・帯電防止剤・難燃剤処方の変更、または品種切替時のホッパ・押出機パージ不足。",
                "zh": "供应商变更爽滑剂/抗静电剂/阻燃剂配方，或换线清机不彻底导致料斗/挤出机残留串料。",
            },
            risk_impact={
                "vi": "Biến thiên tính chất cơ–nhiệt, giảm độ bám in/keo hoặc rủi ro tuân thủ RoHS/REACH.",
                "en": "Drifting mechanical/thermal performance, ink/adhesive retention drop, or RoHS/REACH compliance risk.",
                "ja": "機械・熱物性ばらつき、印刷・接着密着性低下、RoHS/REACH 適合リスク。",
                "zh": "引发力学/热性能波动、油墨/胶粘附着力下降或 RoHS/REACH 合规风险。",
            },
            verification_steps=[
                FieldVerificationStep(
                    station={"vi": "IQC & Quản lý Nhà cung cấp (SQE)", "en": "IQC & Supplier Quality Engineering (SQE)", "ja": "IQC・サプライヤ品質保証 (SQE)", "zh": "来料检验 (IQC) 与供应商质量 (SQE)"},
                    action={"vi": "Đo kiểm 3–5 mẫu ngẫu nhiên trong cùng lô và đối chiếu Certificate of Analysis (COA) / nhật ký đổi mã hàng.", "en": "Test 3–5 random parts across the suspect lot and audit supplier COA / line changeover purge logs.", "ja": "当該ロットから 3–5 点抜取測定し、COA および品種切替パージ記録を照合。", "zh": "同批次随机抽检 3–5 件，并核查供应商 COA 及换线清机记录。"},
                    confirm_criterion={"vi": "Tất cả mẫu trong lô đều mang đỉnh dư GLRT giống nhau → thay đổi công thức từ nhà cung cấp (yêu cầu PCN).", "en": "Uniform GLRT anomaly across entire lot confirms upstream formulation shift (trigger SQE PCN audit).", "ja": "ロット全体で同一 GLRT 残差ピーク → サプライヤ処方変更（SQE 監査発動）。", "zh": "整批均现一致 GLRT 残差峰 → 确认上游配方变更（启动 SQE 审核）。"},
                    falsify_criterion={"vi": "Chỉ xuất hiện cục bộ ở vài mẫu đầu ca → nhiễm chéo cục bộ do súc rửa máy chưa sạch.", "en": "Localized only to start-of-run parts → line changeover purge contamination.", "ja": "立ち上げ初期品のみに限定 → 切替パージ不足による局所混入。", "zh": "仅见于开机初期局部样件 → 确认换线清机不彻底导致局部污染。"},
                ),
            ],
        ),
        PlantProvenanceRule(
            rule_id="ptfe_fluoropolymer_transfer",
            priority=80,
            match_species_keywords=["ptfe", "teflon", "pvdf", "fep", "pfa", "fluoropolymer", "perfluorocarbon"],
            match_trace_clues=["fluorocarbon", "cf2"],
            plant_zone="Sealing / Heat-Press / Dry-Lubricated Fixtures",
            physical_form_clue={
                "vi": "Mảnh màng hoặc bột bôi trơn khô fluorocarbon (CF₂ 1205/1150 cm⁻¹)",
                "en": "Fluoropolymer film flake or dry-lubricant transfer powder (CF2 1205/1150 cm⁻¹)",
                "ja": "フッ素樹脂フィルム片・ドライ潤滑粉転移 (CF2 1205/1150 cm⁻¹)",
                "zh": "氟塑料薄膜碎屑或干膜润滑转移物（CF2 1205/1150 cm⁻¹）",
            },
            hypothesis_title={
                "vi": "Bong tróc băng chịu nhiệt PTFE / lớp phủ chống dính khuôn ép nhiệt",
                "en": "PTFE Release Tape Wear or Heat-Press Anti-Stick Coating Transfer",
                "ja": "PTFE 耐熱離型テープ摩耗または熱プレス非粘着コート転移仮説",
                "zh": "铁氟龙 (PTFE) 高温防粘胶带磨损或热压模涂层脱落假设",
            },
            likely_sources={
                "vi": "Băng dính chịu nhiệt PTFE/Teflon trên thanh ép nhiệt bị mòn rách, bình xịt bôi trơn khô chứa PTFE hoặc gioăng trượt fluoropolymer.",
                "en": "Worn PTFE/Teflon heat-sealing tape on hot bars, PTFE dry-lube spray, or sliding fluoropolymer guide rails.",
                "ja": "熱圧着バーの PTFE テープ摩耗、PTFE ドライ潤滑スプレー、フッ素樹脂ガイドレール摩耗粉。",
                "zh": "热压头铁氟龙胶带磨损、PTFE 干式润滑喷剂或氟塑料导轨磨屑。",
            },
            risk_impact={
                "vi": "Ngăn cản hoàn toàn độ bám dính tại điểm tiếp xúc (bề mặt năng lượng cực thấp).",
                "en": "Complete localized non-adhesion due to ultra-low surface energy.",
                "ja": "極低表面エネルギーにより接触部の接着が完全に阻害。",
                "zh": "因极低表面能导致接触区域完全不粘/脱层。",
            },
            verification_steps=[
                FieldVerificationStep(
                    station={"vi": "Trạm ép nhiệt & đồ gá trượt", "en": "Hot-Bar Press & Sliding Fixtures", "ja": "熱圧着機・摺動治具", "zh": "热压工位与滑动治具"},
                    action={"vi": "Kiểm tra trực quan băng PTFE trên đầu ép nhiệt và rà soát danh mục hóa chất bôi trơn bảo trì.", "en": "Inspect PTFE hot-bar tape wear and audit maintenance dry-lubricant chemical inventory.", "ja": "熱圧着ヘッドの PTFE テープ摩耗点検と保全用潤滑剤リストを監査。", "zh": "检查热压头 PTFE 胶带磨损情况并核查设备保养润滑剂清单。"},
                    confirm_criterion={"vi": "Băng PTFE rách/cháy cạnh trùng khớp chu kỳ lỗi → thay định kỳ băng PTFE.", "en": "Frayed PTFE tape correlates with defect cadence → tighten preventive replacement interval.", "ja": "PTFE テープ摩耗と不良発生周期が一致 → 予防交換周期を短縮。", "zh": "PTFE 胶带破损与不良周期吻合 → 缩短预防性更换周期。"},
                    falsify_criterion={"vi": "Không dùng PTFE tại xưởng → kiểm tra chất phụ gia chịu mài mòn từ linh kiện đối tác.", "en": "No PTFE on line → check wear-modified PTFE-filled partner component.", "ja": "工程内 PTFE 未使用 → 相手部品の PTFE 配合摺動グレードを確認。", "zh": "产线无 PTFE 耗材 → 排查对偶件是否采用含 PTFE 耐磨改性塑料。"},
                ),
            ],
        ),
    ]
    return PlantProvenanceTaxonomy(rules=rules)


def evaluate_plant_provenance(
    *,
    verified_species_or_family: str = "",
    verified_tier: str = "",
    optical_flags: Sequence[str] = (),
    process_gauges: Sequence[dict[str, Any]] = (),
    golden_lot_result: dict[str, Any] | None = None,
    tomography_class: str | None = None,
    taxonomy: PlantProvenanceTaxonomy | None = None,
    lang: str = "vi",
    max_hypotheses: int = 4,
) -> PlantProvenanceAdvisoryReport:
    """Build strictly separated Section A (Verified Spectroscopic Evidence) & Section B (Advisory Plant Provenance)."""
    lc = normalize_lang(lang)
    tax = taxonomy if taxonomy is not None else build_default_plant_provenance_taxonomy()

    # ---------------- SECTION A: VERIFIED SPECTROSCOPIC EVIDENCE ----------------
    sec_a: list[dict[str, str]] = []
    if verified_species_or_family:
        sec_a.append({
            "kind": "IDENTITY",
            "label": verified_tier or "VERIFIED",
            "detail": verified_species_or_family,
        })
    if tomography_class:
        sec_a.append({
            "kind": "STRATIGRAPHY",
            "label": tomography_class,
            "detail": f"Optical depth stratigraphy class = {tomography_class}",
        })
    for flg in optical_flags:
        sec_a.append({
            "kind": "OPTICAL_PHYSICS",
            "label": str(flg),
            "detail": str(flg),
        })

    gauge_statuses: set[str] = set()
    for g in process_gauges:
        if not g.get("applicable", False):
            continue
        st = str(g.get("status", ""))
        gauge_statuses.add(st)
        val = g.get("value")
        unit = g.get("unit", "")
        sec_a.append({
            "kind": "PROCESS_GAUGE",
            "label": f"{g.get('gauge_id', 'gauge')}={val} {unit} [{st}]",
            "detail": str(g.get("interpretation", "")),
        })

    trace_clues_text: list[str] = []
    opt_flag_set = {str(f).upper() for f in optical_flags}
    if tomography_class:
        opt_flag_set.add(str(tomography_class).upper())
    if golden_lot_result:
        gl_verdict = str(golden_lot_result.get("verdict", ""))
        if gl_verdict:
            q_val = golden_lot_result.get("q_residual", golden_lot_result.get("q_spe"))
            if gl_verdict == "INSUFFICIENT_REFERENCE_SPECTRA":
                need_more = golden_lot_result.get("additional_spectra_needed", "")
                n_ref = golden_lot_result.get("n_reference_spectra", "")
                min_ref = golden_lot_result.get("min_reference_spectra", 15)
                sec_a.append({
                    "kind": "GOLDEN_LOT_QC",
                    "label": f"{gl_verdict} [NOT_VALIDATED · Chưa kiểm chứng]",
                    "detail": f"Chưa kiểm chứng — không kết luận đạt/không đạt ({n_ref}/{min_ref} phổ chuẩn; cần đo thêm {need_more} phổ chuẩn).",
                })
            else:
                opt_flag_set.add(f"GLOT_{gl_verdict}")
                sec_a.append({
                    "kind": "GOLDEN_LOT_QC",
                    "label": f"{gl_verdict} [NOT_VALIDATED · Chưa kiểm chứng]",
                    "detail": f"Chưa kiểm chứng (NOT_VALIDATED) | T2={golden_lot_result.get('hotelling_t2')}, Q={q_val}, max_GLRT={golden_lot_result.get('max_glrt_z')}",
                })
        for pk in golden_lot_result.get("trace_anomalies", []) or []:
            clue = str(pk.get("chemical_clue", ""))
            if clue:
                trace_clues_text.append(clue.lower())
                sec_a.append({
                    "kind": "TRACE_ANOMALY",
                    "label": f"{pk.get('wavenumber_cm1')} cm^-1 (Z={pk.get('glrt_z')})",
                    "detail": clue,
                })

    # ---------------- SECTION B: ADVISORY PLANT ROOT-CAUSE HYPOTHESES ----------------
    sp_lower = verified_species_or_family.lower()
    trace_blob = " | ".join(trace_clues_text)
    matched: list[tuple[int, list[str], PlantProvenanceRule]] = []

    for rule in tax.rules:
        triggers: list[str] = []
        for kw in rule.match_species_keywords:
            if kw.lower() in sp_lower:
                triggers.append(f"species:{kw}")
        for gs in rule.match_gauge_statuses:
            if gs in gauge_statuses:
                triggers.append(f"gauge:{gs}")
        for of in rule.match_optical_flags:
            if of.upper() in opt_flag_set:
                triggers.append(f"optical:{of}")
        for tc in rule.match_trace_clues:
            if tc.lower() in trace_blob:
                triggers.append(f"trace:{tc}")
        if triggers:
            score = rule.priority + 6 * len(triggers)
            matched.append((score, triggers, rule))

    matched.sort(key=lambda x: x[0], reverse=True)
    hypotheses: list[ProvenanceHypothesis] = []
    for idx, (_, triggers, rule) in enumerate(matched[:max_hypotheses], start=1):
        hypotheses.append(
            ProvenanceHypothesis(
                rank=idx,
                rule_id=rule.rule_id,
                advisory_label="ADVISORY_PLANT_HYPOTHESIS_UNVERIFIED",
                plant_zone=rule.plant_zone,
                matched_evidence_triggers=triggers,
                physical_form_clue=_loc(rule.physical_form_clue, lc),
                title=_loc(rule.hypothesis_title, lc),
                likely_sources=_loc(rule.likely_sources, lc),
                risk_impact=_loc(rule.risk_impact, lc),
                verification_checklist=[s.render(lc) for s in rule.verification_steps],
            )
        )

    return PlantProvenanceAdvisoryReport(
        lang=lc,
        taxonomy_name=tax.plant_name,
        section_a_heading=render_diagnostic("PROV_SECTION_A_EVIDENCE", lc),
        section_a_verified_evidence=sec_a,
        section_b_heading=render_diagnostic("PROV_SECTION_B_ADVISORY", lc),
        section_b_advisory_disclaimer=render_diagnostic("PROV_ADVISORY_DISCLAIMER", lc),
        advisory_disclaimer_code="PROV_ADVISORY_DISCLAIMER",
        section_b_hypotheses=hypotheses,
    )


__all__ = [
    "FieldVerificationStep",
    "PlantProvenanceRule",
    "PlantProvenanceTaxonomy",
    "ProvenanceHypothesis",
    "PlantProvenanceAdvisoryReport",
    "build_default_plant_provenance_taxonomy",
    "evaluate_plant_provenance",
]
