"""Industrial Bilingual Nomenclature Layer (Scientific IR Name -> Plain Vietnamese Shop-Floor Name & Role)."""

from __future__ import annotations

import re

# Mapping keyed by slot_id or keyword pattern -> (Vietnamese plain name, shop-floor role in loudspeaker manufacturing)
_SLOT_NOMENCLATURE: dict[str, tuple[str, str]] = {
    "polyolefin": (
        "Nhựa PP / PE (Polyolefin)",
        "Khung loa, gân nhựa hoặc túi bọc PE đóng gói",
    ),
    "styrenic": (
        "Nhựa cứng PS / Nhựa vỏ ABS",
        "Vỏ nhựa chống va đập, linh kiện ép phun",
    ),
    "polycarbonate": (
        "Nhựa kỹ thuật Polycarbonate (PC)",
        "Vỏ/khung chịu lực, nhựa trong chống va đập",
    ),
    "polyester": (
        "Màng loa PET / Nhựa kỹ thuật PBT",
        "Màng rung loa (diaphragm), khung nhựa chịu nhiệt",
    ),
    "acrylic": (
        "Nhựa Mica trong (PMMA) / Keo Acrylic (SGA)",
        "Keo kết cấu 2 thành phần dán mạch từ hoặc nhựa trong suốt",
    ),
    "polyamide": (
        "Nhựa Nylon (PA6 / PA66 / PA12)",
        "Bánh răng, khung chịu mài mòn, sợi gia cường",
    ),
    "polyimide": (
        "Màng chịu nhiệt Kapton (PI / PEI)",
        "Ống cuộn âm (voice-coil bobbin) & màng loa chịu nhiệt cao",
    ),
    "polyurethane": (
        "Nhựa dẻo PU / Gân loa TPU / Keo PU",
        "Gân nhún loa đàn hồi, keo dán hoặc lớp phủ chống rung",
    ),
    "epoxy_phenolic": (
        "Keo Epoxy / Nhựa Phenolic đóng rắn",
        "Keo chịu nhiệt dán cuộn âm, màng nhện (damper) tẩm nhựa",
    ),
    "fluoropolymer": (
        "Nhựa Teflon (PTFE)",
        "Lớp chống dính, vòng đệm chịu nhiệt & hóa chất",
    ),
    "silicone_pdms": (
        "Dầu / Mỡ Silicone (PDMS)",
        "Chất tách khuôn, keo RTV hoặc mỹ phẩm (nguy cơ cao gây bong keo)",
    ),
    "carbonate_caco3": (
        "Bột đá vôi / Đá phấn (CaCO₃)",
        "Chất độn vô cơ tăng cứng, hạ giá thành nhựa/cao su/keo",
    ),
    "silicate_mineral": (
        "Bột khoáng Silicat (Mica / Bột tan Talc / Kaolin / Sợi thủy tinh)",
        "Chất độn chịu nhiệt, chống cong vênh khung nhựa hoặc tráng giấy",
    ),
    "alumina_hydroxide": (
        "Bột chống cháy không halogen ATH (Al(OH)₃)",
        "Phụ gia chống cháy an toàn trong keo và nhựa kỹ thuật",
    ),
    "pvc_vinyl": (
        "Nhựa PVC (Polyvinyl Chloride)",
        "Vỏ dây điện, gioăng/ống nhựa dẻo (thường đi kèm chất hóa dẻo)",
    ),
    "phthalate_plasticizer": (
        "Chất hóa dẻo Phthalate (DOP / DEHP / DBP / BBP)",
        "Phụ gia làm mềm nhựa PVC/cao su, dễ thôi nhiễm tạo màng dầu bề mặt",
    ),
}

_KEYWORD_NOMENCLATURE: list[tuple[str, str, str]] = [
    (r"\bpolyolefin\b|\bparaffin\b|\bsebum\b|\bmineral oil\b|\bwax\b", "Nhựa Polyolefin / Sáp Paraffin / Mỡ khoáng / Bã nhờn", "Nhựa PP/PE, lớp sáp nổi bề mặt keo SGA (WAX+) hoặc dầu mỡ khoáng"),
    (r"\bpolypropylene\b|\bpp\b", "Nhựa PP (Polypropylene)", "Khung nhựa ép phun, màng loa hoặc nhựa tái chế (Rec PP)"),
    (r"\bpolyethylene\b|\bpe\b", "Nhựa PE / Túi PE (Polyethylene)", "Túi nilon đóng gói, màng bọc hoặc sáp polyolefin"),
    (r"\bmabs\b", "Nhựa trong chịu va đập MABS (PMMA + ABS)", "Nhựa vỏ lai trong suốt tăng độ dai"),
    (r"\babs\b", "Nhựa vỏ ABS chịu va đập", "Vỏ thiết bị, khung nhựa ép phun"),
    (r"\bpolystyrene\b|\bps\b|\bhips\b", "Nhựa cứng Polystyrene (PS / HIPS)", "Nhựa vỏ cứng hoặc cấu tử styrene trong copolymer"),
    (r"\bpolycarbonate\b|\bpc\b", "Nhựa kỹ thuật Polycarbonate (PC)", "Vỏ/khung chịu lực cao, cách điện"),
    (r"\bpbt\b", "Nhựa kỹ thuật PBT (Polyester)", "Khung chịu nhiệt, đầu nối điện tử"),
    (r"\bpet\b|\bpolyester\b", "Màng loa PET / Polyester thơm", "Màng rung loa (diaphragm), băng keo phim"),
    (r"\buncured\b|\bmonomer\b", "Keo Acrylic (SGA) CHƯA đóng rắn", "Còn dư monomer lỏng chưa polyme hóa hết — nguy cơ mất lực dán"),
    (r"\bpmma\b|\bacrylic\b|\bmethacrylate\b|\bsga\b", "Nhựa Mica (PMMA) / Keo Acrylic 2 thành phần (SGA)", "Keo kết cấu dán nam châm/mạch từ hoặc nhựa trong suốt"),
    (r"\bkapton\b|\bupilex\b|\bpolyimide\b|\bpei\b", "Màng chịu nhiệt Kapton / Upilex (Polyimide)", "Ống cuộn âm (voice coil bobbin) chịu nhiệt > 250°C"),
    (r"\bpeek\b", "Nhựa siêu chịu nhiệt PEEK", "Màng loa cao cấp, linh kiện chịu nhiệt & cơ tính cực cao"),
    (r"\blcp\b", "Nhựa tinh thể lỏng LCP", "Khung micro/loa siêu mỏng độ cứng cao"),
    (r"\bpps\b", "Nhựa kỹ thuật PPS", "Linh kiện chịu nhiệt & kháng hóa chất"),
    (r"\bpolyamide\b|\bnylon\b|\bpa6\b|\bpa12\b", "Nhựa Nylon (PA6 / PA66 / PA12)", "Chi tiết chịu mài mòn, sợi kỹ thuật"),
    (r"\btpu\b|\bpolyurethane\b", "Nhựa dẻo PU / Gân loa TPU", "Gân nhún loa, keo polyurethane"),
    (r"\bepoxy\b|\bphenolic\b", "Keo Epoxy / Nhựa Phenolic", "Keo dán kết cấu chịu nhiệt, tẩm màng nhện loa"),
    (r"\bptfe\b|\bteflon\b|\bperfluor", "Nhựa Teflon (PTFE)", "Lớp chống dính, cách nhiệt, vòng đệm"),
    (r"\bsilicone\b|\bpdms\b|\bsiloxane\b", "Dầu / Mỡ Silicone (PDMS)", "Chất tách khuôn, keo silicone hoặc mỹ phẩm (dễ gây bong keo)"),
    (r"\bkaolin\b", "Đất sét trắng Kaolin", "Khoáng độn tráng giấy ảnh / cao su"),
    (r"\btalc\b", "Bột tan (Talc)", "Chất độn chống dính khuôn, tăng độ cứng nhựa/cao su"),
    (r"\bquartz\b", "Thạch anh tinh thể (α-SiO₂)", "Cát thạch anh / bột độn siêu cứng chịu mài mòn"),
    (r"\bmica\b", "Bột khoáng Mica", "Chất độn tăng độ cứng & ổn định kích thước cho nhựa PP"),
    (r"\bsilica\b|\bsio2\b", "Bột Silica (SiO₂) / Sợi thủy tinh", "Chất độn gia cường hoặc hạt chống ẩm"),
    (r"\bsilicate\b", "Bột khoáng Silicat (Mica / Talc / Thủy tinh)", "Chất độn khoáng vô cơ chịu nhiệt"),
    (r"\bbarite\b|\bbaso4\b|\bbarium sulfate\b", "Bột khoáng Bari Sunfat (BaSO₄ / Barite)", "Bột độn tỷ trọng cao, cách âm / cản tia X trong nhựa và sơn"),
    (r"\bgypsum\b|\bcaso4\b|\bcalcium sulfate\b|\bsulfate\b", "Khoáng Sunfat Vô cơ (Thạch cao CaSO₄·2H₂O / BaSO₄)", "Bột khoáng vô cơ, thạch cao xây dựng hoặc chất độn công nghiệp"),
    (r"\bapatite\b|\bhydroxyapatite\b|\bphosphate\b|\bca3\(po4\)2\b", "Khoáng Phốt-phát Vô cơ (Ca₃(PO₄)₂ / Hydroxyapatite)", "Chất độn vô cơ, tro khoáng hoặc phụ gia chống vón"),
    (r"\bbicarbonate\b|\bnahco3\b", "Muối Bicacbonat Vô cơ (NaHCO₃ / Baking Soda)", "Cặn muối kiềm tẩy rửa, trung hòa flux hoặc chất tạo xốp"),
    (r"\bnitrate\b|\bnano3\b|\bkno3\b", "Muối Nitrat Vô cơ (NaNO₃ / KNO₃)", "Tạp chất ion vô cơ, cặn muối ăn mòn hoặc hóa chất xử lý bề mặt"),
    (r"\bdolomite\b|\bcamg\(co3\)2\b", "Khoáng Đô-lô-mít (CaMg(CO₃)₂)", "Bột khoáng cacbonat kép canxi–magiê dùng làm chất độn vô cơ"),
    (r"\bhydromagnesite\b|\baragonite\b|\bbasic magnesium carbonate\b", "Cacbonat Magiê Kiềm / Hydromagnesite / Aragonite", "Phụ gia chống cháy không halogen hoặc đa hình khoáng Cacbonat"),
    (r"\bcaco3\b|\bcalcium carbonate\b|\bcarbonate\b|\bcalcite\b", "Bột đá vôi / Đá phấn (CaCO₃)", "Chất độn vô cơ phổ biến trong nhựa, cao su, giấy"),
    (r"\bmg\(oh\)2\b|\bbrucite\b|\bmagnesium hydroxide\b", "Bột chống cháy Magiê Hydroxit (Mg(OH)₂ / Brucite)", "Phụ gia chống cháy không halogen chịu nhiệt cao trong nhựa kỹ thuật"),
    (r"\bal\(oh\)3\b|\baluminum hydroxide\b|\bmetal hydroxide\b", "Bột chống cháy không halogen ATH (Al(OH)₃)", "Phụ gia chống cháy vô cơ trong keo và nhựa"),
    (r"\biron oxide\b|\bhematite\b|\bferrite\b|\bfe2o3\b|\bfe3o4\b", "Oxit Sắt / Bụi Nam châm Ferrite (Fe₂O₃ / Fe₃O₄)", "Bụi nam châm Ferrite, gỉ sắt từ mạch từ loa hoặc bột màu oxit sắt"),
    (r"\btitanium dioxide\b|\btio2\b|\brutile\b|\banatase\b", "Bột trắng Titan Đioxit (TiO₂)", "Bột màu trắng / phụ gia chống tia UV trong nhựa, sơn và giấy"),
    (r"\binorganic salt\b|\bnon-organic backbone\b", "Muối / Khoáng chất / Oxit Vô cơ (Không có khung Polymer hữu cơ)", "Vật liệu vô cơ — kiểm tra kết quả Bản thể học Vô cơ Stage 5 hoặc SEM-EDS/XRF"),
    (r"\bpvc\b|\bpvac\b", "Nhựa PVC / Keo PVAc", "Nhựa chứa Clo (vỏ dây, ống mềm) hoặc keo sữa gỗ PVAc"),
    (r"\bdop\b|\bdehp\b|\bdbp\b|\bbbp\b|\bphthalate\b", "Chất hóa dẻo Phthalate (DOP/DEHP)", "Phụ gia làm mềm nhựa PVC, dễ thôi nhiễm bề mặt"),
    (r"\bmetallic fatty-acid salt\b|\bstearate\b|\bsoap\b", "Xà phòng kim loại / Gỉ muối axit béo", "Thường sinh ra do dầu mỡ ăn mòn dây đồng cuộn âm hoặc phụ gia tách khuôn"),
    (r"\brosin\b|\bflux\b", "Nhựa thông hàn mạch (Rosin Flux)", "Tàn dư nhựa thông sau công đoạn hàn thiếc chân loa"),
    (r"\bfatty carboxylic acid\b|\bstearic acid\b", "Axit béo mạch dài (Axit Stearic)", "Phụ gia bôi trơn khuôn, sáp hoặc sản phẩm phân hủy dầu mỡ"),
    (r"\btriglyceride\b|\bvegetable\b|\bbiological oil\b|\blipid\b", "Dầu thực vật / Mỡ động vật / Dầu ăn", "Dị vật dầu mỡ thực phẩm hoặc bã nhờn từ tay công nhân"),
    (r"\bcellulose\b|\bstarch\b|\bpolysaccharide\b|\bpaper\b|\bcotton\b", "Bụi giấy / Sợi bông tăm / Màng giấy loa / Tinh bột", "Dị vật từ giấy lau, thùng carton, bông tăm hoặc thực phẩm"),
    (r"\baqueous\b|\bmoisture\b|\bwater\b", "Nước / Hơi ẩm / Dung dịch gốc nước", "Nhiễm ẩm, mồ hôi nước, kem gốc nước hoặc dung dịch thực phẩm"),
    (r"\bprotein\b|\bbiological\b|\bamide polymer\b", "Tế bào da chết / Tóc / Gàu / Nấm mốc (hoặc Nhựa Nylon)", "Dị vật sinh học từ người vận hành/kho ẩm hoặc polymer nhóm Amide"),
    (r"\boxidized\b|\boxidation\b", "Dầu mỡ / Nhựa bị Oxy hóa (Lão hóa nhiệt)", "Dấu hiệu dầu bôi trơn hoặc nhựa đã xuống cấp do nhiệt/UV"),
    (r"\bfar-ir\b|\bmetal oxide\b|\bal2o3\b|\btio2\b|\bmgo\b", "Bột Oxit kim loại vô cơ (Al₂O₃ / TiO₂ / Fe₂O₃ / MgO)", "Phụ gia bột trắng (TiO₂), bụi nam châm Ferrite (Fe₂O₃) hoặc gốm mài (Al₂O₃)"),
]

_DISPOSITION_VI: dict[str, str] = {
    "EXPLAINED": "Đã giải thích sạch (Không có đỉnh dư bất thường)",
    "AQUEOUS_MOISTURE": "Nhiễm nước / Hơi ẩm / Dung dịch gốc nước",
    "BIOLOGICAL_PROTEIN_LIPID": "Dị vật sinh học (Da chết / Tóc / Mồ hôi dầu / Nấm mốc / Thực phẩm)",
    "CELLULOSE_POLYSACCHARIDE": "Dị vật sợi giấy / Bông tăm / Màng giấy / Tinh bột",
    "OXIDATION_CARBONYL": "Dấu hiệu oxy hóa / Tạp chất chứa nhóm Carbonyl (Keo/Dầu/Acid lạ)",
    "UNKNOWN_CONTAMINANT": "Dị vật lạ ngoài tập chuẩn (Cần đối chiếu bảng Tiên đề & Toàn phổ)",
}


def resolve_plain_label(name: str, slot_id: str = "") -> dict[str, str]:
    """Return user-friendly Vietnamese industrial name and shop-floor context for any chemical label."""
    text = f"{name or ''}".lower()
    for pat, vi_name, role in _KEYWORD_NOMENCLATURE:
        if re.search(pat, text):
            return {"vi_name": vi_name, "role_hint": role}
    sid = (slot_id or "").strip().lower()
    if sid in _SLOT_NOMENCLATURE:
        vi_name, role = _SLOT_NOMENCLATURE[sid]
        return {"vi_name": vi_name, "role_hint": role}
    return {
        "vi_name": name or "Hỗn hợp / Vật liệu công nghiệp đa chức",
        "role_hint": "Đối chiếu phổ chuẩn nội bộ nhà máy hoặc bảng tiên đề quang phổ",
    }


def resolve_disposition_vi(disposition: str) -> str:
    """Return plain Vietnamese description of a Stage 4 residual triage disposition."""
    return _DISPOSITION_VI.get(disposition, disposition)
