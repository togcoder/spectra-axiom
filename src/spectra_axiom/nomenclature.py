"""Industrial Multilingual Nomenclature Layer (Scientific IR Name -> Plain Shop-Floor Name & Role in vi/en/ja/zh)."""

from __future__ import annotations

import re

from spectra_axiom.i18n import normalize_lang

# Mapping keyed by slot_id -> dict[lang, (plain_name, shop_floor_role)]
_SLOT_NOMENCLATURE_I18N: dict[str, dict[str, tuple[str, str]]] = {
    "polyolefin": {
        "vi": ("Nhựa PP / PE (Polyolefin)", "Khung loa, gân nhựa hoặc túi bọc PE đóng gói"),
        "en": ("PP / PE Plastic (Polyolefin)", "Speaker frame, plastic rim, or PE packaging film"),
        "ja": ("PP / PE 樹脂（ポリオレフィン）", "スピーカーフレーム、樹脂リム、または PE 包装袋"),
        "zh": ("PP / PE 塑料（聚烯烃）", "扬声器框架、塑胶边或 PE 包装袋"),
    },
    "styrenic": {
        "vi": ("Nhựa cứng PS / Nhựa vỏ ABS", "Vỏ nhựa chống va đập, linh kiện ép phun"),
        "en": ("PS / ABS Rigid Housing Polymer", "Impact-resistant enclosure and injection-molded parts"),
        "ja": ("PS / ABS 硬質樹脂", "耐衝撃筐体および射出成形部品"),
        "zh": ("PS / ABS 硬质外壳塑料", "抗冲击外壳与注塑结构件"),
    },
    "polycarbonate": {
        "vi": ("Nhựa kỹ thuật Polycarbonate (PC)", "Vỏ/khung chịu lực, nhựa trong chống va đập"),
        "en": ("Engineering Polycarbonate (PC)", "High-strength structural housing and transparent shield"),
        "ja": ("ポリカーボネート樹脂 (PC)", "高強度構造フレーム・耐衝撃透明カバー"),
        "zh": ("工程聚碳酸酯 (PC)", "高强度结构框架与抗冲击透明件"),
    },
    "polyester": {
        "vi": ("Màng loa PET / Nhựa kỹ thuật PBT", "Màng rung loa (diaphragm), khung nhựa chịu nhiệt"),
        "en": ("PET Diaphragm / PBT Engineering Polyester", "Speaker diaphragm film and heat-resistant bobbin/frame"),
        "ja": ("PET 振動板 / PBT 樹脂", "スピーカー振動板フィルム・耐熱樹脂フレーム"),
        "zh": ("PET 振膜 / PBT 工程聚酯", "扬声器振膜及耐高温框架"),
    },
    "acrylic": {
        "vi": ("Nhựa Mica trong (PMMA) / Keo Acrylic (SGA)", "Keo kết cấu 2 thành phần dán mạch từ hoặc nhựa trong suốt"),
        "en": ("PMMA Acrylic / Structural Acrylic Adhesive (SGA)", "2-part structural magnet adhesive or clear acrylic part"),
        "ja": ("アクリル樹脂 (PMMA) / 構造用アクリル接着剤 (SGA)", "磁気回路接着用2液アクリル接着剤または透明部品"),
        "zh": ("亚克力 (PMMA) / 丙烯酸结构胶 (SGA)", "磁路双组分结构胶黏剂或透明亚克力件"),
    },
    "polyamide": {
        "vi": ("Nhựa Nylon (PA6 / PA66 / PA12)", "Bánh răng, khung chịu mài mòn, sợi gia cường"),
        "en": ("Nylon / Polyamide (PA6 / PA66 / PA12)", "Wear-resistant gears, reinforced frames, synthetic fibers"),
        "ja": ("ナイロン樹脂 (PA6 / PA66 / PA12)", "耐摩耗ギア、強化フレーム、合成繊維"),
        "zh": ("尼龙 / 聚酰胺 (PA6 / PA66 / PA12)", "耐磨齿轮、增强框架及工程纤维"),
    },
    "polyimide": {
        "vi": ("Màng chịu nhiệt Kapton (PI / PEI)", "Ống cuộn âm (voice-coil bobbin) & màng loa chịu nhiệt cao"),
        "en": ("Kapton Heat-Resistant Polyimide (PI / PEI)", "Voice-coil bobbin and high-temperature speaker film"),
        "ja": ("カプトン耐熱ポリイミド (PI / PEI)", "ボイスコイルボビンおよび高耐熱フィルム"),
        "zh": ("Kapton 耐高温聚酰亚胺 (PI / PEI)", "音圈骨架 (bobbin) 及高耐温振膜"),
    },
    "polyurethane": {
        "vi": ("Nhựa dẻo PU / Gân loa TPU / Keo PU", "Gân nhún loa đàn hồi, keo dán hoặc lớp phủ chống rung"),
        "en": ("Polyurethane (PU / TPU / PU Adhesive)", "Elastic speaker surround, PU adhesive, or damping coat"),
        "ja": ("ポリウレタン (PU / TPU / PU 接着剤)", "スピーカーエッジ、接着剤、または制振コート"),
        "zh": ("聚氨酯 (PU / TPU / PU 胶黏剂)", "扬声器弹性折环、聚氨酯胶或阻尼涂层"),
    },
    "epoxy_phenolic": {
        "vi": ("Keo Epoxy / Nhựa Phenolic đóng rắn", "Keo chịu nhiệt dán cuộn âm, màng nhện (damper) tẩm nhựa"),
        "en": ("Cured Epoxy / Phenolic Resin", "Heat-resistant voice-coil adhesive and impregnated damper"),
        "ja": ("硬化エポキシ / フェノール樹脂", "ボイスコイル耐熱接着剤・ダンパー含浸樹脂"),
        "zh": ("固化环氧树脂 / 酚醛树脂", "音圈耐高温胶黏剂及定心支片浸渍树脂"),
    },
    "fluoropolymer": {
        "vi": ("Nhựa Teflon (PTFE)", "Lớp chống dính, vòng đệm chịu nhiệt & hóa chất"),
        "en": ("Teflon Fluoropolymer (PTFE)", "Non-stick release layer, chemical/heat-resistant seal"),
        "ja": ("テフロン・フッ素樹脂 (PTFE)", "離型・非粘着層、耐熱・耐薬品シール"),
        "zh": ("特氟龙含氟聚合物 (PTFE)", "防粘脱模层、耐高温耐腐蚀密封件"),
    },
    "silicone_pdms": {
        "vi": ("Dầu / Mỡ Silicone (PDMS)", "Chất tách khuôn, keo RTV hoặc mỹ phẩm (nguy cơ cao gây bong keo)"),
        "en": ("Silicone Oil / Grease (PDMS)", "Mold release agent, RTV silicone, or cosmetic (high delamination risk)"),
        "ja": ("シリコーンオイル・グリース (PDMS)", "離型剤、RTV シリコーン、化粧品由来（接着剥離リスク高）"),
        "zh": ("硅油 / 硅脂 (PDMS)", "脱模剂、RTV 硅胶或化妆品残留（极易导致脱胶）"),
    },
    "carbonate_caco3": {
        "vi": ("Bột đá vôi / Đá phấn (CaCO₃)", "Chất độn vô cơ tăng cứng, hạ giá thành nhựa/cao su/keo"),
        "en": ("Calcium Carbonate / Chalk Filler (CaCO₃)", "Inorganic stiffening filler in plastics, rubber, or adhesives"),
        "ja": ("炭酸カルシウムフィラー (CaCO₃)", "樹脂・ゴム・接着剤中の無機充填剤"),
        "zh": ("碳酸钙填料 (CaCO₃)", "塑料、橡胶或胶黏剂中的常见无机填料"),
    },
    "silicate_mineral": {
        "vi": ("Bột khoáng Silicat (Mica / Bột tan Talc / Kaolin / Sợi thủy tinh)", "Chất độn chịu nhiệt, chống cong vênh khung nhựa hoặc tráng giấy"),
        "en": ("Silicate Mineral (Talc / Mica / Kaolin / Glass Fiber)", "Heat-resistant anti-warpage mineral filler or paper coating"),
        "ja": ("ケイ酸塩鉱物（タルク / マイカ / カオリン / ガラス繊維）", "耐熱・反り防止用無機フィラーまたは紙塗工剤"),
        "zh": ("硅酸盐矿物（滑石粉 / 云母 / 高岭土 / 玻纤）", "耐热抗翘曲无机填料或纸张涂布矿物"),
    },
    "alumina_hydroxide": {
        "vi": ("Bột chống cháy không halogen ATH (Al(OH)₃)", "Phụ gia chống cháy an toàn trong keo và nhựa kỹ thuật"),
        "en": ("ATH Halogen-Free Flame Retardant (Al(OH)₃)", "Non-halogen flame-retardant filler in adhesives and polymers"),
        "ja": ("水酸化アルミニウム難燃剤 ATH (Al(OH)₃)", "接着剤・樹脂中のノンハロゲン難燃フィラー"),
        "zh": ("无卤阻燃剂氢氧化铝 ATH (Al(OH)₃)", "胶黏剂与工程塑料中的无卤阻燃填料"),
    },
    "pvc_vinyl": {
        "vi": ("Nhựa PVC (Polyvinyl Chloride)", "Vỏ dây điện, gioăng/ống nhựa dẻo (thường đi kèm chất hóa dẻo)"),
        "en": ("PVC (Polyvinyl Chloride)", "Wire jacket, flexible gasket/tubing (often plasticized)"),
        "ja": ("ポリ塩化ビニル (PVC)", "電線被覆、軟質ガスケット・チューブ（可塑剤含有が多い）"),
        "zh": ("聚氯乙烯 (PVC)", "电线护套、软质密封圈/管材（常含增塑剂）"),
    },
    "phthalate_plasticizer": {
        "vi": ("Chất hóa dẻo Phthalate (DOP / DEHP / DBP / BBP)", "Phụ gia làm mềm nhựa PVC/cao su, dễ thôi nhiễm tạo màng dầu bề mặt"),
        "en": ("Phthalate Plasticizer (DOP / DEHP / DBP / BBP)", "PVC/rubber softener prone to surface migration and oily exudate"),
        "ja": ("フタル酸エステル可塑剤 (DOP / DEHP / DBP / BBP)", "PVC・ゴム用可塑剤（表面ブリード・油膜汚染の原因）"),
        "zh": ("邻苯二甲酸酯增塑剂 (DOP / DEHP / DBP / BBP)", "PVC/橡胶增塑剂，易迁移至表面形成油膜"),
    },
}

# Preserve exact Vietnamese tuple map for direct introspection if needed
_SLOT_NOMENCLATURE: dict[str, tuple[str, str]] = {
    k: v["vi"] for k, v in _SLOT_NOMENCLATURE_I18N.items()
}

# (regex, {lang: (name, role)})
_KEYWORD_NOMENCLATURE_I18N: list[tuple[str, dict[str, tuple[str, str]]]] = [
    (r"\bpolyolefin\b|\bparaffin\b|\bsebum\b|\bmineral oil\b|\bwax\b", {
        "vi": ("Nhựa Polyolefin / Sáp Paraffin / Mỡ khoáng / Bã nhờn", "Nhựa PP/PE, lớp sáp nổi bề mặt keo SGA (WAX+) hoặc dầu mỡ khoáng"),
        "en": ("Polyolefin / Paraffin Wax / Mineral Oil / Sebum", "PP/PE plastic, SGA surface wax bloom (WAX+), or mineral grease"),
        "ja": ("ポリオレフィン / パラフィンワックス / 鉱物油 / 皮脂", "PP/PE 樹脂、SGA 表面ワックス析出 (WAX+)、または鉱物油"),
        "zh": ("聚烯烃 / 石蜡 / 矿物油 / 皮脂", "PP/PE 塑料、SGA 表面析蜡 (WAX+) 或矿物油脂"),
    }),
    (r"\bpolypropylene\b|\bpp\b", {
        "vi": ("Nhựa PP (Polypropylene)", "Khung nhựa ép phun, màng loa hoặc nhựa tái chế (Rec PP)"),
        "en": ("Polypropylene (PP)", "Injection-molded frame, cone film, or recycled PP"),
        "ja": ("ポリプロピレン (PP)", "射出成形フレーム、コーンフィルム、または再生 PP"),
        "zh": ("聚丙烯 (PP)", "注塑框架、音盆膜或再生 PP"),
    }),
    (r"\bpolyethylene\b|\bpe\b", {
        "vi": ("Nhựa PE / Túi PE (Polyethylene)", "Túi nilon đóng gói, màng bọc hoặc sáp polyolefin"),
        "en": ("Polyethylene (PE / PE Film)", "Packaging film, liner bag, or polyolefin wax"),
        "ja": ("ポリエチレン (PE / PE フィルム)", "包装用ポリ袋、保護フィルム、またはポリオレフィンワックス"),
        "zh": ("聚乙烯 (PE / PE 包装膜)", "包装袋、保护膜或聚烯烃蜡"),
    }),
    (r"\bmabs\b", {
        "vi": ("Nhựa trong chịu va đập MABS (PMMA + ABS)", "Nhựa vỏ lai trong suốt tăng độ dai"),
        "en": ("MABS Transparent Impact Polymer (PMMA + ABS)", "Tough transparent hybrid housing resin"),
        "ja": ("透明耐衝撃 MABS 樹脂 (PMMA + ABS)", "高靭性透明ハイブリッド筐体樹脂"),
        "zh": ("高抗冲透明 MABS (PMMA + ABS)", "高韧性透明杂化外壳树脂"),
    }),
    (r"\babs\b", {
        "vi": ("Nhựa vỏ ABS chịu va đập", "Vỏ thiết bị, khung nhựa ép phun"),
        "en": ("ABS Impact Housing Resin", "Device housing and injection-molded structural frame"),
        "ja": ("耐衝撃 ABS 樹脂", "機器筐体・射出成形フレーム"),
        "zh": ("高抗冲 ABS 外壳树脂", "设备外壳及注塑结构件"),
    }),
    (r"\bpolystyrene\b|\bps\b|\bhips\b", {
        "vi": ("Nhựa cứng Polystyrene (PS / HIPS)", "Nhựa vỏ cứng hoặc cấu tử styrene trong copolymer"),
        "en": ("Polystyrene (PS / HIPS)", "Rigid housing plastic or styrenic copolymer block"),
        "ja": ("ポリスチレン (PS / HIPS)", "硬質筐体樹脂または共重合体中のスチレン成分"),
        "zh": ("聚苯乙烯 (PS / HIPS)", "硬质外壳塑料或共聚物苯乙烯组分"),
    }),
    (r"\bpolycarbonate\b|\bpc\b", {
        "vi": ("Nhựa kỹ thuật Polycarbonate (PC)", "Vỏ/khung chịu lực cao, cách điện"),
        "en": ("Engineering Polycarbonate (PC)", "High-impact structural housing and electrical insulator"),
        "ja": ("ポリカーボネート (PC)", "高耐衝撃構造フレーム・電気絶縁部品"),
        "zh": ("工程聚碳酸酯 (PC)", "高强抗冲击结构件与绝缘件"),
    }),
    (r"\bpbt\b", {
        "vi": ("Nhựa kỹ thuật PBT (Polyester)", "Khung chịu nhiệt, đầu nối điện tử"),
        "en": ("Engineering PBT Polyester", "Heat-resistant frame and electronic connector"),
        "ja": ("PBT エンジニアリング樹脂", "耐熱フレーム・電子コネクタ"),
        "zh": ("工程聚酯 PBT", "耐高温框架及电子连接器"),
    }),
    (r"\bpet\b|\bpolyester\b", {
        "vi": ("Màng loa PET / Polyester thơm", "Màng rung loa (diaphragm), băng keo phim"),
        "en": ("PET Film / Aromatic Polyester", "Speaker diaphragm film or polyester tape"),
        "ja": ("PET フィルム / 芳香族ポリエステル", "スピーカー振動板またはポリエステル粘着テープ基材"),
        "zh": ("PET 薄膜 / 芳香族聚酯", "扬声器振膜或聚酯胶带基材"),
    }),
    (r"\buncured\b|\bmonomer\b", {
        "vi": ("Keo Acrylic (SGA) CHƯA đóng rắn", "Còn dư monomer lỏng chưa polyme hóa hết — nguy cơ mất lực dán"),
        "en": ("UNCURED Acrylic Adhesive (Residual Monomer)", "Incomplete polymerization — high risk of bond failure"),
        "ja": ("未硬化アクリル接着剤 (残留モノマー)", "重合未完了 — 接着強度不足リスク"),
        "zh": ("未固化丙烯酸胶 (残留单体)", "聚合反应不完全 — 存在脱胶失效风险"),
    }),
    (r"\bpmma\b|\bacrylic\b|\bmethacrylate\b|\bsga\b", {
        "vi": ("Nhựa Mica (PMMA) / Keo Acrylic 2 thành phần (SGA)", "Keo kết cấu dán nam châm/mạch từ hoặc nhựa trong suốt"),
        "en": ("PMMA Acrylic / 2-Part Structural Acrylic (SGA)", "Magnet structural adhesive or clear acrylic part"),
        "ja": ("アクリル樹脂 (PMMA) / 2液構造用アクリル接着剤 (SGA)", "マグネット接着剤または透明アクリル部品"),
        "zh": ("亚克力 (PMMA) / 双组分丙烯酸结构胶 (SGA)", "磁路结构胶黏剂或透明亚克力件"),
    }),
    (r"\bkapton\b|\bupilex\b|\bpolyimide\b|\bpei\b", {
        "vi": ("Màng chịu nhiệt Kapton / Upilex (Polyimide)", "Ống cuộn âm (voice coil bobbin) chịu nhiệt > 250°C"),
        "en": ("Kapton / Upilex Polyimide Film", "Voice-coil bobbin rated > 250°C"),
        "ja": ("カプトン / ユーピレックス耐熱フィルム (ポリイミド)", "250°C 以上対応ボイスコイルボビン"),
        "zh": ("Kapton / Upilex 耐高温聚酰亚胺膜", "耐温 > 250°C 音圈骨架"),
    }),
    (r"\bpeek\b", {
        "vi": ("Nhựa siêu chịu nhiệt PEEK", "Màng loa cao cấp, linh kiện chịu nhiệt & cơ tính cực cao"),
        "en": ("PEEK High-Performance Polymer", "Premium speaker diaphragm and ultra-high-temp parts"),
        "ja": ("スーパーエンプラ PEEK", "高級スピーカー振動板・超耐熱高強度部品"),
        "zh": ("特种耐高温聚醚醚酮 PEEK", "高端振膜及超耐热高强结构件"),
    }),
    (r"\blcp\b", {
        "vi": ("Nhựa tinh thể lỏng LCP", "Khung micro/loa siêu mỏng độ cứng cao"),
        "en": ("Liquid Crystal Polymer (LCP)", "Ultra-thin high-stiffness micro-speaker frame"),
        "ja": ("液晶ポリマー (LCP)", "超薄型高剛性マイクロスピーカーフレーム"),
        "zh": ("液晶高分子 (LCP)", "超薄高刚性微型扬声器框架"),
    }),
    (r"\bpps\b", {
        "vi": ("Nhựa kỹ thuật PPS", "Linh kiện chịu nhiệt & kháng hóa chất"),
        "en": ("Polyphenylene Sulfide (PPS)", "Heat- and chemical-resistant precision component"),
        "ja": ("ポリフェニレンサルファイド (PPS)", "耐熱・耐薬品性精密部品"),
        "zh": ("聚苯硫醚 (PPS)", "耐高温耐化学腐蚀精密部件"),
    }),
    (r"\bpolyamide\b|\bnylon\b|\bpa6\b|\bpa12\b", {
        "vi": ("Nhựa Nylon (PA6 / PA66 / PA12)", "Chi tiết chịu mài mòn, sợi kỹ thuật"),
        "en": ("Nylon Polyamide (PA6 / PA66 / PA12)", "Wear-resistant mechanical parts and synthetic fibers"),
        "ja": ("ナイロン (PA6 / PA66 / PA12)", "耐摩耗部品・工業用繊維"),
        "zh": ("尼龙 (PA6 / PA66 / PA12)", "耐磨结构件及工程纤维"),
    }),
    (r"\btpu\b|\bpolyurethane\b", {
        "vi": ("Nhựa dẻo PU / Gân loa TPU", "Gân nhún loa, keo polyurethane"),
        "en": ("Polyurethane / TPU Surround", "Speaker suspension surround or PU adhesive"),
        "ja": ("ポリウレタン / TPU エッジ", "スピーカーエッジ・PU 系接着剤"),
        "zh": ("聚氨酯 PU / TPU 折环", "扬声器折环或聚氨酯胶黏剂"),
    }),
    (r"\bepoxy\b|\bphenolic\b", {
        "vi": ("Keo Epoxy / Nhựa Phenolic", "Keo dán kết cấu chịu nhiệt, tẩm màng nhện loa"),
        "en": ("Epoxy / Phenolic Resin", "Heat-resistant structural adhesive and damper resin"),
        "ja": ("エポキシ / フェノール樹脂", "耐熱構造接着剤・ダンパー含浸樹脂"),
        "zh": ("环氧树脂 / 酚醛树脂", "耐热结构胶及定心支片浸渍树脂"),
    }),
    (r"\bptfe\b|\bteflon\b|\bperfluor", {
        "vi": ("Nhựa Teflon (PTFE)", "Lớp chống dính, cách nhiệt, vòng đệm"),
        "en": ("Teflon / PTFE Fluoropolymer", "Non-stick coating, thermal insulator, seal ring"),
        "ja": ("テフロン (PTFE)", "非粘着コーティング、絶縁・シールリング"),
        "zh": ("特氟龙 (PTFE)", "防粘涂层、隔热及密封垫圈"),
    }),
    (r"\bsilicone\b|\bpdms\b|\bsiloxane\b", {
        "vi": ("Dầu / Mỡ Silicone (PDMS)", "Chất tách khuôn, keo silicone hoặc mỹ phẩm (dễ gây bong keo)"),
        "en": ("Silicone Oil / PDMS", "Mold release, silicone sealant, or cosmetics (adhesion killer)"),
        "ja": ("シリコーンオイル・グリース (PDMS)", "離型剤、シリコーン系接着剤、化粧品（接着阻害物質）"),
        "zh": ("硅油 / 硅脂 (PDMS)", "脱模剂、硅酮胶或化妆品残留（强致脱胶污染物）"),
    }),
    (r"\bkaolin\b", {
        "vi": ("Đất sét trắng Kaolin", "Khoáng độn tráng giấy ảnh / cao su"),
        "en": ("Kaolin Clay Mineral", "Paper coating and rubber reinforcing mineral filler"),
        "ja": ("カオリン粘土鉱物", "製紙塗工・ゴム補強用鉱物フィラー"),
        "zh": ("高岭土矿物", "纸张涂布或橡胶补强矿物填料"),
    }),
    (r"\btalc\b", {
        "vi": ("Bột tan (Talc)", "Chất độn chống dính khuôn, tăng độ cứng nhựa/cao su"),
        "en": ("Talc Mineral", "Anti-block filler and polymer/rubber stiffening agent"),
        "ja": ("タルク（滑石）", "アンチブロッキング剤・樹脂剛性向上フィラー"),
        "zh": ("滑石粉 (Talc)", "防粘连填料及塑料/橡胶刚性增强剂"),
    }),
    (r"\bquartz\b", {
        "vi": ("Thạch anh tinh thể (α-SiO₂)", "Cát thạch anh / bột độn siêu cứng chịu mài mòn"),
        "en": ("Crystalline Quartz (α-SiO₂)", "Silica sand / hard wear-resistant inorganic filler"),
        "ja": ("結晶石英 (α-SiO₂)", "石英砂・高硬度耐摩耗無機フィラー"),
        "zh": ("结晶石英 (α-SiO₂)", "石英砂或高硬度耐磨无机填料"),
    }),
    (r"\bmica\b", {
        "vi": ("Bột khoáng Mica", "Chất độn tăng độ cứng & ổn định kích thước cho nhựa PP"),
        "en": ("Mica Mineral Filler", "Reinforcing filler improving stiffness and dimensional stability"),
        "ja": ("マイカ（雲母）フィラー", "PP 樹脂等の剛性・寸法安定性向上フィラー"),
        "zh": ("云母矿物填料", "提高 PP 等塑料刚性与尺寸稳定性的填料"),
    }),
    (r"\bsilica\b|\bsio2\b", {
        "vi": ("Bột Silica (SiO₂) / Sợi thủy tinh", "Chất độn gia cường hoặc hạt chống ẩm"),
        "en": ("Silica (SiO₂) / Glass Fiber", "Reinforcing filler or desiccant silica particle"),
        "ja": ("シリカ (SiO₂) / ガラス繊維", "補強フィラーまたは乾燥剤粒子"),
        "zh": ("二氧化硅 (SiO₂) / 玻璃纤维", "补强填料或干燥剂微粒"),
    }),
    (r"\bsilicate\b", {
        "vi": ("Bột khoáng Silicat (Mica / Talc / Thủy tinh)", "Chất độn khoáng vô cơ chịu nhiệt"),
        "en": ("Silicate Mineral (Mica / Talc / Glass)", "Heat-resistant inorganic mineral filler"),
        "ja": ("ケイ酸塩鉱物（マイカ / タルク / ガラス）", "耐熱無機鉱物フィラー"),
        "zh": ("硅酸盐矿物（云母 / 滑石 / 玻纤）", "耐高温无机矿物填料"),
    }),
    (r"\bbarite\b|\bbaso4\b|\bbarium sulfate\b", {
        "vi": ("Bột khoáng Bari Sunfat (BaSO₄ / Barite)", "Bột độn tỷ trọng cao, cách âm / cản tia X trong nhựa và sơn"),
        "en": ("Barium Sulfate / Barite (BaSO₄)", "High-density acoustic/radiation-shielding mineral filler"),
        "ja": ("硫酸バリウム・重晶石 (BaSO₄)", "高比重・遮音/X線遮蔽用無機フィラー"),
        "zh": ("硫酸钡 / 重晶石 (BaSO₄)", "塑料与涂料中的高密度隔音/防辐射填料"),
    }),
    (r"\bgypsum\b|\bcaso4\b|\bcalcium sulfate\b|\bsulfate\b", {
        "vi": ("Khoáng Sunfat Vô cơ (Thạch cao CaSO₄·2H₂O / BaSO₄)", "Bột khoáng vô cơ, thạch cao xây dựng hoặc chất độn công nghiệp"),
        "en": ("Inorganic Sulfate (Gypsum CaSO₄·2H₂O / BaSO₄)", "Inorganic sulfate mineral, plaster dust, or industrial filler"),
        "ja": ("無機硫酸塩鉱物（石膏 CaSO₄·2H₂O / BaSO₄）", "石膏粉塵または工業用無機フィラー"),
        "zh": ("无机硫酸盐矿物（石膏 CaSO₄·2H₂O / BaSO₄）", "建筑石膏粉尘或工业无机填料"),
    }),
    (r"\bapatite\b|\bhydroxyapatite\b|\bphosphate\b|\bca3\(po4\)2\b", {
        "vi": ("Khoáng Phốt-phát Vô cơ (Ca₃(PO₄)₂ / Hydroxyapatite)", "Chất độn vô cơ, tro khoáng hoặc phụ gia chống vón"),
        "en": ("Inorganic Phosphate (Ca₃(PO₄)₂ / Hydroxyapatite)", "Inorganic filler, mineral ash, or anti-caking agent"),
        "ja": ("無機リン酸塩（リン酸カルシウム / アパタイト）", "無機フィラー、鉱物灰、固結防止剤"),
        "zh": ("无机磷酸盐（磷酸钙 / 羟基磷灰石）", "无机填料、矿物灰分或抗结块剂"),
    }),
    (r"\bbicarbonate\b|\bnahco3\b", {
        "vi": ("Muối Bicacbonat Vô cơ (NaHCO₃ / Baking Soda)", "Cặn muối kiềm tẩy rửa, trung hòa flux hoặc chất tạo xốp"),
        "en": ("Inorganic Bicarbonate Salt (NaHCO₃)", "Alkaline cleaning salt residue, flux neutralizer, or blowing agent"),
        "ja": ("無機炭酸水素塩 (NaHCO₃ / 重曹)", "アルカリ洗浄残渣、フラックス中和剤、発泡剤"),
        "zh": ("无机碳酸氢盐 (NaHCO₃ / 小苏打)", "碱性清洗盐残留、助焊剂中和剂或发泡剂"),
    }),
    (r"\bnitrate\b|\bnano3\b|\bkno3\b", {
        "vi": ("Muối Nitrat Vô cơ (NaNO₃ / KNO₃)", "Tạp chất ion vô cơ, cặn muối ăn mòn hoặc hóa chất xử lý bề mặt"),
        "en": ("Inorganic Nitrate Salt (NaNO₃ / KNO₃)", "Ionic salt residue, corrosion product, or surface-treatment salt"),
        "ja": ("無機硝酸塩 (NaNO₃ / KNO₃)", "イオン性塩残渣、腐食生成物、表面処理剤"),
        "zh": ("无机硝酸盐 (NaNO₃ / KNO₃)", "离子盐杂质、腐蚀盐残余或表面处理化学品"),
    }),
    (r"\bdolomite\b|\bcamg\(co3\)2\b", {
        "vi": ("Khoáng Đô-lô-mít (CaMg(CO₃)₂)", "Bột khoáng cacbonat kép canxi–magiê dùng làm chất độn vô cơ"),
        "en": ("Dolomite Mineral (CaMg(CO₃)₂)", "Calcium-magnesium double carbonate mineral filler"),
        "ja": ("ドロマイト鉱物 (CaMg(CO₃)₂)", "カルシウム・マグネシウム複炭酸塩フィラー"),
        "zh": ("白云石矿物 (CaMg(CO₃)₂)", "钙镁复碳酸盐无机填料"),
    }),
    (r"\bhydromagnesite\b|\baragonite\b|\bbasic magnesium carbonate\b", {
        "vi": ("Cacbonat Magiê Kiềm / Hydromagnesite / Aragonite", "Phụ gia chống cháy không halogen hoặc đa hình khoáng Cacbonat"),
        "en": ("Hydromagnesite / Aragonite / Basic Mg Carbonate", "Halogen-free flame retardant or carbonate polymorph"),
        "ja": ("ハイドロマグネサイト / アラゴナイト / 塩基性炭酸マグネシウム", "ノンハロゲン難燃剤または炭酸塩多形"),
        "zh": ("水菱镁矿 / 文石 / 碱式碳酸镁", "无卤阻燃剂或碳酸盐多晶型矿物"),
    }),
    (r"\bcaco3\b|\bcalcium carbonate\b|\bcarbonate\b|\bcalcite\b", {
        "vi": ("Bột đá vôi / Đá phấn (CaCO₃)", "Chất độn vô cơ phổ biến trong nhựa, cao su, giấy"),
        "en": ("Calcium Carbonate / Calcite (CaCO₃)", "Common inorganic mineral filler in plastics, rubber, paper"),
        "ja": ("炭酸カルシウム / 方解石 (CaCO₃)", "プラスチック・ゴム・紙中の一般的無機フィラー"),
        "zh": ("碳酸钙 / 方解石 (CaCO₃)", "塑料、橡胶和纸张中的常见无机填料"),
    }),
    (r"\bmg\(oh\)2\b|\bbrucite\b|\bmagnesium hydroxide\b", {
        "vi": ("Bột chống cháy Magiê Hydroxit (Mg(OH)₂ / Brucite)", "Phụ gia chống cháy không halogen chịu nhiệt cao trong nhựa kỹ thuật"),
        "en": ("Magnesium Hydroxide Flame Retardant (Mg(OH)₂ / Brucite)", "High-temperature halogen-free flame retardant in engineering plastics"),
        "ja": ("水酸化マグネシウム難燃剤 (Mg(OH)₂ / ブルーサイト)", "エンプラ向け高耐熱ノンハロゲン難燃剤"),
        "zh": ("氢氧化镁阻燃剂 (Mg(OH)₂ / 水镁石)", "工程塑料中的耐高温无卤阻燃剂"),
    }),
    (r"\bal\(oh\)3\b|\baluminum hydroxide\b|\bmetal hydroxide\b", {
        "vi": ("Bột chống cháy không halogen ATH (Al(OH)₃)", "Phụ gia chống cháy vô cơ trong keo và nhựa"),
        "en": ("ATH Flame Retardant (Al(OH)₃)", "Inorganic halogen-free flame retardant in adhesives/plastics"),
        "ja": ("水酸化アルミニウム難燃剤 ATH (Al(OH)₃)", "接着剤・樹脂用無機難燃フィラー"),
        "zh": ("氢氧化铝阻燃剂 ATH (Al(OH)₃)", "胶黏剂与塑料中的无机阻燃填料"),
    }),
    (r"\biron oxide\b|\bhematite\b|\bferrite\b|\bfe2o3\b|\bfe3o4\b", {
        "vi": ("Oxit Sắt / Bụi Nam châm Ferrite (Fe₂O₃ / Fe₃O₄)", "Bụi nam châm Ferrite, gỉ sắt từ mạch từ loa hoặc bột màu oxit sắt"),
        "en": ("Iron Oxide / Ferrite Magnet Dust (Fe₂O₃ / Fe₃O₄)", "Ferrite magnet debris, rust from magnet circuit, or iron-oxide pigment"),
        "ja": ("酸化鉄 / フェライト磁石粉 (Fe₂O₃ / Fe₃O₄)", "磁気回路由来のフェライト粉・錆または酸化鉄顔料"),
        "zh": ("氧化铁 / 铁氧体磁粉 (Fe₂O₃ / Fe₃O₄)", "扬声器磁路铁氧体碎屑、铁锈或氧化铁颜料"),
    }),
    (r"\btitanium dioxide\b|\btio2\b|\brutile\b|\banatase\b", {
        "vi": ("Bột trắng Titan Đioxit (TiO₂)", "Bột màu trắng / phụ gia chống tia UV trong nhựa, sơn và giấy"),
        "en": ("Titanium Dioxide White Pigment (TiO₂)", "White pigment / UV stabilizer in plastics, coatings, and paper"),
        "ja": ("二酸化チタン白色顔料 (TiO₂)", "樹脂・塗料・紙中の白色顔料／紫外線遮蔽剤"),
        "zh": ("二氧化钛钛白粉 (TiO₂)", "塑料、涂料及纸张中的白色颜料与抗 UV 助剂"),
    }),
    (r"\binorganic salt\b|\bnon-organic backbone\b", {
        "vi": ("Muối / Khoáng chất / Oxit Vô cơ (Không có khung Polymer hữu cơ)", "Vật liệu vô cơ — kiểm tra kết quả Bản thể học Vô cơ Stage 5 hoặc SEM-EDS/XRF"),
        "en": ("Inorganic Salt / Mineral / Oxide (Non-Organic Backbone)", "Inorganic material — check Stage 5 Inorganic Ontology or SEM-EDS/XRF"),
        "ja": ("無機塩・鉱物・酸化物（有機ポリマー骨格なし）", "無機材料 — Stage 5 無機オントロジーまたは SEM-EDS/XRF で確認"),
        "zh": ("无机盐 / 矿物 / 氧化物（无有机聚合物骨架）", "无机材料 — 请结合 Stage 5 无机本体或 SEM-EDS/XRF 确认"),
    }),
    (r"\bpvc\b|\bpvac\b", {
        "vi": ("Nhựa PVC / Keo PVAc", "Nhựa chứa Clo (vỏ dây, ống mềm) hoặc keo sữa gỗ PVAc"),
        "en": ("PVC Plastic / PVAc Adhesive", "Chlorinated vinyl (wire jacket/tubing) or PVAc wood glue"),
        "ja": ("PVC 樹脂 / PVAc 酢酸ビニル接着剤", "塩ビ被覆・チューブまたは木工用 PVAc 接着剤"),
        "zh": ("PVC 塑料 / PVAc 白乳胶", "含氯乙烯护套管材或 PVAc 聚醋酸乙烯胶"),
    }),
    (r"\bdop\b|\bdehp\b|\bdbp\b|\bbbp\b|\bphthalate\b", {
        "vi": ("Chất hóa dẻo Phthalate (DOP/DEHP)", "Phụ gia làm mềm nhựa PVC, dễ thôi nhiễm bề mặt"),
        "en": ("Phthalate Plasticizer (DOP/DEHP)", "PVC softener prone to surface exudation"),
        "ja": ("フタル酸エステル系可塑剤 (DOP/DEHP)", "PVC 軟化剤（表面移行・汚染しやすい）"),
        "zh": ("邻苯二甲酸酯增塑剂 (DOP/DEHP)", "PVC 增塑剂，易向表面迁移析出"),
    }),
    (r"\bmetallic fatty-acid salt\b|\bstearate\b|\bsoap\b", {
        "vi": ("Xà phòng kim loại / Gỉ muối axit béo", "Thường sinh ra do dầu mỡ ăn mòn dây đồng cuộn âm hoặc phụ gia tách khuôn"),
        "en": ("Metallic Fatty-Acid Salt (Metal Stearate / Soap)", "Often formed by grease corroding copper voice-coil wire or mold release"),
        "ja": ("金属石鹸 / 脂肪酸金属塩", "油脂による銅線腐食生成物または離型剤由来のステアリン酸塩"),
        "zh": ("金属皂 / 脂肪酸金属盐", "常由油脂腐蚀音圈铜线产生或源自硬脂酸盐脱模剂"),
    }),
    (r"\brosin\b|\bflux\b", {
        "vi": ("Nhựa thông hàn mạch (Rosin Flux)", "Tàn dư nhựa thông sau công đoạn hàn thiếc chân loa"),
        "en": ("Soldering Rosin Flux", "Colophony flux residue from lead/terminal soldering"),
        "ja": ("はんだ付けロジンフラックス", "端子はんだ付け工程後のロジンフラックス残渣"),
        "zh": ("焊接松香助焊剂 (Rosin Flux)", "焊锡工序后残留的松香助焊剂"),
    }),
    (r"\bfatty carboxylic acid\b|\bstearic acid\b", {
        "vi": ("Axit béo mạch dài (Axit Stearic)", "Phụ gia bôi trơn khuôn, sáp hoặc sản phẩm phân hủy dầu mỡ"),
        "en": ("Long-Chain Fatty Acid (Stearic Acid)", "Mold lubricant, wax, or degraded lipid/oil"),
        "ja": ("長鎖脂肪酸（ステアリン酸）", "滑剤、ワックス、または油脂分解物"),
        "zh": ("长链脂肪酸（硬脂酸）", "脱模润滑剂、蜡或油脂降解产物"),
    }),
    (r"\btriglyceride\b|\bvegetable\b|\bbiological oil\b|\blipid\b", {
        "vi": ("Dầu thực vật / Mỡ động vật / Dầu ăn", "Dị vật dầu mỡ thực phẩm hoặc bã nhờn từ tay công nhân"),
        "en": ("Vegetable / Animal Oil / Lipid Triglyceride", "Food oil contamination or human skin sebum/fingerprint"),
        "ja": ("植物油・動物脂・トリグリセリド脂質", "食品油脂汚染または作業者の皮脂・指紋"),
        "zh": ("植物油 / 动物油脂 / 甘油三酯", "食用油脂污染或操作人员皮肤油脂残留"),
    }),
    (r"\bcellulose\b|\bstarch\b|\bpolysaccharide\b|\bpaper\b|\bcotton\b", {
        "vi": ("Bụi giấy / Sợi bông tăm / Màng giấy loa / Tinh bột", "Dị vật từ giấy lau, thùng carton, bông tăm hoặc thực phẩm"),
        "en": ("Cellulose Fiber / Paper / Cotton Swab / Starch", "Lint from wipes, carton, cotton swabs, paper cone, or starch"),
        "ja": ("セルロース繊維 / 紙粉 / 綿棒繊維 / デンプン", "ワイパー、段ボール、綿棒、紙コーン、または食品由来の異物"),
        "zh": ("纤维素 / 纸屑 / 棉签纤维 / 淀粉", "擦拭纸、纸箱、棉签、纸盆或淀粉异物"),
    }),
    (r"\baqueous\b|\bmoisture\b|\bwater\b", {
        "vi": ("Nước / Hơi ẩm / Dung dịch gốc nước", "Nhiễm ẩm, mồ hôi nước, kem gốc nước hoặc dung dịch thực phẩm"),
        "en": ("Water / Moisture / Aqueous Solution", "Moisture condensation, sweat, or aqueous chemical residue"),
        "ja": ("水分 / 湿気 / 水溶液", "結露、汗、または水系溶液の残留"),
        "zh": ("水分 / 潮气 / 水性溶液", "受潮冷凝、汗液或水性溶液残留"),
    }),
    (r"\bprotein\b|\bbiological\b|\bamide polymer\b", {
        "vi": ("Tế bào da chết / Tóc / Gàu / Nấm mốc (hoặc Nhựa Nylon)", "Dị vật sinh học từ người vận hành/kho ẩm hoặc polymer nhóm Amide"),
        "en": ("Biological Protein (Skin / Hair / Mold) or Polyamide", "Human biological debris, mold, or amide-backbone polymer"),
        "ja": ("生体タンパク質（皮膚片・毛髪・カビ）またはポリアミド", "作業者由来の生体異物・カビ、またはアミド系樹脂"),
        "zh": ("生物蛋白（皮屑 / 毛发 / 霉菌）或聚酰胺", "人体生物碎屑、霉菌或酰胺类聚合物"),
    }),
    (r"\boxidized\b|\boxidation\b", {
        "vi": ("Dầu mỡ / Nhựa bị Oxy hóa (Lão hóa nhiệt)", "Dấu hiệu dầu bôi trơn hoặc nhựa đã xuống cấp do nhiệt/UV"),
        "en": ("Oxidized Oil / Polymer (Thermal or UV Aging)", "Thermal/UV oxidative degradation of oil or polymer"),
        "ja": ("酸化劣化油脂・樹脂（熱・UV 劣化）", "潤滑油または樹脂の熱・紫外線酸化劣化兆候"),
        "zh": ("氧化油脂 / 老化聚合物（热/紫外老化）", "润滑油或塑料受热/紫外线氧化降解迹象"),
    }),
    (r"\bfar-ir\b|\bmetal oxide\b|\bal2o3\b|\btio2\b|\bmgo\b", {
        "vi": ("Bột Oxit kim loại vô cơ (Al₂O₃ / TiO₂ / Fe₂O₃ / MgO)", "Phụ gia bột trắng (TiO₂), bụi nam châm Ferrite (Fe₂O₃) hoặc gốm mài (Al₂O₃)"),
        "en": ("Inorganic Metal Oxide (Al₂O₃ / TiO₂ / Fe₂O₃ / MgO)", "TiO₂ white pigment, ferrite dust (Fe₂O₃), or abrasive alumina (Al₂O₃)"),
        "ja": ("無機金属酸化物 (Al₂O₃ / TiO₂ / Fe₂O₃ / MgO)", "白色顔料 (TiO₂)、フェライト粉 (Fe₂O₃)、または研磨アルミナ (Al₂O₃)"),
        "zh": ("无机金属氧化物 (Al₂O₃ / TiO₂ / Fe₂O₃ / MgO)", "钛白粉 (TiO₂)、铁氧体磁粉 (Fe₂O₃) 或氧化铝磨料 (Al₂O₃)"),
    }),
]

_DISPOSITION_I18N: dict[str, dict[str, str]] = {
    "EXPLAINED": {
        "vi": "Đã giải thích sạch (Không có đỉnh dư bất thường)",
        "en": "Cleanly Explained (No abnormal unexplained residual peaks)",
        "ja": "完全に説明済み（異常な未説明残差ピークなし）",
        "zh": "完全解释（无异常未解释残余峰）",
    },
    "AQUEOUS_MOISTURE": {
        "vi": "Nhiễm nước / Hơi ẩm / Dung dịch gốc nước",
        "en": "Water / Moisture / Aqueous Solution Contamination",
        "ja": "水分・湿気・水系溶液による汚染",
        "zh": "水分 / 潮气 / 水性溶液污染",
    },
    "BIOLOGICAL_PROTEIN_LIPID": {
        "vi": "Dị vật sinh học (Da chết / Tóc / Mồ hôi dầu / Nấm mốc / Thực phẩm)",
        "en": "Biological Contaminant (Skin / Hair / Sebum / Mold / Food)",
        "ja": "生体由来異物（皮膚片・毛髪・皮脂・カビ・食品）",
        "zh": "生物异物（皮屑 / 毛发 / 皮脂 / 霉菌 / 食品）",
    },
    "CELLULOSE_POLYSACCHARIDE": {
        "vi": "Dị vật sợi giấy / Bông tăm / Màng giấy / Tinh bột",
        "en": "Cellulose Fiber / Paper / Cotton Swab / Starch Contaminant",
        "ja": "セルロース繊維・紙粉・綿棒・デンプン異物",
        "zh": "纤维素 / 纸屑 / 棉签 / 淀粉异物",
    },
    "OXIDATION_CARBONYL": {
        "vi": "Dấu hiệu oxy hóa / Tạp chất chứa nhóm Carbonyl (Keo/Dầu/Acid lạ)",
        "en": "Oxidation / Unexplained Carbonyl Impurity (Foreign Glue/Oil/Acid)",
        "ja": "酸化劣化・未説明カルボニル不純物（異種接着剤・油・酸）",
        "zh": "氧化迹象 / 含羰基未知杂质（异种胶/油/酸）",
    },
    "UNKNOWN_CONTAMINANT": {
        "vi": "Dị vật lạ ngoài tập chuẩn (Cần đối chiếu bảng Tiên đề & Toàn phổ)",
        "en": "Out-of-Set Unknown Contaminant (Inspect Axioms & Full Spectrum)",
        "ja": "標準セット外の未知異物（物理化学公理と全スペクトルを参照）",
        "zh": "库外未知异物（需对照第一性原理公理与全谱）",
    },
}

_DISPOSITION_VI: dict[str, str] = {k: v["vi"] for k, v in _DISPOSITION_I18N.items()}

_FALLBACK_LABEL_I18N: dict[str, tuple[str, str]] = {
    "vi": ("Hỗn hợp / Vật liệu công nghiệp đa chức", "Đối chiếu phổ chuẩn nội bộ nhà máy hoặc bảng tiên đề quang phổ"),
    "en": ("Multi-Functional Industrial Polymer / Blend", "Cross-check against factory reference folder or spectroscopic axioms"),
    "ja": ("多機能工業材料・複合ブレンド", "社内標準スペクトルフォルダまたは分光公理表と照合してください"),
    "zh": ("多功能工业材料 / 复合共混物", "请对照厂内标准光谱库或光谱公理表进行复核"),
}


def resolve_localized_label(name: str, slot_id: str = "", lang: str = "vi") -> dict[str, str]:
    """Return localized industrial name and shop-floor context for any chemical label."""
    l = normalize_lang(lang)
    text = f"{name or ''}".lower()
    for pat, lang_map in _KEYWORD_NOMENCLATURE_I18N:
        if re.search(pat, text):
            loc_name, loc_role = lang_map.get(l, lang_map["en"])
            return {
                "name": loc_name,
                "role": loc_role,
                "vi_name": lang_map["vi"][0],
                "en_name": lang_map["en"][0],
                "ja_name": lang_map["ja"][0],
                "zh_name": lang_map["zh"][0],
                "role_hint": lang_map["vi"][1],
            }
    sid = (slot_id or "").strip().lower()
    if sid in _SLOT_NOMENCLATURE_I18N:
        lang_map = _SLOT_NOMENCLATURE_I18N[sid]
        loc_name, loc_role = lang_map.get(l, lang_map["en"])
        return {
            "name": loc_name,
            "role": loc_role,
            "vi_name": lang_map["vi"][0],
            "en_name": lang_map["en"][0],
            "ja_name": lang_map["ja"][0],
            "zh_name": lang_map["zh"][0],
            "role_hint": lang_map["vi"][1],
        }
    fb_name, fb_role = _FALLBACK_LABEL_I18N.get(l, _FALLBACK_LABEL_I18N["en"])
    return {
        "name": name or fb_name,
        "role": fb_role,
        "vi_name": name or _FALLBACK_LABEL_I18N["vi"][0],
        "en_name": name or _FALLBACK_LABEL_I18N["en"][0],
        "ja_name": name or _FALLBACK_LABEL_I18N["ja"][0],
        "zh_name": name or _FALLBACK_LABEL_I18N["zh"][0],
        "role_hint": _FALLBACK_LABEL_I18N["vi"][1],
    }


def resolve_plain_label(name: str, slot_id: str = "", lang: str = "vi") -> dict[str, str]:
    """Backward-compatible wrapper returning localized + `vi_name`/`role_hint` shop-floor labels."""
    return resolve_localized_label(name, slot_id=slot_id, lang=lang)


def resolve_disposition(disposition: str, lang: str = "vi") -> str:
    """Return localized description of a Stage 4 residual triage disposition."""
    l = normalize_lang(lang)
    entry = _DISPOSITION_I18N.get(disposition)
    if entry is None:
        return disposition
    return entry.get(l) or entry.get("en") or entry.get("vi") or disposition


def resolve_disposition_vi(disposition: str) -> str:
    """Return plain Vietnamese description of a Stage 4 residual triage disposition."""
    return resolve_disposition(disposition, lang="vi")


# Canonical plain-language material names with usual abbreviations (never raw internal IDs).
# Strictly avoids "Nhựa" for cellulose, protein, and inorganic minerals.
_CANONICAL_PLAIN_MATERIAL_NAMES: dict[str, tuple[str, str]] = {
    "olefin": ("Nhựa Polyolefin (PE/PP)", "Polyolefin (PE/PP)"),
    "polyolefin": ("Nhựa Polyolefin (PE/PP)", "Polyolefin (PE/PP)"),
    "olefin/polypropylene": ("Polypropylene (PP)", "Polypropylene (PP)"),
    "polypropylene": ("Polypropylene (PP)", "Polypropylene (PP)"),
    "polypropylene_pp": ("Polypropylene (PP)", "Polypropylene (PP)"),
    "polyolefin/polypropylene_pp": ("Polypropylene (PP)", "Polypropylene (PP)"),
    "olefin/polyethylene": ("Polyethylene (PE)", "Polyethylene (PE)"),
    "polyethylene": ("Polyethylene (PE)", "Polyethylene (PE)"),
    "polyethylene_hdpe": ("Polyethylene tỷ trọng cao (HDPE)", "High-Density Polyethylene (HDPE)"),
    "polyethylene_ldpe": ("Polyethylene tỷ trọng thấp (LDPE)", "Low-Density Polyethylene (LDPE)"),
    "polyethylene_wax": ("Polyethylene / Sáp PE (PE)", "Polyethylene / PE Wax (PE)"),
    "polyolefin/polyethylene_hdpe": ("Polyethylene tỷ trọng cao (HDPE)", "High-Density Polyethylene (HDPE)"),
    "polyolefin/polyethylene_ldpe": ("Polyethylene tỷ trọng thấp (LDPE)", "Low-Density Polyethylene (LDPE)"),
    "polyolefin/polyethylene_wax": ("Polyethylene / Sáp PE (PE)", "Polyethylene / PE Wax (PE)"),
    "polyester": ("Polyethylene terephthalate / Polyester (PET/PBT)", "Polyester (PET/PBT)"),
    "pet": ("Polyethylene terephthalate (PET)", "Polyethylene Terephthalate (PET)"),
    "polyester_pet": ("Polyethylene terephthalate (PET)", "Polyethylene Terephthalate (PET)"),
    "polyester/polyester_pet": ("Polyethylene terephthalate (PET)", "Polyethylene Terephthalate (PET)"),
    "polyester_pbt": ("Polybutylene terephthalate (PBT)", "Polybutylene Terephthalate (PBT)"),
    "polyester/polyester_pbt": ("Polybutylene terephthalate (PBT)", "Polybutylene Terephthalate (PBT)"),
    "polyester_pla": ("Polylactic acid (PLA)", "Polylactic Acid (PLA)"),
    "polyester/polyester_pla": ("Polylactic acid (PLA)", "Polylactic Acid (PLA)"),
    "pc": ("Nhựa Polycarbonate (PC)", "Polycarbonate (PC)"),
    "polycarbonate": ("Nhựa Polycarbonate (PC)", "Polycarbonate (PC)"),
    "polycarbonate_bpa": ("Nhựa Polycarbonate (PC)", "Polycarbonate (PC)"),
    "polycarbonate/polycarbonate_bpa": ("Nhựa Polycarbonate (PC)", "Polycarbonate (PC)"),
    "styrenic": ("Polystyrene / Nhựa Styrenic (PS/ABS)", "Polystyrene / Styrenic (PS/ABS)"),
    "polystyrene": ("Polystyrene (PS)", "Polystyrene (PS)"),
    "polystyrene_ps": ("Polystyrene (PS)", "Polystyrene (PS)"),
    "styrenic/polystyrene_ps": ("Polystyrene (PS)", "Polystyrene (PS)"),
    "abs": ("Nhựa Acrylonitrile butadiene styrene (ABS)", "Acrylonitrile Butadiene Styrene (ABS)"),
    "abs_terpolymer": ("Nhựa Acrylonitrile butadiene styrene (ABS)", "Acrylonitrile Butadiene Styrene (ABS)"),
    "styrenic/abs_terpolymer": ("Nhựa Acrylonitrile butadiene styrene (ABS)", "Acrylonitrile Butadiene Styrene (ABS)"),
    "polyamide": ("Polyamide / Nylon (PA)", "Polyamide / Nylon (PA)"),
    "polyamide_pa6": ("Polyamide 6 / Nylon 6 (PA6)", "Polyamide 6 / Nylon 6 (PA6)"),
    "polyamide_pa66": ("Polyamide 66 / Nylon 66 (PA66)", "Polyamide 66 / Nylon 66 (PA66)"),
    "polyamide_pa12": ("Polyamide 12 / Nylon 12 (PA12)", "Polyamide 12 / Nylon 12 (PA12)"),
    "pvc": ("Nhựa Polyvinyl chloride (PVC)", "Polyvinyl Chloride (PVC)"),
    "pvc_vinyl": ("Nhựa Polyvinyl chloride (PVC)", "Polyvinyl Chloride (PVC)"),
    "pvc_rigid": ("Nhựa Polyvinyl chloride cứng (PVC)", "Rigid Polyvinyl Chloride (PVC)"),
    "pvc_plasticized": ("Nhựa Polyvinyl chloride dẻo (PVC)", "Plasticized Polyvinyl Chloride (PVC)"),
    "acrylic": ("Polymethyl methacrylate / Acrylic (PMMA)", "Polymethyl Methacrylate / Acrylic (PMMA)"),
    "pmma": ("Polymethyl methacrylate (PMMA)", "Polymethyl Methacrylate (PMMA)"),
    "pmma_acrylic": ("Polymethyl methacrylate / Acrylic (PMMA)", "Polymethyl Methacrylate / Acrylic (PMMA)"),
    "pu": ("Polyurethane (PU)", "Polyurethane (PU)"),
    "polyurethane": ("Polyurethane (PU)", "Polyurethane (PU)"),
    "polyurethane_tpu": ("Polyurethane nhiệt dẻo (TPU/PU)", "Thermoplastic Polyurethane (TPU/PU)"),
    "epoxy": ("Nhựa Epoxy (EP)", "Epoxy Resin (EP)"),
    "epoxy_bpa": ("Nhựa Epoxy (EP)", "Epoxy Resin (EP)"),
    "epoxy_phenolic": ("Nhựa Epoxy / Phenolic (EP/PF)", "Epoxy / Phenolic Resin (EP/PF)"),
    "silicone": ("Silicone / Polydimethylsiloxane (PDMS)", "Silicone / Polydimethylsiloxane (PDMS)"),
    "silicone_pdms": ("Silicone / Polydimethylsiloxane (PDMS)", "Silicone / Polydimethylsiloxane (PDMS)"),
    "fluoro": ("Polytetrafluoroethylene / Polymer Flo (PTFE)", "Fluoropolymer (PTFE/FEP/PVDF)"),
    "fluoropolymer": ("Polytetrafluoroethylene / Polymer Flo (PTFE)", "Fluoropolymer (PTFE/FEP/PVDF)"),
    "ptfe_fep": ("Polytetrafluoroethylene (PTFE/FEP)", "Polytetrafluoroethylene (PTFE/FEP)"),
    "fluoropolymer/ptfe_fep": ("Polytetrafluoroethylene (PTFE/FEP)", "Polytetrafluoroethylene (PTFE/FEP)"),
    "pom": ("Polyoxymethylene / Acetal (POM)", "Polyoxymethylene / Acetal (POM)"),
    "polyacetal_pom": ("Polyoxymethylene / Acetal (POM)", "Polyoxymethylene / Acetal (POM)"),
    "cellulose": ("Cellulose / Sợi tự nhiên", "Cellulose / Natural Fibre"),
    "cellulose_fiber": ("Cellulose / Sợi tự nhiên", "Cellulose / Natural Fibre"),
    "cellulose_natural": ("Cellulose / Sợi tự nhiên", "Cellulose / Natural Fibre"),
    "protein": ("Protein / Sợi tự nhiên (len/tơ)", "Protein / Keratin Fibre"),
    "protein_keratin": ("Protein / Sợi tự nhiên (len/tơ)", "Protein / Keratin Fibre"),
    "pan": ("Polyacrylonitrile (PAN)", "Polyacrylonitrile (PAN)"),
    "polyacrylonitrile": ("Polyacrylonitrile (PAN)", "Polyacrylonitrile (PAN)"),
    "polyimide": ("Polyimide / Màng Kapton (PI)", "Polyimide / Kapton (PI)"),
    "polyimide_kapton": ("Polyimide / Màng Kapton (PI)", "Polyimide / Kapton (PI)"),
    "vinylester": ("Ethylene-vinyl acetate / Vinyl ester (EVA/PVAc)", "Vinyl Ester / EVA / PVAc"),
    "eva_pvac": ("Ethylene-vinyl acetate / Vinyl ester (EVA/PVAc)", "Vinyl Ester / EVA / PVAc"),
    "pvoh": ("Polyvinyl alcohol (PVOH)", "Polyvinyl Alcohol (PVOH)"),
    "diene": ("Cao su Diene (SBR/NBR/BR)", "Diene Elastomer (SBR/NBR/BR)"),
    "elastomer_diene": ("Cao su Diene (SBR/NBR/BR)", "Diene Elastomer (SBR/NBR/BR)"),
    "carbonate": ("Khoáng Canxi cacbonat (CaCO₃)", "Calcium Carbonate Mineral (CaCO3)"),
    "carbonate_caco3": ("Khoáng Canxi cacbonat (CaCO₃)", "Calcium Carbonate Mineral (CaCO3)"),
    "inorganic_carbonate": ("Khoáng Cacbonat vô cơ (CaCO₃)", "Inorganic Carbonate Mineral (CaCO3)"),
    "basic_magnesium_carbonate_aragonite": ("Khoáng Cacbonat (Aragonite / MgCO₃)", "Basic Magnesium Carbonate / Aragonite"),
    "silicate": ("Khoáng Silicat (Talc/Mica/Thạch anh)", "Silicate Mineral (Talc/Mica/Quartz)"),
    "silicate_mineral": ("Khoáng Silicat (Talc/Mica/Thạch anh)", "Silicate Mineral (Talc/Mica/Quartz)"),
    "inorganic_silicate": ("Khoáng Silicat vô cơ (Talc/Mica/Thạch anh)", "Inorganic Silicate Mineral"),
    "sulfate": ("Khoáng Sunfat vô cơ (CaSO₄/BaSO₄)", "Inorganic Sulfate Mineral (CaSO4/BaSO4)"),
    "inorganic_sulfate": ("Khoáng Sunfat vô cơ (CaSO₄/BaSO₄)", "Inorganic Sulfate Mineral (CaSO4/BaSO4)"),
    "barium_sulfate_barite": ("Khoáng Bari sunfat (BaSO₄ / Barite)", "Barium Sulfate / Barite (BaSO4)"),
    "calcium_sulfate_gypsum": ("Khoáng Thạch cao (CaSO₄·2H₂O)", "Gypsum / Calcium Sulfate (CaSO4)"),
    "oxide": ("Oxit kim loại vô cơ", "Inorganic Metal Oxide"),
    "inorganic_oxide": ("Oxit kim loại vô cơ", "Inorganic Metal Oxide"),
    "mineral": ("Khoáng chất vô cơ", "Inorganic Mineral"),
    "alumina_hydroxide": ("Nhôm hydroxit chống cháy (ATH / Al(OH)₃)", "Aluminum Hydroxide Flame Retardant (ATH)"),
    "phthalate_plasticizer": ("Chất hóa dẻo Phthalate (DOP/DEHP)", "Phthalate Plasticizer (DOP/DEHP)"),
    "melamine_resin": ("Nhựa Melamine-formaldehyde (MF)", "Melamine-Formaldehyde Resin (MF)"),
    "peek": ("Polyether ether ketone (PEEK)", "Polyether Ether Ketone (PEEK)"),
    "pps": ("Polyphenylene sulfide (PPS)", "Polyphenylene Sulfide (PPS)"),
}

_VIBRATIONAL_ASSIGNMENTS_VI: tuple[tuple[float, float, str], ...] = (
    (3600.0, 3720.0, "Dao động kéo giãn O-H tự do/khoáng"),
    (3200.0, 3599.0, "Dao động kéo giãn O-H / N-H liên kết hydro"),
    (3000.0, 3130.0, "Dao động kéo giãn =C-H vòng thơm / vinyl"),
    (2945.0, 2999.0, "Dao động kéo giãn bất đối xứng CH₃"),
    (2905.0, 2945.0, "Dao động kéo giãn bất đối xứng CH₂"),
    (2865.0, 2904.0, "Dao động kéo giãn đối xứng CH₃"),
    (2825.0, 2864.0, "Dao động kéo giãn đối xứng CH₂"),
    (2215.0, 2275.0, "Dao động kéo giãn nhóm nitril C≡N"),
    (2276.0, 2292.0, "Dao động kéo giãn nhóm isocyanate N=C=O"),
    (1760.0, 1815.0, "Dao động kéo giãn C=O cacbonat / este căng"),
    (1705.0, 1759.0, "Dao động kéo giãn C=O este / xeton / urethane"),
    (1625.0, 1690.0, "Dao động Amide I (C=O) / nối đôi C=C liên hợp"),
    (1575.0, 1624.0, "Dao động vòng thơm C=C"),
    (1505.0, 1574.0, "Dao động Amide II (N-H + C-N) / vòng thơm"),
    (1480.0, 1504.0, "Dao động vòng thơm C=C đặc trưng"),
    (1435.0, 1479.0, "Dao động biến dạng CH₂ / CH₃"),
    (1395.0, 1434.0, "Dao động ion cacbonat CO₃²⁻ / biến dạng CH₂"),
    (1355.0, 1394.0, "Dao động biến dạng đối xứng CH₃ (đặc trưng PP)"),
    (1310.0, 1354.0, "Dao động lắc CH₂ / kéo giãn C-N"),
    (1245.0, 1285.0, "Dao động Si-CH₃ / kéo giãn C-O este thơm"),
    (1200.0, 1244.0, "Dao động kéo giãn C-O-C / C-F"),
    (1135.0, 1199.0, "Dao động kéo giãn C-O / C-F / uốn CH hoặc nhóm sunfat SO₄²⁻"),
    (1065.0, 1134.0, "Dao động kéo giãn C-O / khung Si-O-Si"),
    (985.0, 1064.0, "Dao động Si-O-Si / C-O-C đường / khoáng silicat"),
    (935.0, 984.0, "Dao động uốn =C-H ngoài mặt phẳng / khung C-C"),
    (855.0, 934.0, "Dao động uốn CO₃²⁻ / vòng epoxit / khung C-C"),
    (780.0, 854.0, "Dao động Si-C / vòng thơm thế para / liên kết C-Cl"),
    (736.0, 779.0, "Dao động uốn C-H vòng thơm ngoài mặt phẳng"),
    (712.0, 735.0, "Dao động lắc mạch dài (CH₂)n / vòng thơm"),
    (675.0, 711.0, "Dao động uốn vòng phenyl đơn thế / liên kết C-Cl"),
    (590.0, 674.0, "Dao động kéo giãn C-Cl / uốn SO₄²⁻ / silicat"),
    (400.0, 589.0, "Dao động biến dạng khung vòng / mạng tinh thể vùng hồng ngoại xa"),
)

_INTERNAL_ID_RE = re.compile(r"^(?:T[0-4]_[A-Z0-9_]+|LEVEL_[0-9]_[A-Z0-9_]+|OPEN_SET_ALERT|[a-z0-9_]+/[a-z0-9_]+)$")


def assign_vibrational_band_vi(wn_cm1: float, fallback_en: str = "") -> str:
    """Return concise plain Vietnamese FTIR vibrational assignment for a wavenumber (cm^-1)."""
    v = float(wn_cm1)
    for lo, hi, label in _VIBRATIONAL_ASSIGNMENTS_VI:
        if lo <= v <= hi:
            return label
    if fallback_en:
        return fallback_en
    return f"Dải hấp thụ đặc trưng vùng {v:.0f} cm⁻¹"


def _clean_plain_name(raw: str, lang: str) -> str:
    s = str(raw or "").strip()
    if not s:
        return "chưa đủ căn cứ" if lang == "vi" else "insufficient evidence"
    # Strip leading [T4_EXACT_SPECIES] / [T3_...] tags if present
    s = re.sub(r"^\[[^\]]+\]\s*", "", s).strip()
    low = s.lower()
    if low in _CANONICAL_PLAIN_MATERIAL_NAMES:
        vi_n, en_n = _CANONICAL_PLAIN_MATERIAL_NAMES[low]
        return vi_n if lang == "vi" else en_n
    if "+" in s:
        parts = [p.strip() for p in s.split("+") if p.strip()]
        if len(parts) >= 2:
            return " + ".join(_clean_plain_name(p, lang) for p in parts)
    if "/" in low and not any(ch in s for ch in ("(", ")")):
        fam_p, sp_p = low.split("/", 1)
        for cand in (low, sp_p, fam_p):
            if cand in _CANONICAL_PLAIN_MATERIAL_NAMES:
                vi_n, en_n = _CANONICAL_PLAIN_MATERIAL_NAMES[cand]
                return vi_n if lang == "vi" else en_n
    # If string looks like a snake_case internal ID, look up via keyword nomenclature or humanize safely
    if _INTERNAL_ID_RE.match(s) or ("_" in s and " " not in s):
        token = low.split("/")[-1]
        if token in _CANONICAL_PLAIN_MATERIAL_NAMES:
            vi_n, en_n = _CANONICAL_PLAIN_MATERIAL_NAMES[token]
            return vi_n if lang == "vi" else en_n
        human = token.replace("_", " ").strip()
        nom = resolve_localized_label(human, slot_id=low.split("/")[0], lang=lang)
        if nom.get("name") and not _INTERNAL_ID_RE.match(nom["name"]):
            return nom["name"]
        return human.title()
    return s


def resolve_plain_material_name(
    canonical_name: str | None = None,
    *,
    ep: object | None = None,
    lang: str = "vi",
) -> str:
    """Resolve any material verdict into a plain Vietnamese/English name with usual abbreviation (or 'chưa đủ căn cứ')."""
    l = normalize_lang(lang)
    eff_lang = "vi" if l == "vi" else "en"

    # Composite blend handling
    if ep is not None and getattr(ep, "verdict_tier", "") == "T3_COMPOSITE_BLEND":
        ch = getattr(ep, "composite_hypothesis", None)
        if ch is not None and getattr(ch, "components", None):
            parts = []
            for c in ch.components:
                cid = c.get("species_id") or c.get("family_id") or c.get("name_vi") or c.get("name_en")
                parts.append(_clean_plain_name(str(cid or ""), eff_lang))
            if parts:
                return " + ".join(parts)

    # Check direct canonical_name lookup first (covers v5 groups like "olefin/polypropylene", "pc", "styrenic", etc.)
    if canonical_name:
        low = str(canonical_name).strip().lower()
        if low in _CANONICAL_PLAIN_MATERIAL_NAMES:
            vi_n, en_n = _CANONICAL_PLAIN_MATERIAL_NAMES[low]
            return vi_n if eff_lang == "vi" else en_n
        if "+" in low:
            parts = [p.strip() for p in low.split("+") if p.strip()]
            if len(parts) >= 2:
                return " + ".join(_clean_plain_name(p, eff_lang) for p in parts)

    # Check ep.species_id / ep.family_id in canonical table
    if ep is not None:
        sp_id = str(getattr(ep, "species_id", "") or "").strip().lower()
        fam_id = str(getattr(ep, "family_id", "") or "").strip().lower()
        for key in (f"{fam_id}/{sp_id}" if (fam_id and sp_id) else "", sp_id, fam_id):
            if key and key in _CANONICAL_PLAIN_MATERIAL_NAMES:
                vi_n, en_n = _CANONICAL_PLAIN_MATERIAL_NAMES[key]
                return vi_n if eff_lang == "vi" else en_n
        # Fall back to curated ep.verdict_label_vi / _en (cleaned of internal tags)
        lbl = str(getattr(ep, "verdict_label_vi" if eff_lang == "vi" else "verdict_label_en", "") or "").strip()
        if lbl and not lbl.lower().startswith(("tạm dừng", "abstain")):
            return _clean_plain_name(lbl, eff_lang)

    if canonical_name:
        return _clean_plain_name(str(canonical_name), eff_lang)

    return "chưa đủ căn cứ" if eff_lang == "vi" else "insufficient evidence"


def format_separating_band_vi(
    sep_band: dict | None,
    winner_vi: str,
    rival_vi: str,
) -> str:
    """Format the separating diagnostic wavenumber band in clear plain Vietnamese."""
    if not isinstance(sep_band, dict) or sep_band.get("wavenumber_cm1") is None:
        return "chưa có dải phân tách rõ rệt"
    wn = float(sep_band["wavenumber_cm1"])
    assign_vi = assign_vibrational_band_vi(wn, str(sep_band.get("assignment") or ""))
    direction = str(sep_band.get("direction") or "")
    if direction == "absent_in_winner_present_in_rival":
        return f"{wn:.0f} cm⁻¹ ({assign_vi}): đặc trưng của {rival_vi} nhưng vắng/rất yếu ở mẫu đo"
    return f"{wn:.0f} cm⁻¹ ({assign_vi}): rõ ở {winner_vi} nhưng yếu/vắng ở {rival_vi}"
