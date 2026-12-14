"""First-Principles Declarative Vibrational Spectroscopy Ontology (Zero-Library Physics).

Packages textbook infrared group-frequency physics (mandatory band constellations,
supporting diagnostic bands, pure-species contradiction bands, and sibling
discriminators with experimental resolution prescriptions) into a machine-executable
knowledge representation independent of any commercial or proprietary library.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class BandSpec:
    """One vibrational band specification in cm^-1."""

    lo: float
    hi: float
    min_rel_h: float
    weight: float
    assignment_en: str
    assignment_vi: str
    max_fwhm: float | None = None
    min_fwhm: float | None = None
    is_sharp: bool = False


@dataclass(frozen=True)
class SiblingDiscriminator:
    """Explicit physical rule distinguishing two closely related spectroscopic species."""

    competitor_id: str
    discriminator_en: str
    discriminator_vi: str
    key_band_lo: float
    key_band_hi: float
    next_experiment_vi: str
    next_experiment_en: str


@dataclass(frozen=True)
class SpeciesArchetype:
    """Declarative vibrational physics definition for a chemical species/family."""

    species_id: str
    family_id: str
    subclass_id: str
    name_en: str
    name_vi: str
    family_en: str
    family_vi: str
    subclass_en: str
    subclass_vi: str
    linked_basis_slots: tuple[str, ...]
    mandatory_bands: tuple[BandSpec, ...]
    supporting_bands: tuple[BandSpec, ...] = ()
    forbidden_if_pure: tuple[BandSpec, ...] = ()
    siblings: tuple[SiblingDiscriminator, ...] = ()
    notes_vi: str = ""


def build_spectroscopic_ontology() -> list[SpeciesArchetype]:
    """Return the universal first-principles IR vibrational ontology (34 industrial & OOD archetypes)."""
    return [
        # --- 1. POLYCARBONATE ---
        SpeciesArchetype(
            species_id="polycarbonate_bpa",
            family_id="polycarbonate",
            subclass_id="aromatic_carbonate_ester",
            name_en="Bisphenol-A Polycarbonate (PC)",
            name_vi="Nhựa Polycarbonate (PC — Bisphenol-A)",
            family_en="Polycarbonate (PC)",
            family_vi="Họ Polycarbonate (PC)",
            subclass_en="Aromatic Carbonate / High-C=O Ester Polymer",
            subclass_vi="Polymer Carbonate / Ester Thơm C=O tần số cao",
            linked_basis_slots=("polycarbonate",),
            mandatory_bands=(
                BandSpec(1764, 1784, 0.22, 3.0, "Carbonate C=O stretch (~1774 cm^-1)", "Dao động C=O nhóm Carbonate (~1774 cm⁻¹)"),
                BandSpec(1496, 1514, 0.18, 2.0, "Para-phenylene ring stretch (~1504 cm^-1)", "Vòng thơm para-phenylene (~1504 cm⁻¹)"),
                BandSpec(1152, 1245, 0.45, 2.5, "Triplet O-C-O carbonate stretch (1226/1192/1162 cm^-1)", "Bộ ba O–C–O đặc trưng Carbonate (1226/1192/1162 cm⁻¹)"),
                BandSpec(820, 842, 0.10, 1.5, "Para-disubstituted aryl C-H wag (~830 cm^-1)", "Biến dạng vòng thơm thế para (~830 cm⁻¹)"),
            ),
            supporting_bands=(
                BandSpec(1006, 1024, 0.12, 1.2, "Aromatic ring breathing (~1014 cm^-1)", "Đỉnh vòng thơm (~1014 cm⁻¹)"),
                BandSpec(1070, 1090, 0.08, 0.8, "C-O-C skeletal (~1080 cm^-1)", "Liên kết khung C–O–C (~1080 cm⁻¹)"),
                BandSpec(1182, 1204, 0.40, 1.5, "Central O-C-O band (~1192 cm^-1)", "Đỉnh trung tâm O–C–O (~1192 cm⁻¹)"),
                BandSpec(1214, 1240, 0.40, 1.5, "Upper O-C-O band (~1226 cm^-1)", "Đỉnh trên O–C–O (~1226 cm⁻¹)"),
                BandSpec(1278, 1300, 0.10, 0.6, "Aryl-C / carbonate shoulder (~1290 cm^-1)", "Vai khung BPA-PC (~1290 cm⁻¹)"),
                BandSpec(1354, 1374, 0.08, 0.6, "Gem-dimethyl C(CH3)2 sym bend (~1364 cm^-1)", "Biến dạng C(CH₃)₂ (~1364 cm⁻¹)"),
                BandSpec(1398, 1418, 0.08, 0.6, "Aromatic ring mode (~1408 cm^-1)", "Dao động vòng thơm (~1408 cm⁻¹)"),
                BandSpec(878, 898, 0.08, 0.6, "Carbonate/CH skeletal (~888 cm^-1)", "Khung Carbonate (~888 cm⁻¹)"),
                BandSpec(758, 778, 0.08, 0.6, "Carbonate O-C-O bend (~768 cm^-1)", "Biến dạng O–C–O (~768 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(3220, 3520, 0.28, 1.8, "Strong O-H/N-H absent in dry PC", "Đỉnh O–H / N–H mạnh bất thường với PC thuần"),
                BandSpec(1525, 1565, 0.22, 1.8, "Amide II absent in PC", "Đỉnh Amide II không có ở PC thuần"),
                BandSpec(1348, 1388, 0.35, 2.8, "Strong imide C-N-C (~1356-1378 cm^-1) indicates Polyimide/PEI rather than Polycarbonate", "Đỉnh C–N–C Imide mạnh (1356–1378 cm⁻¹) chỉ thị Polyimide/PEI chứ không phải PC"),
            ),
            siblings=(
                SiblingDiscriminator(
                    "polyimide_pi_pei",
                    "PC lacks strong imide sym-C=O (1722 cm^-1) & C-N (1356-1380 cm^-1)",
                    "PC không có cặp đôi Imide 1722 cm⁻¹ mạnh + C–N 1356–1380 cm⁻¹",
                    1350, 1385,
                    "Kiểm tra cặp đỉnh 1722 + 1375 cm⁻¹ để tách PC khỏi Polyimide/PEI.",
                    "Check 1722 + 1375 cm^-1 doublet to separate PC from Polyimide/PEI.",
                ),
                SiblingDiscriminator(
                    "polyester_aromatic",
                    "PC C=O sits at 1772-1778 cm^-1 vs PET/PBT at 1715-1735 cm^-1",
                    "C=O của PC nằm ở 1772–1778 cm⁻¹ cao hơn hẳn Polyester PET/PBT (1715–1735 cm⁻¹)",
                    1764, 1784,
                    "Nếu có cả đỉnh 1776 và 1724 cm⁻¹, đây là hợp kim PC/PBT hoặc PC/PET.",
                    "Co-presence of 1776 and 1724 cm^-1 indicates a PC/PBT or PC/PET alloy.",
                ),
            ),
        ),
        # --- 2. POLYIMIDE / POLYETHERIMIDE ---
        SpeciesArchetype(
            species_id="polyimide_pi_pei",
            family_id="polyimide",
            subclass_id="aromatic_imide_polymer",
            name_en="Polyimide / Polyetherimide (PI / PEI / Kapton)",
            name_vi="Nhựa chịu nhiệt Polyimide / Polyetherimide (PI / PEI)",
            family_en="Polyimide (PI/PEI)",
            family_vi="Họ Polyimide (PI/PEI)",
            subclass_en="Aromatic Imide High-Temperature Polymer",
            subclass_vi="Polymer Imide Thơm chịu nhiệt cao",
            linked_basis_slots=("polyimide",),
            mandatory_bands=(
                BandSpec(1712, 1732, 0.45, 3.0, "Imide symmetric C=O stretch (~1722 cm^-1)", "Dao động đối xứng C=O vòng Imide (~1722 cm⁻¹)"),
                BandSpec(1766, 1788, 0.12, 2.5, "Imide asymmetric C=O stretch (~1776 cm^-1)", "Dao động bất đối xứng C=O vòng Imide (~1776 cm⁻¹)"),
                BandSpec(1348, 1388, 0.35, 3.0, "Imide C-N-C axial stretch (~1356-1378 cm^-1)", "Liên kết C–N–C đặc trưng vòng Imide (1356–1378 cm⁻¹)"),
                BandSpec(1224, 1260, 0.30, 1.8, "Diarylether C-O-C stretch (~1240 cm^-1)", "Cầu ether thơm C–O–C (~1240 cm⁻¹)"),
            ),
            supporting_bands=(
                BandSpec(1472, 1516, 0.30, 1.5, "Aromatic ring stretch (~1478-1502 cm^-1)", "Vòng thơm (~1478–1502 cm⁻¹)"),
                BandSpec(1586, 1626, 0.14, 1.0, "Aromatic ring C=C (~1598-1618 cm^-1)", "Vòng thơm C=C (~1598–1618 cm⁻¹)"),
                BandSpec(1408, 1432, 0.12, 0.6, "Aromatic skeletal mode (~1420 cm^-1)", "Khung vòng thơm (~1420 cm⁻¹)"),
                BandSpec(1276, 1304, 0.14, 0.8, "Imide/aryl-ether C-N/C-O (~1290 cm^-1)", "C–N / ether thơm (~1290 cm⁻¹)"),
                BandSpec(1162, 1182, 0.12, 0.8, "Aromatic C-H in-plane (~1170 cm^-1)", "C–H thơm (~1170 cm⁻¹)"),
                BandSpec(1070, 1128, 0.14, 1.0, "Imide/ether ring deformation (~1076-1118 cm^-1)", "Biến dạng vòng Imide/ether (1076–1118 cm⁻¹)"),
                BandSpec(1004, 1024, 0.10, 0.6, "Para-aryl breathing (~1014 cm^-1)", "Vòng thơm para (~1014 cm⁻¹)"),
                BandSpec(874, 894, 0.10, 0.6, "1,2,4-trisubstituted imide ring (~882 cm^-1)", "Vòng imide thế 1,2,4 (~882 cm⁻¹)"),
                BandSpec(816, 858, 0.14, 1.0, "Para-aryl C-H out-of-plane (~822-848 cm^-1)", "C–H thơm ngoài mặt phẳng (822–848 cm⁻¹)"),
                BandSpec(686, 752, 0.12, 1.0, "Imide ring deformation (~692-745 cm^-1)", "Biến dạng vòng Imide (~725–745 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(2840, 2945, 0.55, 1.5, "Dominant aliphatic CH2 chain unexpected in pure aromatic PI", "Mạch CH₂ béo quá mạnh bất thường với PI thơm thuần"),
            ),
            siblings=(
                SiblingDiscriminator(
                    "polyester_aromatic",
                    "PI/PEI exhibits coupled 1776 + 1722 cm^-1 C=O doublet AND strong 1356-1378 cm^-1 C-N",
                    "PI/PEI có cặp đôi C=O 1776 + 1722 cm⁻¹ và đỉnh C–N rất mạnh ở 1356–1378 cm⁻¹",
                    1348, 1388,
                    "Xác nhận đỉnh đôi 1776/1722 và đỉnh 1356–1378 cm⁻¹ để tách PI/PEI khỏi PET/PBT.",
                    "Confirm 1776/1722 doublet and 1356-1378 cm^-1 C-N to separate PI/PEI from PET/PBT.",
                ),
            ),
        ),
        # --- 3. AROMATIC POLYESTER (PET / PBT / PEN / PAR) ---
        SpeciesArchetype(
            species_id="polyester_aromatic",
            family_id="polyester",
            subclass_id="aromatic_ester_polymer",
            name_en="Aromatic Polyester (PET / PBT / PEN / TPEE)",
            name_vi="Nhựa Polyester Thơm (PET / PBT / PEN / TPEE)",
            family_en="Polyester (PET/PBT/PEN/LCP)",
            family_vi="Họ Polyester Thơm (PET/PBT/PEN/LCP)",
            subclass_en="Conjugated Aromatic Ester Polymer",
            subclass_vi="Polymer Ester Thơm liên hợp",
            linked_basis_slots=("polyester",),
            mandatory_bands=(
                BandSpec(1708, 1746, 0.40, 3.0, "Conjugated aromatic ester C=O (~1716-1740 cm^-1)", "C=O Ester thơm liên hợp (~1716–1740 cm⁻¹)"),
                BandSpec(1230, 1285, 0.40, 2.5, "Terephthalate/aryl C(=O)-O stretch (~1244-1272 cm^-1)", "Liên kết C(=O)–O của Ester thơm (1244–1272 cm⁻¹)"),
                BandSpec(1065, 1135, 0.25, 2.0, "Ester O-C stretch (~1092-1125 cm^-1)", "Liên kết O–C của Ester (1092–1125 cm⁻¹)"),
                BandSpec(1008, 1028, 0.14, 2.4, "Para-phenylene aromatic ring in-plane (~1018 cm^-1)", "Vòng thơm para-phenylene đặc trưng Polyester thơm (~1018 cm⁻¹)"),
                BandSpec(718, 772, 0.14, 1.8, "Aromatic ring out-of-plane C-H (~724-766 cm^-1)", "Vòng thơm ngoài mặt phẳng (724–766 cm⁻¹)"),
            ),
            supporting_bands=(
                BandSpec(1402, 1418, 0.12, 1.5, "Aromatic skeletal ring (~1408 cm^-1)", "Khung vòng thơm (~1408 cm⁻¹)"),
                BandSpec(1332, 1348, 0.10, 0.8, "Trans-glycol CH2 wag (~1340 cm^-1, PET)", "Đỉnh kết tinh trans-glycol (~1340 cm⁻¹)"),
                BandSpec(1360, 1382, 0.08, 0.6, "Glycol CH2/CH3 bend (~1370 cm^-1)", "Biến dạng mạch glycol (~1370 cm⁻¹)"),
                BandSpec(1158, 1182, 0.10, 0.7, "Terephthalate/ether-ester C-O (~1170 cm^-1)", "Liên kết C–O ester/TPEE (~1170 cm⁻¹)"),
                BandSpec(950, 974, 0.08, 0.6, "Glycol skeletal stretch (~960 cm^-1)", "Khung mạch glycol (~960 cm⁻¹)"),
                BandSpec(865, 882, 0.08, 0.7, "Aromatic C-H (~872 cm^-1)", "C–H thơm (~872 cm⁻¹)"),
                BandSpec(490, 522, 0.08, 0.6, "Far-IR aromatic ester ring bend (~504 cm^-1)", "Biến dạng vòng Ester thơm vùng xa (~504 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(1522, 1562, 0.25, 2.0, "Amide II absent in pure polyester", "Đỉnh Amide II không thuộc Polyester thuần"),
                BandSpec(1766, 1788, 0.25, 1.6, "Strong 1776 cm^-1 carbonate/imide C=O absent in pure PET/PBT", "Đỉnh 1776 cm⁻¹ mạnh gợi ý PC hoặc Imide"),
            ),
            siblings=(
                SiblingDiscriminator(
                    "acrylic_methacrylate",
                    "Aromatic polyester has strong 1245 + 1100 cm^-1 C-O doublet AND aromatic 725-766 / 1018 / 1408 cm^-1",
                    "Polyester thơm có cặp C–O 1245 + 1100 cm⁻¹ và đỉnh vòng thơm 725–766 / 1018 / 1408 cm⁻¹ (Acrylic không có)",
                    718, 772,
                    "Để tách cụ thể PET vs PBT vs PEN: kiểm tra 1340 cm⁻¹ (PET), 917 cm⁻¹ (PBT), 766 cm⁻¹ (PEN) hoặc đo DSC điểm nóng chảy.",
                    "To distinguish PET vs PBT vs PEN, check 1340 (PET), 917 (PBT), 766 (PEN) cm^-1 or run DSC melting point.",
                ),
                SiblingDiscriminator(
                    "lcp_aromatic_polyester",
                    "LCP shows dominant aryl-ester 1154-1202 cm^-1 doublet + strong 1504 & 1600 cm^-1 rings without aliphatic glycol CH2",
                    "LCP có cặp đỉnh aryl-ester rất mạnh ở 1154–1202 cm⁻¹ cùng vòng thơm 1504 & 1600 cm⁻¹, hầu như không có CH₂ béo",
                    1148, 1208,
                    "Xác nhận tỷ lệ cặp 1158/1198 và 1504/1600 cm⁻¹ hoặc điểm chảy DSC > 280°C để tách LCP khỏi PET/PBT.",
                    "Check 1158/1198 + 1504/1600 cm^-1 doublet or DSC melting > 280C to separate LCP from PET/PBT.",
                ),
            ),
        ),
        # --- 4. ACRYLIC / METHACRYLATE (PMMA / SGA / ACRYLATE ADHESIVE) ---
        SpeciesArchetype(
            species_id="acrylic_methacrylate",
            family_id="acrylic",
            subclass_id="aliphatic_ester_acrylate",
            name_en="Acrylic / Methacrylate Polymer or Adhesive (PMMA / SGA)",
            name_vi="Nhựa / Keo Acrylic–Methacrylate (PMMA / SGA)",
            family_en="Acrylic / Methacrylate (PMMA/SGA)",
            family_vi="Họ Acrylic / Methacrylate (PMMA / SGA)",
            subclass_en="Aliphatic / Conjugated Methacrylate Ester",
            subclass_vi="Ester Acrylic / Methacrylate",
            linked_basis_slots=("acrylic",),
            mandatory_bands=(
                BandSpec(1712, 1742, 0.42, 3.0, "Acrylate/methacrylate ester C=O (~1720-1734 cm^-1)", "C=O nhóm Ester Acrylic/Methacrylate (1720–1734 cm⁻¹)"),
                BandSpec(1135, 1205, 0.30, 2.5, "Ester C-O-C asymmetric stretch (~1146-1190 cm^-1)", "Liên kết C–O–C đặc trưng Acrylic (1146–1190 cm⁻¹)"),
                BandSpec(2910, 2975, 0.14, 1.5, "Aliphatic C-H stretch (2920-2960 cm^-1)", "Mạch béo C–H (2920–2960 cm⁻¹)"),
                BandSpec(1435, 1468, 0.12, 1.2, "CH3/CH2 bending (~1448 cm^-1)", "Biến dạng CH₃/CH₂ (~1448 cm⁻¹)"),
            ),
            supporting_bands=(
                BandSpec(1230, 1332, 0.16, 1.4, "C-C(=O)-O / methacrylate ester (~1240-1322 cm^-1)", "Dao động C–C(=O)–O Acrylic (1240–1322 cm⁻¹)"),
                BandSpec(1370, 1394, 0.10, 0.8, "Alpha-CH3 symmetric bend (~1380 cm^-1)", "Biến dạng đối xứng α-CH₃ (~1380 cm⁻¹)"),
                BandSpec(1062, 1094, 0.10, 0.6, "Alkyl/hydroxy-methacrylate C-O (~1078 cm^-1)", "Liên kết C–O của methacrylate/HEMA (~1078 cm⁻¹)"),
                BandSpec(1018, 1042, 0.08, 0.5, "Ester/alkyl C-O (~1028 cm^-1)", "C–O mạch nhánh (~1028 cm⁻¹)"),
                BandSpec(934, 960, 0.08, 0.6, "Methacrylate C-C skeletal (~946 cm^-1)", "Khung C–C Methacrylate (~946 cm⁻¹)"),
                BandSpec(1630, 1646, 0.08, 1.2, "Uncured methacrylate C=C (~1638 cm^-1)", "Liên kết đôi C=C monome chưa đóng rắn (~1638 cm⁻¹)"),
                BandSpec(898, 922, 0.08, 0.8, "Uncured methacrylate =CH2 wag (~910 cm^-1)", "Dao động =CH₂ monome chưa đóng rắn (~910 cm⁻¹)"),
                BandSpec(806, 824, 0.08, 1.0, "Methacrylate =CH2 twist (~814 cm^-1)", "Dao động =CH₂ monome (~814 cm⁻¹)"),
                BandSpec(975, 1002, 0.08, 0.8, "O-CH3 / skeletal (~988 cm^-1)", "Khung O–CH₃ (~988 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(1522, 1560, 0.25, 2.0, "Strong Amide II suggests Polyurethane/Polyamide instead of pure acrylic", "Đỉnh Amide II mạnh gợi ý PU/Polyamide thay vì Acrylic thuần"),
                BandSpec(1496, 1516, 0.38, 1.8, "Strong para-aryl 1504 cm^-1 suggests aromatic PC/Epoxy/PI rather than pure acrylic", "Vòng thơm 1504 cm⁻¹ mạnh bất thường với Acrylic thuần"),
                BandSpec(736, 752, 0.12, 2.2, "Ortho-disubstituted aromatic 744 cm^-1 indicates Ortho-Phthalate plasticizer rather than pure aliphatic acrylic", "Đỉnh vòng thơm ortho 744 cm⁻¹ chỉ thị chất hóa dẻo Phthalate chứ không phải Acrylic béo thuần"),
                BandSpec(1116, 1134, 0.16, 2.2, "Sharp 1122 cm^-1 ester doublet indicates phthalate/ester plasticizer rather than pure acrylic", "Đỉnh nhọn 1122 cm⁻¹ chỉ thị chất hóa dẻo Phthalate/Ester hơn là Acrylic thuần", max_fwhm=22.0, is_sharp=True),
                BandSpec(1630, 1646, 0.26, 1.6, "Strong vinyl C=C (~1638 cm^-1) indicates uncured UV acrylate oligomer rather than fully cured PMMA", "Đỉnh nối đôi vinyl C=C mạnh (~1638 cm⁻¹) chỉ thị keo UV Acrylate chưa đóng rắn hơn là PMMA đóng rắn hoàn toàn"),
            ),
            siblings=(
                SiblingDiscriminator(
                    "polyurethane_pu",
                    "Acrylic lacks Amide II (~1530 cm^-1) and N-H stretch (~3325 cm^-1)",
                    "Acrylic không có đỉnh Amide II (~1530 cm⁻¹) và N–H (~3325 cm⁻¹) như Polyurethane",
                    1520, 1555,
                    "Kiểm tra cặp 3325 + 1530 cm⁻¹ để phân biệt Keo Acrylic với Keo PU.",
                    "Inspect 3325 + 1530 cm^-1 to separate Acrylic from Polyurethane adhesive.",
                ),
                SiblingDiscriminator(
                    "pvac_eva",
                    "PVAc/EVA shows sharp dominant 1238 cm^-1 acetate C-O + 1020 cm^-1 vs Acrylic 1146-1190 cm^-1",
                    "PVAc/EVA có đỉnh acetate 1238 cm⁻¹ rất nhọn + 1020 cm⁻¹, trong khi Acrylic trội ở 1146–1190 cm⁻¹",
                    1140, 1185,
                    "So tỷ lệ cường độ 1150 / 1240 cm⁻¹ để phân biệt Acrylic với PVAc/EVA.",
                    "Compare 1150 / 1240 cm^-1 intensity ratio to separate Acrylic from PVAc/EVA.",
                ),
                SiblingDiscriminator(
                    "phthalate_plasticizer",
                    "Ortho-phthalate shows 1268-1284 + 1122 + sharp 1074 + 744 cm^-1 + 1580/1600 aromatic doublet absent in pure acrylic",
                    "Chất hóa dẻo Phthalate có bộ đỉnh thơm 1268–1284 + 1122 + 1074 nhọn + 744 và cặp 1580/1600 cm⁻¹ mà Acrylic thuần không có",
                    1064, 1084,
                    "Kiểm tra bộ 1074 + 1122 + 744 cm⁻¹ và đo DTGS xuống 400 cm⁻¹ để loại trừ PVC hóa dẻo đậm.",
                    "Verify 1074 + 1122 + 744 cm^-1 and run DTGS to 400 cm^-1 to rule out heavily plasticized PVC.",
                ),
            ),
        ),
        # --- 5. ALIPHATIC POLYESTER / PLA ---
        SpeciesArchetype(
            species_id="pla_aliphatic_polyester",
            family_id="polyester",
            subclass_id="aliphatic_ester_acrylate",
            name_en="Aliphatic Polyester / Polylactic Acid (PLA / PCL)",
            name_vi="Polyester Mạch béo / Nhựa PLA",
            family_en="Aliphatic Polyester (PLA/PCL)",
            family_vi="Họ Polyester Mạch béo (PLA/PCL)",
            subclass_en="Aliphatic Ester Polymer",
            subclass_vi="Polymer Ester Mạch béo",
            linked_basis_slots=("polyester", "acrylic"),
            mandatory_bands=(
                BandSpec(1744, 1764, 0.45, 3.0, "High-frequency aliphatic ester C=O (~1754 cm^-1)", "C=O Ester mạch béo tần số cao (~1754 cm⁻¹)"),
                BandSpec(1172, 1196, 0.35, 2.2, "C-O-C asymmetric stretch (~1182 cm^-1)", "Liên kết C–O–C (~1182 cm⁻¹)"),
                BandSpec(1078, 1102, 0.35, 2.2, "C-O-C symmetric stretch (~1088 cm^-1)", "Liên kết C–O–C đối xứng (~1088 cm⁻¹)"),
                BandSpec(1036, 1056, 0.20, 1.5, "C-CH3 / C-O stretch (~1044 cm^-1)", "Liên kết C–CH₃ (~1044 cm⁻¹)"),
            ),
            supporting_bands=(
                BandSpec(1446, 1464, 0.20, 1.2, "CH3 asymmetric bend (~1456 cm^-1)", "Biến dạng CH₃ (~1456 cm⁻¹)"),
                BandSpec(1356, 1390, 0.18, 1.2, "CH/CH3 symmetric bend (~1366-1382 cm^-1)", "Biến dạng CH/CH₃ (~1366 cm⁻¹)"),
                BandSpec(1120, 1140, 0.25, 1.2, "CH3 rocking (~1128 cm^-1)", "Lắc CH₃ (~1128 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(1495, 1515, 0.25, 1.8, "Aromatic ring 1504 cm^-1 absent in aliphatic PLA", "Vòng thơm 1504 cm⁻¹ không có ở PLA mạch béo"),
                BandSpec(1522, 1560, 0.22, 1.8, "Amide II absent in PLA", "Amide II không có ở PLA"),
            ),
        ),
        # --- 6. POLYVINYL ACETATE / EVA ---
        SpeciesArchetype(
            species_id="pvac_eva",
            family_id="pvac_eva",
            subclass_id="aliphatic_ester_acrylate",
            name_en="Polyvinyl Acetate / Ethylene-Vinyl Acetate (PVAc / EVA)",
            name_vi="Nhựa / Keo Polyvinyl Acetate hoặc EVA (PVAc / EVA)",
            family_en="Vinyl Acetate Copolymer (PVAc/EVA)",
            family_vi="Họ Vinyl Acetate (PVAc / EVA)",
            subclass_en="Aliphatic Acetate Ester Polymer",
            subclass_vi="Polymer Ester Acetate mạch béo",
            linked_basis_slots=("acrylic", "polyolefin"),
            mandatory_bands=(
                BandSpec(1730, 1748, 0.35, 3.0, "Acetate ester C=O (~1736 cm^-1)", "C=O Ester Acetate (~1736 cm⁻¹)"),
                BandSpec(1224, 1255, 0.35, 2.8, "Strong acetate C(=O)-O stretch (~1238 cm^-1)", "Đỉnh C–O Acetate rất mạnh (~1238 cm⁻¹)"),
                BandSpec(1012, 1035, 0.16, 1.8, "Acetate O-C-C stretch (~1022 cm^-1)", "Liên kết O–C–C (~1022 cm⁻¹)"),
                BandSpec(1364, 1384, 0.14, 1.5, "Acetate CH3 symmetric bend (~1372 cm^-1)", "Biến dạng CH₃ nhóm Acetate (~1372 cm⁻¹)"),
            ),
            supporting_bands=(
                BandSpec(2910, 2934, 0.18, 1.2, "CH2 stretch (stronger in EVA)", "Mạch CH₂ (mạnh hơn ở EVA)"),
                BandSpec(1112, 1136, 0.14, 1.0, "PVAc C-O / skeletal (~1124 cm^-1)", "Liên kết C–O của PVAc (~1124 cm⁻¹)"),
                BandSpec(936, 956, 0.12, 1.0, "PVAc C-C skeletal (~946 cm^-1)", "Khung C–C đặc trưng PVAc (~946 cm⁻¹)"),
                BandSpec(596, 616, 0.10, 0.8, "Acetate O-C=O bend (~604 cm^-1)", "Biến dạng O–C=O Acetate (~604 cm⁻¹)"),
                BandSpec(716, 728, 0.08, 0.8, "Polyethylene CH2 rock (~720 cm^-1 in EVA)", "Lắc mạch CH₂ 720 cm⁻¹ (nếu là EVA)"),
            ),
            forbidden_if_pure=(
                BandSpec(1498, 1515, 0.25, 1.8, "Aromatic ring 1504 cm^-1 absent in PVAc/EVA", "Vòng thơm 1504 cm⁻¹ không thuộc PVAc/EVA thuần"),
            ),
        ),
        # --- 7. POLYURETHANE (PU / TPU) ---
        SpeciesArchetype(
            species_id="polyurethane_pu",
            family_id="polyurethane",
            subclass_id="urethane_amide_polymer",
            name_en="Polyurethane / Thermoplastic Polyurethane (PU / TPU)",
            name_vi="Keo / Nhựa đàn hồi Polyurethane (PU / TPU)",
            family_en="Polyurethane (PU/TPU)",
            family_vi="Họ Polyurethane (PU / TPU)",
            subclass_en="Carbamate / Urethane Nitrogenous Polymer",
            subclass_vi="Polymer Urethane chứa Nitơ",
            linked_basis_slots=("polyurethane",),
            mandatory_bands=(
                BandSpec(1688, 1740, 0.35, 3.0, "Urethane C=O stretch (free ~1730 / H-bonded ~1700 cm^-1)", "C=O nhóm Urethane (tự do ~1730 / liên kết H ~1700 cm⁻¹)"),
                BandSpec(1518, 1554, 0.25, 3.0, "Urethane Amide II N-H bend / C-N (~1530 cm^-1)", "Amide II biến dạng N–H / C–N (~1530 cm⁻¹)"),
                BandSpec(1210, 1272, 0.25, 2.0, "Urethane C-N / C-O stretch (~1224-1260 cm^-1)", "Liên kết C–N / C–O của Urethane (~1224–1260 cm⁻¹)"),
                BandSpec(1060, 1185, 0.25, 1.8, "Polyether/polyester soft-segment C-O-C (~1076-1170 cm^-1)", "Đoạn mềm Polyether/Polyester C–O–C (1076–1170 cm⁻¹)"),
            ),
            supporting_bands=(
                BandSpec(3270, 3380, 0.12, 1.8, "Urethane N-H stretch (~3325 cm^-1)", "Dao động N–H của Urethane (~3325 cm⁻¹)"),
                BandSpec(1590, 1612, 0.10, 1.2, "Aromatic MDI/TDI ring (~1598 cm^-1)", "Vòng thơm gốc MDI/TDI (~1598 cm⁻¹)"),
                BandSpec(1404, 1424, 0.10, 0.7, "MDI aromatic / isocyanurate ring (~1414 cm^-1)", "Vòng thơm MDI / isocyanurate (~1414 cm⁻¹)"),
                BandSpec(1358, 1380, 0.10, 0.6, "Urethane CH3 / C-N (~1368 cm^-1)", "CH₃ / C–N của Urethane (~1368 cm⁻¹)"),
                BandSpec(1300, 1348, 0.12, 0.8, "Urethane aromatic C-N / CH2 wag (~1310-1338 cm^-1)", "Liên kết C–N / CH₂ của Urethane (~1310–1338 cm⁻¹)"),
                BandSpec(760, 782, 0.08, 0.5, "Urethane C=O/N-H out-of-plane (~770 cm^-1)", "Biến dạng Urethane (~770 cm⁻¹)"),
                BandSpec(2245, 2285, 0.06, 1.0, "Unreacted free isocyanate -N=C=O (~2270 cm^-1)", "Nhóm Isocyanate tự do chưa đóng rắn (~2270 cm⁻¹)"),
            ),
            forbidden_if_pure=(),
            siblings=(
                SiblingDiscriminator(
                    "polyamide_nylon",
                    "PU has ester/urethane C=O at 1700-1735 cm^-1 + strong C-O-C (1076-1230 cm^-1); Nylon has Amide I at 1638 cm^-1 and NO 1730 cm^-1",
                    "PU có C=O ở 1700–1735 cm⁻¹ và C–O–C mạnh; Nylon có Amide I ở 1638 cm⁻¹ và KHÔNG có C=O 1730 cm⁻¹",
                    1700, 1740,
                    "Nếu đo trên kim cương cần kiểm tra isocyanate tự do 2270 cm⁻¹: chuyển sang Ge ATR.",
                    "If free isocyanate (-N=C=O 2270 cm^-1) check is required, re-measure on Ge ATR.",
                ),
            ),
        ),
        # --- 8. POLYAMIDE (NYLON PA6 / PA66 / PA12) ---
        SpeciesArchetype(
            species_id="polyamide_nylon",
            family_id="polyamide",
            subclass_id="urethane_amide_polymer",
            name_en="Polyamide / Nylon (PA6 / PA66 / PA12)",
            name_vi="Nhựa kỹ thuật Polyamide / Nylon (PA6 / PA66 / PA12)",
            family_en="Polyamide (Nylon)",
            family_vi="Họ Polyamide (Nylon)",
            subclass_en="Amide Nitrogenous Polymer",
            subclass_vi="Polymer Amide chứa Nitơ",
            linked_basis_slots=("polyamide",),
            mandatory_bands=(
                BandSpec(3260, 3340, 0.18, 2.5, "Hydrogen-bonded N-H stretch (~3298 cm^-1)", "Dao động N–H liên kết hydro (~3298 cm⁻¹)"),
                BandSpec(1624, 1656, 0.45, 3.0, "Amide I C=O stretch (~1638 cm^-1)", "Đỉnh Amide I C=O (~1638 cm⁻¹)"),
                BandSpec(1526, 1564, 0.30, 3.0, "Amide II N-H bend + C-N (~1540 cm^-1)", "Đỉnh Amide II N–H/C–N (~1540 cm⁻¹)"),
                BandSpec(2910, 2945, 0.20, 1.5, "Aliphatic CH2 stretch (~2928 cm^-1)", "Mạch béo CH₂ (~2928 cm⁻¹)"),
            ),
            supporting_bands=(
                BandSpec(2845, 2870, 0.14, 1.0, "Aliphatic CH2 sym stretch (~2856 cm^-1)", "CH₂ đối xứng (~2856 cm⁻¹)"),
                BandSpec(1455, 1475, 0.12, 0.8, "CH2 scissoring (~1462 cm^-1)", "Biến dạng CH₂ (~1462 cm⁻¹)"),
                BandSpec(1360, 1384, 0.08, 0.6, "CH2 wagging / Amide skeletal (~1370 cm^-1)", "Biến dạng CH₂ khung Nylon (~1370 cm⁻¹)"),
                BandSpec(1255, 1282, 0.10, 0.8, "Amide III C-N/N-H coupled (~1264 cm^-1)", "Amide III liên kết C–N/N–H (~1264 cm⁻¹)"),
                BandSpec(675, 715, 0.10, 0.8, "Amide V N-H out-of-plane (~690 cm^-1)", "Amide V ngoài mặt phẳng (~690 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(1715, 1785, 0.30, 2.2, "Strong ester/urethane C=O absent in pure Nylon", "C=O Ester 1715–1785 cm⁻¹ mạnh không thuộc Nylon thuần"),
            ),
            siblings=(
                SiblingDiscriminator(
                    "protein_biological",
                    "Nylon has crisp crystalline CH2 (2928/2856 cm^-1) & narrower Amide I (1638 cm^-1) vs broader bio-protein Amide I (1650 cm^-1) + O-H/lipid",
                    "Nylon có CH₂ sắc nét (2928/2856) và Amide I hẹp (~1638 cm⁻¹); Protein sinh học rộng hơn (~1650 cm⁻¹) kèm ẩm O–H",
                    1630, 1660,
                    "Để phân biệt PA6 vs PA66 vs PA12 (hoặc sợi tóc/protein): kiểm tra nhiệt độ nóng chảy DSC hoặc quan sát kính hiển vi hình thái sợi.",
                    "To separate PA6 vs PA66 vs PA12 (or hair/protein), check DSC melting point or optical fiber morphology.",
                ),
            ),
        ),
        # --- 9. BISPHENOL-A EPOXY / PHENOLIC ---
        SpeciesArchetype(
            species_id="epoxy_bpa",
            family_id="epoxy_phenolic",
            subclass_id="aromatic_ether_resin",
            name_en="Bisphenol-A Epoxy / Phenolic Resin",
            name_vi="Keo / Nhựa Epoxy Bisphenol-A hoặc Phenolic",
            family_en="Epoxy / Phenolic Resin",
            family_vi="Họ Nhựa Epoxy / Phenolic",
            subclass_en="Aromatic Ether Thermoset Resin",
            subclass_vi="Nhựa nhiệt rắn Ether Thơm",
            linked_basis_slots=("epoxy_phenolic",),
            mandatory_bands=(
                BandSpec(1500, 1518, 0.35, 3.0, "Para-disubstituted benzene ring (~1509 cm^-1)", "Vòng thơm Bisphenol thế para (~1509 cm⁻¹)"),
                BandSpec(1228, 1262, 0.35, 2.5, "Aryl-alkyl ether C-O-C (~1244 cm^-1)", "Cầu ether thơm C–O–C (~1244 cm⁻¹)"),
                BandSpec(818, 840, 0.22, 2.2, "Para-aryl C-H out-of-plane (~828 cm^-1)", "C–H vòng thơm thế para (~828 cm⁻¹)"),
                BandSpec(1596, 1620, 0.14, 1.8, "Aromatic C=C stretch (~1608 cm^-1)", "Vòng thơm C=C (~1608 cm⁻¹)"),
            ),
            supporting_bands=(
                BandSpec(1172, 1194, 0.18, 1.5, "Gem-dimethyl / aryl C-H (~1182 cm^-1)", "Khung Bisphenol (~1182 cm⁻¹)"),
                BandSpec(1024, 1052, 0.18, 1.2, "Alkyl-aryl ether C-O (~1035 cm^-1)", "Liên kết ether (~1035 cm⁻¹)"),
                BandSpec(3200, 3550, 0.10, 1.0, "Secondary hydroxyl O-H (~3380 cm^-1)", "Nhóm O–H sau đóng rắn (~3380 cm⁻¹)"),
                BandSpec(906, 922, 0.08, 1.0, "Unreacted oxirane epoxide ring (~915 cm^-1)", "Vòng Epoxide chưa đóng rắn hết (~915 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(1764, 1786, 0.30, 2.2, "Strong 1774 cm^-1 carbonate C=O points to Polycarbonate rather than Epoxy", "Đỉnh 1774 cm⁻¹ mạnh chỉ thị Polycarbonate thay vì Epoxy"),
                BandSpec(1708, 1750, 0.45, 1.6, "Dominant ester C=O suggests anhydride-cured epoxy or polyester/acrylic", "C=O rất mạnh gợi ý Epoxy đóng rắn Anhydride hoặc Polyester"),
            ),
        ),
        # --- 10. POLYSULFONE / POLYETHERSULFONE (PSU / PES) ---
        SpeciesArchetype(
            species_id="polysulfone_psu_pes",
            family_id="polysulfone",
            subclass_id="aromatic_ether_sulfone",
            name_en="Polysulfone / Polyethersulfone (PSU / PES / PPSU)",
            name_vi="Nhựa kỹ thuật chịu nhiệt Polysulfone (PSU / PES / PPSU)",
            family_en="Polysulfone (PSU/PES)",
            family_vi="Họ Polysulfone (PSU / PES)",
            subclass_en="Aromatic Sulfone-Ether Engineering Polymer",
            subclass_vi="Polymer Sulfone–Ether Thơm kỹ thuật cao",
            linked_basis_slots=("polysulfone",),
            mandatory_bands=(
                BandSpec(1572, 1596, 0.30, 2.5, "Aromatic ring C=C (~1584 cm^-1)", "Vòng thơm liên kết Sulfone (~1584 cm⁻¹)"),
                BandSpec(1476, 1498, 0.35, 2.5, "Aromatic ring stretch (~1486 cm^-1)", "Vòng thơm đặc trưng (~1486 cm⁻¹)"),
                BandSpec(1230, 1256, 0.45, 2.5, "Diarylether C-O-C (~1242 cm^-1)", "Cầu ether thơm (~1242 cm⁻¹)"),
                BandSpec(1140, 1164, 0.40, 3.0, "Sulfone symmetric O=S=O stretch (~1150 cm^-1)", "Dao động đối xứng Sulfone O=S=O (~1150 cm⁻¹)"),
                BandSpec(1284, 1330, 0.25, 2.8, "Sulfone asymmetric O=S=O stretch (~1296-1322 cm^-1)", "Dao động bất đối xứng Sulfone O=S=O (1296–1322 cm⁻¹)"),
            ),
            supporting_bands=(
                BandSpec(1096, 1116, 0.30, 1.5, "Aryl-S / C-H in-plane (~1106 cm^-1)", "Liên kết Aryl–S (~1106 cm⁻¹)"),
                BandSpec(1004, 1022, 0.14, 0.8, "Para-aryl ring in-plane (~1012 cm^-1)", "Vòng thơm para (~1012 cm⁻¹)"),
                BandSpec(826, 884, 0.16, 1.0, "Para-aryl C-H out-of-plane (~834-872 cm^-1)", "C–H thơm thế para (~834–872 cm⁻¹)"),
                BandSpec(682, 730, 0.14, 1.0, "C-S / ring bend (~690-718 cm^-1)", "Biến dạng C–S (~690–718 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(1700, 1785, 0.30, 2.0, "Strong C=O absent in pure PSU/PES", "C=O mạnh không có ở PSU/PES thuần"),
                BandSpec(1640, 1672, 0.28, 3.0, "Diaryl ketone C=O (~1654 cm^-1) indicates PEEK/PEK rather than Polysulfone", "Đỉnh xeton thơm ~1654 cm⁻¹ chỉ thị PEEK/PEK chứ không phải Polysulfone"),
            ),
        ),
        # --- 11. POLYPHENYLENE ETHER / ALKYL-SUBSTITUTED PHENOLIC (PPO / PPE) ---
        SpeciesArchetype(
            species_id="ppo_alkyl_ether",
            family_id="ppo_phenolic",
            subclass_id="aromatic_ether_resin",
            name_en="Polyphenylene Ether / Alkyl-Phenolic Resin (PPE / PPO)",
            name_vi="Nhựa Polyphenylene Ether / Phenolic Alkyl (PPE / PPO)",
            family_en="Polyphenylene Ether / Alkyl-Phenolic",
            family_vi="Họ Ether Thơm / Alkyl-Phenolic",
            subclass_en="Substituted Aromatic Ether Polymer",
            subclass_vi="Polymer Ether Thơm thế nhóm alkyl",
            linked_basis_slots=("epoxy_phenolic",),
            mandatory_bands=(
                BandSpec(1472, 1492, 0.50, 3.0, "Substituted aromatic ring stretch (~1482 cm^-1)", "Vòng thơm thế alkyl đặc trưng (~1482 cm⁻¹)"),
                BandSpec(1208, 1232, 0.20, 2.2, "Aryl ether C-O-C (~1218 cm^-1)", "Cầu ether thơm (~1218 cm⁻¹)"),
                BandSpec(1025, 1058, 0.20, 2.0, "Substituted aryl C-O / CH3 (~1044 cm^-1)", "C–O / khung thế thơm (~1044 cm⁻¹)"),
                BandSpec(2944, 2972, 0.25, 1.5, "Alkyl CH3 stretch (~2956 cm^-1)", "Nhóm methyl gắn vòng (~2956 cm⁻¹)"),
            ),
            supporting_bands=(
                BandSpec(2854, 2880, 0.15, 1.0, "Alkyl CH stretch (~2866 cm^-1)", "Dao động C–H (~2866 cm⁻¹)"),
                BandSpec(855, 888, 0.12, 1.0, "Isolated aromatic C-H wag (~875 cm^-1)", "C–H thơm cô lập (~875 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(1705, 1785, 0.30, 2.0, "Strong C=O absent in pure PPE/PPO", "C=O mạnh không có ở PPE/PPO thuần"),
                BandSpec(1140, 1164, 0.55, 1.8, "Strong 1150 cm^-1 O=S=O indicates Polysulfone rather than PPE", "Đỉnh 1150 cm⁻¹ mạnh gợi ý Polysulfone"),
            ),
        ),
        # --- 12. POLYETHYLENE / PARAFFIN WAX ---
        SpeciesArchetype(
            species_id="polyethylene_wax",
            family_id="polyolefin",
            subclass_id="aliphatic_hydrocarbon",
            name_en="Polyethylene / Paraffin Wax / Mineral Hydrocarbon (PE / Wax)",
            name_vi="Polyethylene (PE) hoặc Sáp Paraffin / Dầu gốc Hydrocacbon",
            family_en="Polyolefin (PE/PP/Wax)",
            family_vi="Họ Polyolefin / Hydrocacbon béo (PE / Sáp)",
            subclass_en="Saturated Aliphatic Hydrocarbon",
            subclass_vi="Hydrocacbon mạch béo no",
            linked_basis_slots=("polyolefin",),
            mandatory_bands=(
                BandSpec(2910, 2930, 0.55, 3.0, "CH2 asymmetric stretch (~2918 cm^-1)", "Dao động CH₂ bất đối xứng (~2918 cm⁻¹)"),
                BandSpec(2844, 2860, 0.35, 2.5, "CH2 symmetric stretch (~2850 cm^-1)", "Dao động CH₂ đối xứng (~2850 cm⁻¹)"),
                BandSpec(1456, 1478, 0.16, 2.0, "CH2 scissoring (~1466 cm^-1)", "Biến dạng kéo cắt CH₂ (~1466 cm⁻¹)"),
                BandSpec(714, 732, 0.08, 2.2, "Long-chain -(CH2)n- rocking (~720 cm^-1, n>=4)", "Đỉnh lắc mạch dài –(CH₂)n– (~720 cm⁻¹)"),
            ),
            supporting_bands=(),
            forbidden_if_pure=(
                BandSpec(1695, 1785, 0.22, 2.5, "Carbonyl C=O absent in pure PE/paraffin", "C=O không có ở PE/Paraffin thuần"),
                BandSpec(1368, 1384, 0.25, 2.2, "Strong CH3 1376 cm^-1 indicates Polypropylene/EPDM rather than linear PE", "Đỉnh CH₃ 1376 cm⁻¹ mạnh chỉ thị PP/EPDM hơn là PE thẳng"),
                BandSpec(692, 708, 0.20, 2.2, "Sharp 700 cm^-1 monosubstituted phenyl absent in PE", "Vòng phenyl 700 cm⁻¹ không có ở PE thuần"),
                BandSpec(956, 976, 0.18, 1.8, "Trans-alkene 966 cm^-1 absent in saturated PE", "Liên kết đôi trans 966 cm⁻¹ không có ở PE no"),
            ),
            siblings=(
                SiblingDiscriminator(
                    "polypropylene_pp",
                    "PE has dominant CH2 (2918/2850) + 720 rock and weak/absent 1376 cm^-1; PP has strong CH3 (2954 & 1376 cm^-1) and no 720 rock",
                    "PE có CH₂ 2918/2850 + đỉnh lắc 720 cm⁻¹ và gần như không có 1376 cm⁻¹; PP có CH₃ 2954 + 1376 cm⁻¹ mạnh",
                    1368, 1384,
                    "Để tách nhựa PE rắn khỏi sáp Paraffin / dầu khoáng (cùng mạch -(CH₂)n-): đo điểm nóng chảy DSC (sáp ~55–70°C, HDPE ~130°C) hoặc lau nhẹ bằng hexane.",
                    "To separate solid PE from Paraffin Wax / Mineral Oil (identical -(CH2)n- backbone), check DSC melting point (wax 55-70C vs HDPE ~130C) or hexane wipe.",
                ),
            ),
        ),
        # --- 13. POLYPROPYLENE (PP) ---
        SpeciesArchetype(
            species_id="polypropylene_pp",
            family_id="polyolefin",
            subclass_id="aliphatic_hydrocarbon",
            name_en="Polypropylene (PP)",
            name_vi="Nhựa Polypropylene (PP)",
            family_en="Polyolefin (PE/PP)",
            family_vi="Họ Polyolefin (PP)",
            subclass_en="Branched Saturated Aliphatic Polyolefin",
            subclass_vi="Polyolefin mạch béo phân nhánh",
            linked_basis_slots=("polyolefin",),
            mandatory_bands=(
                BandSpec(2946, 2964, 0.45, 2.8, "CH3 asymmetric stretch (~2954 cm^-1)", "Dao động CH₃ bất đối xứng (~2954 cm⁻¹)"),
                BandSpec(2912, 2928, 0.40, 2.2, "CH2 asymmetric stretch (~2918 cm^-1)", "Dao động CH₂ (~2918 cm⁻¹)"),
                BandSpec(1444, 1468, 0.18, 2.0, "CH2/CH3 bend (~1456 cm^-1)", "Biến dạng CH₂/CH₃ (~1456 cm⁻¹)"),
                BandSpec(1370, 1384, 0.20, 3.0, "Strong umbrella CH3 symmetric bend (~1376 cm^-1)", "Đỉnh ô CH₃ đặc trưng mạnh (~1376 cm⁻¹)"),
            ),
            supporting_bands=(
                BandSpec(1160, 1176, 0.06, 1.5, "Isotactic PP C-C/CH3 rock (~1168 cm^-1)", "Đỉnh PP isotactic (~1168 cm⁻¹)"),
                BandSpec(990, 1004, 0.05, 1.5, "Isotactic PP helix (~998 cm^-1)", "Xoắn kết tinh PP (~998 cm⁻¹)"),
                BandSpec(966, 980, 0.06, 1.5, "PP CH3 rock (~973 cm^-1)", "Lắc CH₃ của PP (~973 cm⁻¹)"),
                BandSpec(834, 848, 0.04, 1.0, "Isotactic PP (~841 cm^-1)", "Đỉnh kết tinh PP (~841 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(1695, 1785, 0.25, 2.4, "Carbonyl C=O absent in unoxidized PP", "C=O mạnh không có ở PP thuần chưa lão hóa"),
                BandSpec(692, 706, 0.22, 2.2, "Sharp 700 cm^-1 phenyl ring absent in pure PP", "Vòng phenyl 700 cm⁻¹ không thuộc PP thuần"),
            ),
        ),
        # --- 14. POLYISOBUTYLENE / BUTYL RUBBER (PIB / IIR) ---
        SpeciesArchetype(
            species_id="butyl_rubber_pib",
            family_id="elastomer_diene",
            subclass_id="aliphatic_hydrocarbon",
            name_en="Polyisobutylene / Butyl Rubber (PIB / IIR)",
            name_vi="Cao su Butyl / Polyisobutylene (PIB / IIR)",
            family_en="Aliphatic Elastomer (PIB/IIR)",
            family_vi="Họ Cao su mạch béo (PIB / IIR)",
            subclass_en="Gem-Dimethyl Saturated Elastomer",
            subclass_vi="Cao su Hydrocacbon nhóm gem-dimethyl",
            linked_basis_slots=("polyolefin",),
            mandatory_bands=(
                BandSpec(2946, 2968, 0.55, 2.5, "Strong CH3 stretch (~2956 cm^-1)", "CH₃ rất mạnh (~2956 cm⁻¹)"),
                BandSpec(1462, 1480, 0.20, 2.0, "CH2/CH3 bend (~1470 cm^-1)", "Biến dạng CH₂/CH₃ (~1470 cm⁻¹)"),
                BandSpec(1384, 1398, 0.14, 3.0, "Gem-dimethyl upper split (~1390 cm^-1)", "Đỉnh đôi gem-dimethyl nhánh trên (~1390 cm⁻¹)"),
                BandSpec(1360, 1372, 0.18, 3.0, "Gem-dimethyl lower split (~1366 cm^-1)", "Đỉnh đôi gem-dimethyl nhánh dưới (~1366 cm⁻¹)"),
                BandSpec(1222, 1238, 0.10, 2.5, "Quaternary C(CH3)2 skeletal stretch (~1230 cm^-1)", "Khung cacbon bậc bốn C(CH₃)₂ (~1230 cm⁻¹)"),
            ),
            supporting_bands=(
                BandSpec(942, 958, 0.05, 0.8, "PIB skeletal (~950 cm^-1)", "Khung PIB (~950 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(1695, 1785, 0.25, 2.2, "Strong C=O absent in pure PIB/IIR", "C=O mạnh không có ở cao su Butyl thuần"),
            ),
        ),
        # --- 15. POLYSTYRENE (PS) ---
        SpeciesArchetype(
            species_id="polystyrene_ps",
            family_id="styrenic",
            subclass_id="styrenic_aromatic_hydrocarbon",
            name_en="Polystyrene (PS / HIPS)",
            name_vi="Nhựa Polystyrene (PS / HIPS)",
            family_en="Styrenic (PS/ABS/SBS)",
            family_vi="Họ Styrenic (PS)",
            subclass_en="Monosubstituted Phenyl Hydrocarbon Polymer",
            subclass_vi="Polymer Hydrocacbon chứa vòng Phenyl thế đơn",
            linked_basis_slots=("styrenic",),
            mandatory_bands=(
                BandSpec(692, 708, 0.45, 3.0, "Sharp monosubstituted phenyl ring bend (~698 cm^-1)", "Đỉnh nhọn vòng Phenyl thế đơn (~698 cm⁻¹)", max_fwhm=32.0, is_sharp=True),
                BandSpec(748, 766, 0.30, 2.5, "Monosubstituted phenyl C-H wag (~756 cm^-1)", "Đỉnh C–H vòng Phenyl (~756 cm⁻¹)"),
                BandSpec(1486, 1502, 0.16, 2.2, "Aromatic ring C=C (~1493 cm^-1)", "Vòng thơm C=C (~1493 cm⁻¹)"),
                BandSpec(3018, 3038, 0.08, 2.0, "Aromatic =C-H stretch (~3026 cm^-1)", "C–H thơm (~3026 cm⁻¹)"),
            ),
            supporting_bands=(
                BandSpec(1446, 1460, 0.20, 1.2, "Aromatic/CH2 bend (~1452 cm^-1)", "Biến dạng vòng thơm/CH₂ (~1452 cm⁻¹)"),
                BandSpec(1594, 1610, 0.10, 1.0, "Phenyl C=C (~1601 cm^-1)", "Vòng thơm (~1601 cm⁻¹)"),
                BandSpec(3050, 3090, 0.06, 0.8, "Aromatic =C-H stretch (~3060 cm^-1)", "Dao động =C–H thơm (~3060 cm⁻¹)"),
                BandSpec(1018, 1038, 0.08, 0.7, "Monosubstituted phenyl in-plane C-H (~1028 cm^-1)", "C–H vòng phenyl trong mặt phẳng (~1028 cm⁻¹)"),
                BandSpec(1060, 1078, 0.06, 0.5, "Phenyl ring mode (~1069 cm^-1)", "Dao động vòng phenyl (~1069 cm⁻¹)"),
                BandSpec(898, 914, 0.06, 0.5, "Phenyl C-H oop (~906 cm^-1)", "C–H vòng phenyl (~906 cm⁻¹)"),
                BandSpec(530, 558, 0.12, 0.8, "Far-IR phenyl ring out-of-plane bend (~540 cm^-1)", "Biến dạng vòng Phenyl vùng xa (~540 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(2228, 2248, 0.05, 3.0, "Nitrile C≡N (~2237 cm^-1) proves ABS/SAN rather than pure PS", "Đỉnh C≡N (~2237 cm⁻¹) chứng minh là ABS/SAN chứ không phải PS thuần"),
                BandSpec(1695, 1785, 0.25, 2.2, "Strong C=O absent in pure PS", "C=O mạnh không thuộc PS thuần"),
                BandSpec(958, 976, 0.25, 2.0, "Strong trans-1,4-butadiene 966 cm^-1 indicates SBS/SBR/ABS rather than homopolymer PS", "Đỉnh trans-butadiene 966 cm⁻¹ mạnh chỉ thị SBS/SBR/ABS"),
            ),
            siblings=(
                SiblingDiscriminator(
                    "abs_copolymer",
                    "ABS has nitrile C≡N at 2237 cm^-1 and butadiene 966 cm^-1; Diamond ATR masks 1900-2235 cm^-1!",
                    "ABS có đỉnh C≡N ở 2237 cm⁻¹ và butadiene 966 cm⁻¹; lưu ý đầu đo Kim cương che gần sát 2235 cm⁻¹",
                    2228, 2248,
                    "Đo lại bằng đầu đo Germanium (Ge ATR) hoặc Truyền qua để kiểm tra rõ đỉnh C≡N 2237 cm⁻¹ phân tách PS vs ABS.",
                    "Re-measure on Germanium (Ge ATR) or Transmission to verify the 2237 cm^-1 C≡N peak separating PS vs ABS.",
                ),
            ),
        ),
        # --- 16. ABS COPOLYMER ---
        SpeciesArchetype(
            species_id="abs_copolymer",
            family_id="styrenic",
            subclass_id="styrenic_aromatic_hydrocarbon",
            name_en="ABS Copolymer (Acrylonitrile-Butadiene-Styrene)",
            name_vi="Nhựa kỹ thuật ABS (Acrylonitrile–Butadiene–Styrene)",
            family_en="Styrenic (PS/ABS)",
            family_vi="Họ Styrenic (ABS)",
            subclass_en="Nitrile-Modified Styrenic Terpolymer",
            subclass_vi="Đồng trùng hợp Styrenic chứa nhóm Nitrile",
            linked_basis_slots=("styrenic",),
            mandatory_bands=(
                BandSpec(692, 708, 0.40, 2.8, "Styrene phenyl ring (~700 cm^-1)", "Vòng Phenyl gốc Styrene (~700 cm⁻¹)"),
                BandSpec(750, 768, 0.22, 2.0, "Styrene C-H wag (~760 cm^-1)", "C–H vòng thơm (~760 cm⁻¹)"),
                BandSpec(958, 976, 0.14, 2.5, "Trans-1,4-butadiene =C-H wag (~966 cm^-1)", "Đoạn cao su Butadiene trans (~966 cm⁻¹)"),
                BandSpec(2228, 2248, 0.04, 3.5, "Acrylonitrile C≡N stretch (~2237 cm^-1)", "Nhóm Nitrile C≡N đặc trưng Acrylonitrile (~2237 cm⁻¹)"),
            ),
            supporting_bands=(
                BandSpec(1594, 1610, 0.14, 1.0, "Styrene aromatic C=C (~1601 cm^-1)", "Vòng thơm C=C Styrene (~1601 cm⁻¹)"),
                BandSpec(1486, 1502, 0.16, 1.2, "Styrene ring (~1494 cm^-1)", "Vòng Styrene (~1494 cm⁻¹)"),
                BandSpec(904, 920, 0.08, 1.0, "1,2-vinyl butadiene (~911 cm^-1)", "Nhánh vinyl Butadiene (~911 cm⁻¹)"),
                BandSpec(3010, 3085, 0.10, 0.8, "Aromatic =C-H stretch (~3026 cm^-1)", "Dao động =C–H thơm (~3026 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(1705, 1785, 0.30, 2.0, "Strong C=O suggests PC/ABS blend or ester additive", "C=O mạnh gợi ý hỗn hợp PC/ABS hoặc phụ gia ester"),
            ),
        ),
        # --- 17. SBS / SBR STYRENE-BUTADIENE ELASTOMER ---
        SpeciesArchetype(
            species_id="sbs_sbr_elastomer",
            family_id="elastomer_diene",
            subclass_id="styrenic_aromatic_hydrocarbon",
            name_en="Styrene-Butadiene Elastomer (SBS / SBR / SIS)",
            name_vi="Cao su Styrene–Butadiene (SBS / SBR / SIS)",
            family_en="Styrene-Diene Elastomer (SBS/SBR)",
            family_vi="Họ Cao su Styrene–Diene (SBS / SBR)",
            subclass_en="Unsaturated Styrenic Diene Elastomer",
            subclass_vi="Cao su Diene chưa no có nhánh Styrene",
            linked_basis_slots=("styrenic",),
            mandatory_bands=(
                BandSpec(692, 708, 0.25, 2.5, "Styrene phenyl ring (~700 cm^-1)", "Vòng Phenyl gốc Styrene (~700 cm⁻¹)"),
                BandSpec(958, 976, 0.22, 3.0, "Strong trans-1,4-butadiene =C-H wag (~966 cm^-1)", "Đỉnh trans-1,4-butadiene rất rõ (~966 cm⁻¹)"),
                BandSpec(2912, 2934, 0.45, 2.0, "Strong aliphatic CH2 stretch (~2922 cm^-1)", "Mạch cao su CH₂ mạnh (~2922 cm⁻¹)"),
                BandSpec(1442, 1462, 0.22, 1.5, "CH2/phenyl bend (~1452 cm^-1)", "Biến dạng CH₂/phenyl (~1452 cm⁻¹)"),
            ),
            supporting_bands=(
                BandSpec(2998, 3016, 0.12, 2.0, "Alkene =C-H stretch (~3006 cm^-1)", "Liên kết đôi =C–H cao su (~3006 cm⁻¹)"),
                BandSpec(1486, 1502, 0.14, 1.2, "Styrene ring (~1492 cm^-1)", "Vòng Styrene (~1492 cm⁻¹)"),
                BandSpec(742, 762, 0.15, 1.2, "Styrene/cis-butadiene (~750 cm^-1)", "Vòng thơm / cis-butadiene (~750 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(2228, 2248, 0.05, 3.0, "Nitrile C≡N (~2237 cm^-1) indicates ABS/NBR rather than SBS/SBR", "Đỉnh C≡N 2237 cm⁻¹ chỉ thị ABS/NBR chứ không phải SBS/SBR"),
                BandSpec(1695, 1785, 0.30, 1.8, "Strong C=O unexpected in pure SBS/SBR", "C=O mạnh bất thường với SBS/SBR thuần"),
            ),
        ),
        # --- 18. NITRILE RUBBER (NBR) ---
        SpeciesArchetype(
            species_id="nitrile_rubber_nbr",
            family_id="elastomer_diene",
            subclass_id="nitrile_diene_elastomer",
            name_en="Nitrile Butadiene Rubber (NBR / HNBR)",
            name_vi="Cao su chịu dầu Nitrile (NBR / HNBR)",
            family_en="Nitrile Elastomer (NBR)",
            family_vi="Họ Cao su Nitrile (NBR)",
            subclass_en="Nitrile Aliphatic Diene Elastomer",
            subclass_vi="Cao su Diene chứa nhóm Nitrile",
            linked_basis_slots=(),
            mandatory_bands=(
                BandSpec(2228, 2248, 0.05, 3.5, "Diagnostic nitrile C≡N stretch (~2237 cm^-1)", "Nhóm Nitrile C≡N đặc trưng (~2237 cm⁻¹)"),
                BandSpec(2912, 2936, 0.45, 2.2, "Aliphatic CH2 stretch (~2924 cm^-1)", "Mạch béo CH₂ (~2924 cm⁻¹)"),
                BandSpec(1434, 1460, 0.20, 1.8, "CH2 bend (~1445 cm^-1)", "Biến dạng CH₂ (~1445 cm⁻¹)"),
                BandSpec(958, 976, 0.14, 2.0, "Trans-butadiene =C-H (~968 cm^-1)", "Liên kết đôi trans-butadiene (~968 cm⁻¹)"),
            ),
            supporting_bands=(
                BandSpec(2844, 2862, 0.25, 1.0, "CH2 sym stretch (~2852 cm^-1)", "CH₂ đối xứng (~2852 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(692, 708, 0.30, 2.5, "Strong 700 cm^-1 phenyl ring indicates ABS rather than NBR", "Vòng Phenyl 700 cm⁻¹ mạnh chỉ thị ABS thay vì cao su NBR"),
            ),
        ),
        # --- 19. POLYVINYL CHLORIDE (PVC) ---
        SpeciesArchetype(
            species_id="pvc_vinyl",
            family_id="pvc_vinyl",
            subclass_id="chlorinated_vinyl_polymer",
            name_en="Polyvinyl Chloride (PVC)",
            name_vi="Nhựa Polyvinyl Chloride (PVC)",
            family_en="PVC (Polyvinyl Chloride)",
            family_vi="Họ Nhựa PVC",
            subclass_en="Chlorinated Vinyl Polymer",
            subclass_vi="Polymer Vinyl chứa Clo",
            linked_basis_slots=("pvc_vinyl",),
            mandatory_bands=(
                BandSpec(1420, 1442, 0.16, 2.4, "PVC alpha-Cl CH2 deformation (~1428-1434 cm^-1)", "Biến dạng CH₂ đặc trưng PVC (~1430 cm⁻¹)"),
                BandSpec(1244, 1266, 0.22, 3.0, "Diagnostic CH-Cl wagging (~1254 cm^-1)", "Dao động lắc CH–Cl đặc trưng PVC (~1254 cm⁻¹)"),
                BandSpec(605, 645, 0.18, 2.6, "Lower C-Cl stretch (~616 cm^-1, below MCT 650 cm^-1 cutoff)", "Liên kết C–Cl nhánh dưới (~616 cm⁻¹, dưới ngưỡng cắt MCT 650 cm⁻¹)"),
                BandSpec(678, 708, 0.14, 2.4, "Upper C-Cl stretch (~690 cm^-1, observable under MCT >=650)", "Liên kết C–Cl nhánh trên (~690 cm⁻¹, quan sát được trên MCT ≥ 650)"),
                BandSpec(954, 976, 0.10, 2.0, "Trans C-H rock (~966 cm^-1)", "Khung PVC (~966 cm⁻¹)"),
            ),
            supporting_bands=(
                BandSpec(1320, 1344, 0.12, 1.4, "CH-Cl bend (~1332 cm^-1)", "Biến dạng CH–Cl (~1332 cm⁻¹)"),
                BandSpec(2904, 2926, 0.14, 1.2, "Aliphatic CH/CH2 (~2914 cm^-1)", "C–H mạch chính (~2914 cm⁻¹)"),
                BandSpec(1085, 1110, 0.10, 0.8, "C-C skeletal (~1098 cm^-1)", "Khung C–C (~1098 cm⁻¹)"),
                BandSpec(410, 446, 0.10, 0.8, "Far-IR C-Cl skeletal bend (~430 cm^-1)", "Biến dạng khung C–Cl vùng xa (~430 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(3220, 3520, 0.35, 2.2, "Strong broad O-H suggests PVA/PVOH rather than PVC", "Đỉnh O–H rộng mạnh gợi ý PVA chứ không phải PVC"),
                BandSpec(1766, 1786, 0.25, 2.0, "1776 cm^-1 C=O absent in PVC", "Đỉnh 1776 cm⁻¹ không có ở PVC"),
                BandSpec(1715, 1746, 0.32, 1.6, "Strong ester C=O (~1730 cm^-1) indicates Plasticized PVC rather than rigid unplasticized PVC", "Đỉnh C=O Ester ~1730 cm⁻¹ mạnh chỉ thị PVC hóa dẻo hơn là PVC cứng thuần"),
            ),
            siblings=(
                SiblingDiscriminator(
                    "pvc_plasticized",
                    "Rigid PVC lacks ester C=O (1725-1738 cm^-1); Plasticized PVC adds strong ester/phthalate C=O & C-O bands",
                    "PVC cứng không có C=O Ester (~1730 cm⁻¹), trong khi PVC hóa dẻo có thêm đỉnh C=O và C–O chất hóa dẻo",
                    1715, 1746,
                    "Nếu đầu đo MCT cắt 650 cm⁻¹ che đỉnh C–Cl 616 cm⁻¹, đo lại trên DTGS xuống 400 cm⁻¹ hoặc lau nhẹ bằng hexane/methanol để lộ lõi PVC.",
                    "If MCT 650 cm^-1 cutoff hides 616 cm^-1 C-Cl, re-measure on DTGS to 400 cm^-1 or wipe surface with hexane/methanol to expose PVC core.",
                ),
                SiblingDiscriminator(
                    "pva_pvoh",
                    "PVC has strong C-Cl (616/690 cm^-1) & 1254 cm^-1 CH-Cl with NO broad O-H; PVA has massive 3370 cm^-1 O-H + 1094 cm^-1 C-O",
                    "PVC có C–Cl (616/690) và CH–Cl 1254 cm⁻¹, không có O–H; PVA có O–H khổng lồ ở 3370 cm⁻¹ + C–O 1094 cm⁻¹",
                    605, 705,
                    "Nếu đầu đo MCT cắt ở 650 cm⁻¹ che mất đỉnh C–Cl 616 cm⁻¹, đo lại trên DTGS xuống 400 cm⁻¹ hoặc kiểm tra Beilstein/XRF nguyên tố Cl.",
                    "If MCT 650 cm^-1 cutoff clips the 616 cm^-1 C-Cl band, re-measure on DTGS down to 400 cm^-1 or verify Cl via XRF.",
                ),
            ),
        ),
        # --- 20. POLYVINYL ALCOHOL (PVA / PVOH) ---
        SpeciesArchetype(
            species_id="pva_pvoh",
            family_id="pva_pvoh",
            subclass_id="hydroxyl_vinyl_polymer",
            name_en="Polyvinyl Alcohol (PVA / PVOH)",
            name_vi="Polyvinyl Alcohol (PVA / PVOH — Keo/Màng tan nước)",
            family_en="Polyvinyl Alcohol (PVA/PVOH)",
            family_vi="Họ Polyvinyl Alcohol (PVA / PVOH)",
            subclass_en="Aliphatic Hydroxyl Polymer",
            subclass_vi="Polymer Aliphatic giàu nhóm Hydroxyl –OH",
            linked_basis_slots=(),
            mandatory_bands=(
                BandSpec(3240, 3460, 0.45, 3.0, "Very strong H-bonded O-H stretch (~3350 cm^-1)", "Nhóm O–H liên kết hydro rất mạnh (~3350 cm⁻¹)"),
                BandSpec(1075, 1112, 0.35, 3.0, "Secondary alcohol C-O stretch (~1092 cm^-1)", "Liên kết C–O ancol bậc hai (~1092 cm⁻¹)"),
                BandSpec(1415, 1448, 0.22, 2.0, "CH2/O-H bend (~1432 cm^-1)", "Biến dạng CH₂/O–H (~1432 cm⁻¹)"),
                BandSpec(2905, 2955, 0.22, 1.8, "Aliphatic CH2 stretch (~2940 cm^-1)", "Mạch béo CH₂ (~2940 cm⁻¹)"),
            ),
            supporting_bands=(
                BandSpec(1318, 1344, 0.14, 1.4, "CH+OH coupled bend (~1328 cm^-1)", "Biến dạng cặp CH+OH (~1328 cm⁻¹)"),
                BandSpec(835, 862, 0.12, 1.4, "C-C skeletal stretch (~850 cm^-1)", "Khung C–C (~850 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(1522, 1560, 0.22, 2.0, "Amide II absent in PVA", "Amide II không có ở PVA"),
                BandSpec(1496, 1516, 0.25, 2.0, "Aromatic ring 1504 cm^-1 absent in PVA", "Vòng thơm 1504 cm⁻¹ không có ở PVA"),
            ),
        ),
        # --- 21. PTFE / FEP PERFLUOROPOLYMER ---
        SpeciesArchetype(
            species_id="ptfe_fep",
            family_id="fluoropolymer",
            subclass_id="fluoropolymer_cf",
            name_en="Perfluoropolymer (PTFE / Teflon / FEP / PFA)",
            name_vi="Nhựa Flo toàn phần (PTFE / Teflon / FEP / PFA)",
            family_en="Fluoropolymer (PTFE/FEP/PVDF)",
            family_vi="Họ Nhựa Flo (PTFE / FEP)",
            subclass_en="Perfluorinated Carbon Polymer",
            subclass_vi="Polymer Flo hóa toàn phần (C–F)",
            linked_basis_slots=("fluoropolymer",),
            mandatory_bands=(
                BandSpec(1196, 1236, 0.55, 3.5, "CF2 asymmetric stretch (~1210 cm^-1)", "Dao động CF₂ bất đối xứng (~1210 cm⁻¹)"),
                BandSpec(1140, 1168, 0.55, 3.5, "CF2 symmetric stretch (~1152 cm^-1)", "Dao động CF₂ đối xứng (~1152 cm⁻¹)"),
            ),
            supporting_bands=(
                BandSpec(625, 650, 0.10, 1.5, "CF2 wagging (~638 cm^-1)", "Biến dạng lắc CF₂ (~638 cm⁻¹)"),
                BandSpec(974, 992, 0.12, 1.5, "CF3 side-group (~982 cm^-1, FEP)", "Nhóm bên CF₃ đặc trưng FEP (~982 cm⁻¹)"),
                BandSpec(498, 525, 0.15, 1.2, "CF2 bend (~508 cm^-1)", "Biến dạng CF₂ vùng xa (~508 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(2840, 2975, 0.20, 3.5, "Aliphatic C-H absent in perfluorinated PTFE/FEP", "Liên kết C–H béo không tồn tại ở PTFE/FEP thuần"),
                BandSpec(1695, 1785, 0.20, 2.5, "Strong C=O absent in PTFE/FEP", "C=O mạnh không có ở PTFE/FEP"),
                BandSpec(1385, 1425, 0.25, 2.5, "CH2 wag (~1402 cm^-1) indicates PVDF rather than PTFE", "Đỉnh CH₂ ~1402 cm⁻¹ chỉ thị PVDF thay vì PTFE"),
            ),
        ),
        # --- 22. PVDF (POLYVINYLIDENE FLUORIDE) ---
        SpeciesArchetype(
            species_id="pvdf_fluoropolymer",
            family_id="fluoropolymer",
            subclass_id="fluoropolymer_cf",
            name_en="Polyvinylidene Fluoride (PVDF)",
            name_vi="Nhựa Flo bán phần PVDF (Polyvinylidene Fluoride)",
            family_en="Fluoropolymer (PVDF)",
            family_vi="Họ Nhựa Flo (PVDF)",
            subclass_en="Partially Fluorinated Vinyl Polymer",
            subclass_vi="Polymer Flo hóa bán phần (CH₂–CF₂)",
            linked_basis_slots=("fluoropolymer",),
            mandatory_bands=(
                BandSpec(1165, 1210, 0.45, 3.0, "CF2 stretching (~1180 cm^-1)", "Liên kết CF₂ (~1180 cm⁻¹)"),
                BandSpec(1386, 1418, 0.20, 3.0, "CH2 wagging adjacent to CF2 (~1400 cm^-1)", "Dao động CH₂ kề nhóm CF₂ (~1400 cm⁻¹)"),
                BandSpec(868, 900, 0.20, 2.5, "C-C / CF2 skeletal (~880 cm^-1)", "Khung tinh thể PVDF (~880 cm⁻¹)"),
            ),
            supporting_bands=(
                BandSpec(825, 850, 0.14, 1.8, "Beta/gamma phase PVDF (~840 cm^-1)", "Pha tinh thể beta PVDF (~840 cm⁻¹)"),
                BandSpec(1055, 1085, 0.12, 1.0, "PVDF skeletal (~1070 cm^-1)", "Khung PVDF (~1070 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(1695, 1785, 0.25, 2.2, "Strong C=O absent in pure PVDF", "C=O mạnh không có ở PVDF thuần"),
                BandSpec(1496, 1516, 0.25, 2.0, "Aromatic ring 1504 cm^-1 absent in PVDF", "Vòng thơm 1504 cm⁻¹ không có ở PVDF"),
            ),
        ),
        # --- 23. SILICONE (PDMS) ---
        SpeciesArchetype(
            species_id="silicone_pdms",
            family_id="silicone_pdms",
            subclass_id="organosiloxane",
            name_en="Polydimethylsiloxane Silicone (PDMS / RTV)",
            name_vi="Cao su / Dầu / Keo Silicone (PDMS)",
            family_en="Silicone / Siloxane (PDMS)",
            family_vi="Họ Silicone / Siloxane (PDMS)",
            subclass_en="Organosiloxane Polymer",
            subclass_vi="Polymer Cơ–Silic (Siloxane)",
            linked_basis_slots=("silicone_pdms",),
            mandatory_bands=(
                BandSpec(1252, 1268, 0.22, 3.5, "Razor-sharp Si-CH3 umbrella bend (~1260 cm^-1)", "Đỉnh kim Si–CH₃ cực sắc nét (~1260 cm⁻¹)", max_fwhm=28.0, is_sharp=True),
                BandSpec(1000, 1105, 0.45, 3.0, "Broad Si-O-Si siloxane doublet (~1082 & 1016 cm^-1)", "Dải đôi rộng Si–O–Si (~1082 & 1016 cm⁻¹)"),
                BandSpec(782, 814, 0.35, 3.0, "Strong Si-(CH3)2 rock / Si-C stretch (~796 cm^-1)", "Dao động Si–C / Si(CH₃)₂ rất mạnh (~796 cm⁻¹)"),
            ),
            supporting_bands=(
                BandSpec(2954, 2972, 0.08, 1.5, "Sharp Si-CH3 C-H stretch (~2962 cm^-1)", "C–H của nhóm Si–CH₃ (~2962 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(1695, 1785, 0.30, 1.8, "Strong C=O indicates ester/adhesive matrix mixed with silicone", "C=O mạnh cho thấy có pha trộn keo/nhựa khác cùng Silicone"),
            ),
        ),
        # --- 24. CALCIUM CARBONATE (CaCO3) ---
        SpeciesArchetype(
            species_id="calcium_carbonate_caco3",
            family_id="carbonate_caco3",
            subclass_id="inorganic_carbonate",
            name_en="Calcium Carbonate Mineral Filler (CaCO3 / Calcite)",
            name_vi="Khoáng Canxi Cacbonat (CaCO₃ / Đá vôi / Bột độn)",
            family_en="Carbonate Mineral (CaCO3)",
            family_vi="Họ Khoáng Cacbonat (CaCO₃)",
            subclass_en="Inorganic Carbonate Salt",
            subclass_vi="Muối Khoáng Vô cơ Cacbonat",
            linked_basis_slots=("carbonate_caco3",),
            mandatory_bands=(
                BandSpec(1385, 1492, 0.50, 3.0, "Broad CO3^2- asymmetric stretch (~1420-1482 cm^-1)", "Dải rộng CO₃²⁻ bất đối xứng (~1420–1482 cm⁻¹)"),
                BandSpec(868, 884, 0.20, 3.5, "Sharp CO3^2- out-of-plane bend (~875 cm^-1)", "Đỉnh kim CO₃²⁻ ngoài mặt phẳng (~875 cm⁻¹)", max_fwhm=28.0, is_sharp=True),
                BandSpec(706, 720, 0.08, 2.5, "Sharp calcite in-plane bend (~712 cm^-1)", "Đỉnh kim Calcite trong mặt phẳng (~712 cm⁻¹)", max_fwhm=24.0, is_sharp=True),
            ),
            supporting_bands=(),
            forbidden_if_pure=(
                BandSpec(2840, 2970, 0.25, 2.2, "Strong C-H stretch indicates polymer composite filled with CaCO3", "Đỉnh C–H mạnh cho thấy vật liệu là composite nhựa độn CaCO₃"),
                BandSpec(1695, 1785, 0.25, 2.2, "Strong C=O absent in pure mineral CaCO3", "C=O mạnh không có ở bột khoáng CaCO₃ thuần"),
            ),
        ),
        # --- 25. INORGANIC SILICATE / SILICA / TALC / MICA / KAOLIN ---
        SpeciesArchetype(
            species_id="inorganic_silicate",
            family_id="silicate_mineral",
            subclass_id="inorganic_silicate_oxide",
            name_en="Inorganic Silicate / Silica / Talc / Mica / Glass Fiber",
            name_vi="Khoáng Silicat Vô cơ (Talc / Silica SiO₂ / Mica / Sợi thủy tinh)",
            family_en="Inorganic Silicate (Talc/SiO2/Mica)",
            family_vi="Họ Khoáng Silicat (Talc / SiO₂ / Mica)",
            subclass_en="Inorganic Silicate / Oxide Mineral",
            subclass_vi="Khoáng Vô cơ Silicat / Oxit",
            linked_basis_slots=("silicate_mineral",),
            mandatory_bands=(
                BandSpec(965, 1135, 0.65, 3.5, "Dominant Si-O-Si / Si-O mineral stretch (~990-1100 cm^-1)", "Dải mạnh nhất Si–O–Si khoáng vô cơ (990–1100 cm⁻¹)"),
            ),
            supporting_bands=(
                BandSpec(3660, 3710, 0.05, 2.0, "Sharp structural Mg-OH/Al-OH (~3676 Talc / 3695 Kaolin)", "Đỉnh kim O–H mạng tinh thể khoáng (3676 Talc / 3695 Kaolin)"),
                BandSpec(660, 684, 0.10, 1.5, "Talc Si-O-Mg bend (~670 cm^-1)", "Biến dạng Si–O–Mg của Talc (~670 cm⁻¹)"),
                BandSpec(785, 818, 0.08, 1.2, "Amorphous SiO2 sym stretch (~804 cm^-1)", "SiO₂ vô định hình (~804 cm⁻¹)"),
                BandSpec(450, 545, 0.12, 1.2, "Silicate Si-O-Si / Si-O-Al bending (~460-530 cm^-1)", "Biến dạng mạng Si–O khoáng Silicat (~460–530 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(1252, 1268, 0.18, 3.0, "Sharp 1260 cm^-1 Si-CH3 indicates organic Silicone PDMS rather than inorganic silicate", "Đỉnh nhọn 1260 cm⁻¹ chứng tỏ là Silicone PDMS hữu cơ chứ không phải khoáng vô cơ"),
                BandSpec(2840, 2970, 0.25, 2.5, "Strong organic C-H absent in pure inorganic silicate", "Đỉnh C–H hữu cơ mạnh không thuộc khoáng Silicat thuần"),
                BandSpec(1695, 1785, 0.20, 2.5, "Strong C=O absent in pure inorganic silicate", "C=O mạnh không có ở khoáng Silicat thuần"),
                BandSpec(1450, 1615, 0.25, 2.8, "Organic aromatic/CH2 ring band absent in pure inorganic silicate", "Vòng thơm / CH₂ hữu cơ (1450–1615 cm⁻¹) không thuộc khoáng Silicat thuần"),
            ),
        ),
        # --- 26. ALUMINUM / MAGNESIUM HYDROXIDE (ATH / MDH) ---
        SpeciesArchetype(
            species_id="metal_hydroxide_ath",
            family_id="alumina_hydroxide",
            subclass_id="inorganic_hydroxide",
            name_en="Inorganic Metal Hydroxide Flame Retardant (Al(OH)3 / Mg(OH)2)",
            name_vi="Phụ gia Chống cháy Vô cơ Hydroxit Kim loại (Al(OH)₃ / Mg(OH)₂)",
            family_en="Metal Hydroxide (Al(OH)3/Mg(OH)2)",
            family_vi="Họ Hydroxit Kim loại (Al(OH)₃ / Mg(OH)₂)",
            subclass_en="Inorganic Hydroxide Mineral",
            subclass_vi="Khoáng Hydroxit Vô cơ",
            linked_basis_slots=("alumina_hydroxide",),
            mandatory_bands=(
                BandSpec(3340, 3710, 0.45, 3.0, "Structured inorganic M-O-H stretch (3380-3698 cm^-1)", "Dao động O–H tinh thể Hydroxit kim loại (3380–3698 cm⁻¹)"),
                BandSpec(940, 1045, 0.22, 2.5, "Al-O-H / M-O-H deformation (~970-1025 cm^-1)", "Biến dạng M–O–H (~970–1025 cm⁻¹)"),
            ),
            supporting_bands=(
                BandSpec(648, 810, 0.18, 1.8, "Al-O / M-O lattice mode (~735 cm^-1)", "Dao động mạng Al–O (~735 cm⁻¹)"),
                BandSpec(440, 645, 0.16, 1.6, "Far-IR Al-O octahedral lattice mode (~520-620 cm^-1)", "Dao động mạng bát diện Al–O vùng xa (~520–620 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(2840, 2970, 0.22, 2.8, "Organic C-H absent in pure Al(OH)3/Mg(OH)2", "Đỉnh C–H hữu cơ không có ở Al(OH)₃ thuần"),
                BandSpec(1695, 1785, 0.20, 2.5, "C=O absent in pure metal hydroxide", "C=O không có ở Hydroxit kim loại thuần"),
                BandSpec(1605, 1650, 0.38, 2.2, "Strong H-O-H hydrate bend (~1620 cm^-1) indicates hydrate salt (e.g. Gypsum) rather than Al(OH)3", "Đỉnh nước kết tinh ~1620 cm⁻¹ gợi ý muối ngậm nước hơn là Al(OH)₃"),
                BandSpec(3684, 3710, 0.18, 2.5, "Sharp ~3695 cm^-1 OH stretch indicates Kaolin clay or Brucite Mg(OH)2 rather than Gibbsite/Boehmite Al(OH)3", "Đỉnh kim ~3695 cm⁻¹ thuộc Cao lanh hoặc Brucite Mg(OH)₂ chứ không phải Gibbsite/Boehmite Al(OH)₃"),
                BandSpec(3668, 3683, 0.14, 2.8, "Razor-sharp 3676 cm^-1 Mg3-OH stretch is diagnostic of Talc magnesium silicate rather than Al(OH)3", "Đỉnh kim sắc nét 3676 cm⁻¹ Mg₃–OH đặc trưng Bột Tan Talc chứ không phải Al(OH)₃", max_fwhm=22.0, is_sharp=True),
                BandSpec(904, 926, 0.24, 3.0, "Sharp 914 cm^-1 Al-OH bend indicates Kaolin aluminosilicate clay rather than Al(OH)3", "Đỉnh biến dạng Al–OH sắc tại 914 cm⁻¹ đặc trưng Cao lanh chứ không phải Al(OH)₃"),
            ),
        ),
        # --- 27. CELLULOSE / PAPER / COTTON / STARCH ---
        SpeciesArchetype(
            species_id="cellulose_polysaccharide",
            family_id="cellulose_fiber",
            subclass_id="polysaccharide_bio",
            name_en="Cellulose / Paper Cone / Cotton / Polysaccharide Fiber",
            name_vi="Sợi Cellulose / Màng loa Giấy / Bông / Tinh bột",
            family_en="Cellulose / Polysaccharide",
            family_vi="Họ Cellulose / Polysaccharide",
            subclass_en="Polysaccharide Natural Polymer",
            subclass_vi="Polymer Tự nhiên Polysaccharide",
            linked_basis_slots=(),
            mandatory_bands=(
                BandSpec(3220, 3480, 0.28, 2.8, "Broad hydrogen-bonded O-H (~3330 cm^-1)", "Dải rộng O–H của Cellulose (~3330 cm⁻¹)"),
                BandSpec(1005, 1075, 0.65, 3.5, "Dominant glycosidic C-O-C / C-O (~1030-1055 cm^-1)", "Đỉnh mạnh nhất C–O–C đường glycoside (~1030–1055 cm⁻¹)"),
                BandSpec(2875, 2925, 0.14, 1.8, "C-H stretch (~2900 cm^-1)", "C–H mạch vòng đường (~2900 cm⁻¹)"),
            ),
            supporting_bands=(
                BandSpec(1148, 1172, 0.18, 1.5, "Asymmetric bridge C-O-C (~1160 cm^-1)", "Cầu glycoside C–O–C (~1160 cm⁻¹)"),
                BandSpec(1100, 1126, 0.18, 1.2, "Cellulose glycosidic ring stretch (~1112 cm^-1)", "Vòng glycoside Cellulose (~1112 cm⁻¹)"),
                BandSpec(1418, 1442, 0.12, 1.0, "Cellulose crystallinity CH2 scissoring (~1430 cm^-1)", "Đỉnh kết tinh CH₂ Cellulose (~1430 cm⁻¹)"),
                BandSpec(1360, 1384, 0.12, 1.0, "Cellulose C-H deformation (~1372 cm^-1)", "Biến dạng C–H Cellulose (~1372 cm⁻¹)"),
                BandSpec(1306, 1344, 0.10, 0.8, "Cellulose CH2 wag / O-H in-plane (~1316-1336 cm^-1)", "Dao động CH₂/O–H Cellulose (~1316–1336 cm⁻¹)"),
                BandSpec(888, 908, 0.06, 1.5, "Beta-glycosidic linkage (~898 cm^-1)", "Liên kết beta-glycoside (~898 cm⁻¹)"),
                BandSpec(1625, 1658, 0.08, 0.8, "Adsorbed moisture H-O-H (~1640 cm^-1)", "Ẩm hấp phụ trên sợi giấy (~1640 cm⁻¹)"),
                BandSpec(535, 625, 0.12, 1.0, "Pyranose ring / C-OH out-of-plane bend (~556-610 cm^-1)", "Biến dạng vòng đường Cellulose vùng xa (~556–610 cm⁻¹)"),
                BandSpec(645, 682, 0.08, 0.8, "Cellulose C-OH out-of-plane bend (~665 cm^-1)", "Biến dạng O–H ngoài mặt phẳng Cellulose (~665 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(1252, 1268, 0.25, 2.5, "Sharp 1260 cm^-1 Si-CH3 indicates Silicone", "Đỉnh nhọn 1260 cm⁻¹ chỉ thị Silicone"),
                BandSpec(1705, 1785, 0.30, 2.0, "Strong C=O indicates ester coating/glue on paper", "C=O mạnh gợi ý giấy có phủ keo/nhựa ester"),
            ),
        ),
        # --- 28. TRIGLYCERIDE LIPID / BIOLOGICAL OIL ---
        SpeciesArchetype(
            species_id="triglyceride_lipid",
            family_id="lipid_oil",
            subclass_id="aliphatic_ester_acrylate",
            name_en="Triglyceride Lipid / Sebum / Fatty Ester Oil",
            name_vi="Dầu mỡ Sinh học / Bã nhờn / Ester Axit béo (Triglyceride)",
            family_en="Lipid / Fatty Ester",
            family_vi="Họ Dầu mỡ / Ester Axit béo",
            subclass_en="Long-Chain Aliphatic Ester",
            subclass_vi="Ester mạch dài",
            linked_basis_slots=(),
            mandatory_bands=(
                BandSpec(2912, 2934, 0.55, 2.8, "Strong aliphatic CH2 stretch (~2922 cm^-1)", "Mạch béo dài CH₂ rất mạnh (~2922 cm⁻¹)"),
                BandSpec(2845, 2862, 0.35, 2.2, "CH2 sym stretch (~2854 cm^-1)", "CH₂ đối xứng (~2854 cm⁻¹)"),
                BandSpec(1738, 1754, 0.40, 3.0, "Triglyceride ester C=O (~1744 cm^-1)", "C=O Ester Triglyceride (~1744 cm⁻¹)"),
                BandSpec(1148, 1178, 0.25, 2.2, "Ester C-O stretch (~1162 cm^-1)", "C–O Ester (~1162 cm⁻¹)"),
            ),
            supporting_bands=(
                BandSpec(714, 730, 0.08, 1.5, "Long-chain CH2 rock (~722 cm^-1)", "Lắc mạch béo dài (~722 cm⁻¹)"),
                BandSpec(2998, 3015, 0.06, 1.5, "Cis-unsaturated =C-H (~3006 cm^-1)", "Liên kết đôi cis =C–H dầu thực vật/bã nhờn (~3006 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(1496, 1516, 0.25, 2.0, "Aromatic 1504 cm^-1 absent in aliphatic triglyceride", "Vòng thơm 1504 cm⁻¹ không có ở dầu béo"),
            ),
        ),
        # --- 29. METAL CARBOXYLATE / STEARATE LUBRICANT ---
        SpeciesArchetype(
            species_id="metal_stearate_soap",
            family_id="metal_carboxylate",
            subclass_id="organic_salt_additive",
            name_en="Metal Carboxylate / Stearate Lubricant (Zn/Ca/Mg Stearate)",
            name_vi="Muối Axit béo / Chất tách khuôn Stearate (Zn/Ca/Mg Stearate)",
            family_en="Metal Carboxylate / Stearate",
            family_vi="Họ Muối Carboxylate / Stearate",
            subclass_en="Aliphatic Carboxylate Salt",
            subclass_vi="Muối Axit béo mạch dài",
            linked_basis_slots=(),
            mandatory_bands=(
                BandSpec(2910, 2930, 0.45, 2.2, "Long-chain CH2 stretch (~2918 cm^-1)", "Mạch dài CH₂ (~2918 cm⁻¹)"),
                BandSpec(2844, 2860, 0.30, 1.8, "CH2 sym stretch (~2850 cm^-1)", "CH₂ đối xứng (~2850 cm⁻¹)"),
                BandSpec(1532, 1602, 0.45, 3.5, "Sharp asymmetric carboxylate COO- (~1540-1585 cm^-1)", "Đỉnh nhọn muối Carboxylate COO⁻ (1540–1585 cm⁻¹)", max_fwhm=42.0),
                BandSpec(1392, 1474, 0.22, 1.8, "Symmetric COO- / CH2 bend (~1400-1466 cm^-1)", "COO⁻ đối xứng / CH₂ (~1400–1466 cm⁻¹)"),
            ),
            supporting_bands=(
                BandSpec(714, 730, 0.08, 1.2, "Long-chain CH2 rock (~720 cm^-1)", "Lắc mạch béo (~720 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(1624, 1662, 0.25, 2.5, "Amide I (~1640 cm^-1) indicates Polyamide/Protein rather than metal stearate", "Đỉnh Amide I (~1640 cm⁻¹) chỉ thị Polyamide/Protein chứ không phải muối Stearate"),
                BandSpec(1705, 1785, 0.25, 2.2, "Strong C=O absent in neutral metal stearate", "C=O mạnh không có ở muối Stearate trung hòa"),
            ),
        ),
        # --- 30. PROTEIN / BIOLOGICAL CONTAMINANT ---
        SpeciesArchetype(
            species_id="protein_biological",
            family_id="biological_protein",
            subclass_id="urethane_amide_polymer",
            name_en="Biological Protein / Skin / Hair / Mold Contaminant",
            name_vi="Dị vật Sinh học / Protein (Da tay / Tóc / Nấm mốc / Thực phẩm)",
            family_en="Biological Protein",
            family_vi="Họ Dị vật Sinh học / Protein",
            subclass_en="Polypeptide Amide Biopolymer",
            subclass_vi="Polymer Sinh học Polypeptide",
            linked_basis_slots=(),
            mandatory_bands=(
                BandSpec(3220, 3420, 0.25, 2.2, "Broad N-H / O-H stretch (~3290 cm^-1)", "Dải rộng N–H / O–H (~3290 cm⁻¹)", min_fwhm=115.0),
                BandSpec(1644, 1672, 0.45, 3.0, "Broad Amide I (~1650 cm^-1)", "Amide I rộng đặc trưng Protein (~1650 cm⁻¹)", min_fwhm=48.0),
                BandSpec(1522, 1562, 0.28, 3.0, "Amide II (~1540 cm^-1)", "Amide II (~1540 cm⁻¹)"),
            ),
            supporting_bands=(
                BandSpec(1225, 1265, 0.12, 1.0, "Amide III (~1240 cm^-1)", "Amide III (~1240 cm⁻¹)"),
                BandSpec(1385, 1415, 0.12, 1.0, "Carboxylate side chains (~1400 cm^-1)", "Nhánh COO⁻ axit amin (~1400 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(1715, 1785, 0.35, 2.0, "Dominant ester/urethane C=O suggests PU/synthetic polymer", "C=O mạnh gợi ý polymer tổng hợp PU/ester"),
            ),
        ),
        # --- 31. PLASTICIZED PVC (FLEXIBLE PVC + ESTER/PHTHALATE PLASTICIZER) ---
        SpeciesArchetype(
            species_id="pvc_plasticized",
            family_id="pvc_vinyl",
            subclass_id="chlorinated_vinyl_polymer",
            name_en="Plasticized Polyvinyl Chloride (Flexible PVC + Ester/Phthalate)",
            name_vi="Nhựa PVC Hóa dẻo (PVC mềm + Chất hóa dẻo Ester/Phthalate)",
            family_en="PVC (Polyvinyl Chloride)",
            family_vi="Họ Nhựa PVC (PVC Hóa dẻo)",
            subclass_en="Plasticized Chlorinated Vinyl Polymer",
            subclass_vi="Polymer Vinyl chứa Clo có Chất hóa dẻo",
            linked_basis_slots=("pvc_vinyl",),
            mandatory_bands=(
                BandSpec(1420, 1442, 0.22, 2.6, "PVC alpha-Cl CH2 deformation (~1428-1436 cm^-1)", "Biến dạng CH₂ đặc trưng PVC (~1430 cm⁻¹)"),
                BandSpec(1244, 1276, 0.30, 3.0, "CH-Cl wagging + ester C-O overlap (~1254-1268 cm^-1)", "Dao động lắc CH–Cl / C–O (~1254–1268 cm⁻¹)"),
                BandSpec(1715, 1744, 0.22, 2.8, "Ester/phthalate plasticizer C=O (~1726-1734 cm^-1)", "C=O Ester chất hóa dẻo (~1730 cm⁻¹)"),
                BandSpec(605, 645, 0.16, 2.5, "Lower C-Cl stretch (~616 cm^-1, below MCT 650 cm^-1 cutoff)", "Liên kết C–Cl nhánh dưới (~616 cm⁻¹, bị cắt trên MCT 650)"),
                BandSpec(678, 708, 0.14, 2.4, "Upper C-Cl stretch (~690-698 cm^-1, observable under MCT >=650)", "Liên kết C–Cl nhánh trên (~690–698 cm⁻¹, quan sát được trên MCT ≥ 650)"),
                BandSpec(954, 976, 0.14, 2.2, "PVC trans C-H rock (~966 cm^-1)", "Khung PVC (~966 cm⁻¹)"),
            ),
            supporting_bands=(
                BandSpec(1320, 1344, 0.14, 1.5, "PVC CH-Cl bend (~1330 cm^-1)", "Biến dạng CH–Cl đặc trưng PVC (~1330 cm⁻¹)"),
                BandSpec(1112, 1212, 0.14, 1.2, "Plasticizer ester C-O (~1122-1196 cm^-1)", "C–O chất hóa dẻo (~1122–1196 cm⁻¹)"),
                BandSpec(1064, 1110, 0.10, 1.0, "Phthalate 1074 / PVC C-C 1098 cm^-1", "Đỉnh Phthalate 1074 / khung PVC 1098 cm⁻¹"),
                BandSpec(736, 754, 0.06, 1.0, "Ortho-phthalate aryl C-H (~744 cm^-1)", "Vòng thơm ortho chất hóa dẻo (~744 cm⁻¹)"),
                BandSpec(1572, 1608, 0.03, 0.8, "Ortho-phthalate aromatic doublet (~1580/1600 cm^-1)", "Đỉnh đôi thơm Phthalate (~1580/1600 cm⁻¹)"),
                BandSpec(2904, 2970, 0.20, 1.0, "Aliphatic CH/CH2 (~2914-2960 cm^-1)", "Mạch béo C–H (~2914–2960 cm⁻¹)"),
                BandSpec(410, 446, 0.08, 1.0, "PVC far-IR skeletal bend (~430 cm^-1)", "Biến dạng khung PVC vùng xa (~430 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(3220, 3520, 0.35, 2.2, "Strong broad O-H suggests PVA/Cellulose rather than plasticized PVC", "Đỉnh O–H mạnh gợi ý PVA/Cellulose"),
                BandSpec(1766, 1788, 0.25, 2.2, "1776 cm^-1 C=O absent in plasticized PVC", "Đỉnh 1776 cm⁻¹ không có ở PVC hóa dẻo"),
                BandSpec(1522, 1562, 0.25, 2.2, "Amide II absent in plasticized PVC", "Đỉnh Amide II không thuộc PVC hóa dẻo"),
            ),
            siblings=(
                SiblingDiscriminator(
                    "phthalate_plasticizer",
                    "Plasticized PVC retains mid-IR PVC backbone (1428/1330/1254/966/690 cm^-1); pure/migrated phthalate lacks 1428, 966, 690, and 616 cm^-1",
                    "PVC hóa dẻo giữ các đỉnh khung PVC (1428/1330/1254/966/690 cm⁻¹); lớp Phthalate thuần/rỉ bề mặt không có 966 và 690 cm⁻¹",
                    605, 645,
                    "Nếu đầu đo MCT cắt 650 cm⁻¹ che đỉnh 616 cm⁻¹: đo lại bằng DTGS xuống 400 cm⁻¹ hoặc lau nhẹ bằng hexane/methanol để lộ lõi PVC.",
                    "When MCT 650 cm^-1 cuts off 616 cm^-1 C-Cl, re-measure on DTGS down to 400 cm^-1 or wipe with hexane/methanol to expose core PVC.",
                ),
            ),
        ),
        # --- 32. ORTHO-PHTHALATE PLASTICIZER / MIGRATED ESTER OIL (DOP / DEHP / DINP / DBP) ---
        SpeciesArchetype(
            species_id="phthalate_plasticizer",
            family_id="phthalate_plasticizer",
            subclass_id="aromatic_ester_polymer",
            name_en="Ortho-Phthalate Plasticizer / Migrated Ester Layer (DOP / DINP / DBP)",
            name_vi="Chất hóa dẻo Ortho-Phthalate / Dầu Ester rỉ bề mặt (DOP / DINP / DBP)",
            family_en="Ortho-Phthalate Plasticizer (DOP/DINP)",
            family_vi="Họ Chất hóa dẻo Ortho-Phthalate (DOP / DINP)",
            subclass_en="Ortho-Disubstituted Aromatic Diester Plasticizer",
            subclass_vi="Diester Thơm thế Ortho (Chất hóa dẻo)",
            linked_basis_slots=(),
            mandatory_bands=(
                BandSpec(1716, 1742, 0.45, 3.0, "Phthalate/ester plasticizer C=O (~1726-1734 cm^-1)", "C=O Ester chất hóa dẻo (~1726–1734 cm⁻¹)"),
                BandSpec(1256, 1294, 0.30, 2.8, "Plasticizer C(=O)-O stretch (~1264-1286 cm^-1)", "Liên kết C(=O)–O chất hóa dẻo (1264–1286 cm⁻¹)"),
                BandSpec(1116, 1134, 0.16, 2.8, "Plasticizer C-O band (~1122 cm^-1)", "Đỉnh C–O đặc trưng chất hóa dẻo (~1122 cm⁻¹)", max_fwhm=42.0, is_sharp=False),
                BandSpec(1064, 1084, 0.14, 2.8, "Plasticizer ester band (~1074 cm^-1)", "Đỉnh đặc trưng chất hóa dẻo (~1074 cm⁻¹)", max_fwhm=42.0, is_sharp=False),
                BandSpec(2845, 2975, 0.18, 2.5, "Aliphatic ester alkyl chain CH2/CH3 (~2860-2960 cm^-1)", "Mạch béo alkyl CH₂/CH₃ của chất hóa dẻo (~2860–2960 cm⁻¹)"),
            ),
            supporting_bands=(
                BandSpec(736, 752, 0.05, 1.8, "Ortho-disubstituted benzene C-H wag (~744 cm^-1, DOP/DINP)", "Biến dạng vòng thơm thế ortho (~744 cm⁻¹, DOP/DINP)"),
                BandSpec(1592, 1608, 0.015, 1.5, "Ortho-phthalate aromatic doublet upper (~1600 cm^-1)", "Nhánh trên cặp vòng thơm ortho (~1600 cm⁻¹)"),
                BandSpec(1572, 1588, 0.015, 1.5, "Ortho-phthalate aromatic doublet lower (~1580 cm^-1)", "Nhánh dưới cặp vòng thơm ortho (~1580 cm⁻¹)"),
                BandSpec(1148, 1184, 0.12, 1.0, "Branched alkyl ester C-O (~1162 cm^-1)", "C–O nhánh béo (~1162 cm⁻¹)"),
                BandSpec(1018, 1048, 0.08, 0.8, "Ester/ortho-aryl in-plane (~1026-1038 cm^-1)", "Dao động khung ester/thơm (~1026–1038 cm⁻¹)"),
                BandSpec(1370, 1390, 0.10, 0.8, "Branched alkyl CH3 sym bend (~1378 cm^-1)", "Nhánh CH₃ mạch hóa dẻo (~1378 cm⁻¹)"),
                BandSpec(1452, 1474, 0.10, 0.8, "Alkyl chain CH2 scissoring (~1462 cm^-1)", "Biến dạng CH₂ mạch alkyl (~1462 cm⁻¹)"),
                BandSpec(696, 712, 0.06, 0.8, "Ortho-aryl ring deformation (~704 cm^-1)", "Biến dạng vòng ortho (~704 cm⁻¹)"),
                BandSpec(640, 662, 0.05, 0.8, "Phthalate ring/ester out-of-plane bend (~650 cm^-1)", "Biến dạng vòng/ester Phthalate (~650 cm⁻¹)"),
                BandSpec(550, 585, 0.05, 0.8, "Far-IR phthalate skeletal bend (~568 cm^-1)", "Biến dạng khung Phthalate vùng xa (~568 cm⁻¹)"),
                BandSpec(3025, 3080, 0.03, 0.8, "Aromatic =C-H stretch (~3068 cm^-1)", "Dao động =C–H vòng thơm (~3068 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(1520, 1560, 0.25, 2.2, "Amide II absent in phthalate plasticizer", "Amide II không thuộc chất hóa dẻo Phthalate"),
                BandSpec(1766, 1788, 0.25, 2.0, "1776 cm^-1 carbonate/imide C=O absent in phthalate", "Đỉnh 1776 cm⁻¹ không có ở Phthalate thuần"),
            ),
            siblings=(
                SiblingDiscriminator(
                    "pvc_plasticized",
                    "Heavily plasticized PVC on MCT (>=650 cm^-1) hides 616 cm^-1 C-Cl behind surface phthalate; wipe with hexane/methanol or measure DTGS 400 cm^-1",
                    "PVC hóa dẻo đậm đo trên MCT (≥ 650 cm⁻¹) dễ bị lớp Phthalate che lấp và cắt mù đỉnh C–Cl 616 cm⁻¹; cần đo DTGS 400 cm⁻¹ hoặc lau dung môi",
                    605, 645,
                    "Đo lại trên DTGS xuống 400 cm⁻¹ kiểm tra C–Cl 616 cm⁻¹ hoặc lau bề mặt bằng Hexane/Methanol để lộ nền nhựa PVC bên dưới.",
                    "Re-measure on DTGS to 400 cm^-1 to check 616 cm^-1 C-Cl or wipe surface with hexane/methanol to reveal underlying PVC core.",
                ),
            ),
        ),
        # --- 33. LIQUID CRYSTAL POLYMER / ALL-AROMATIC POLYESTER (LCP — VECTRA / ZENITE) ---
        SpeciesArchetype(
            species_id="lcp_aromatic_polyester",
            family_id="polyester",
            subclass_id="aromatic_ester_polymer",
            name_en="Liquid Crystal Polymer / All-Aromatic Polyester (LCP — HBA/HNA)",
            name_vi="Nhựa Tinh thể lỏng Polyester Toàn Thơm (LCP — Vectra / Zenite)",
            family_en="Polyester (LCP/PET/PBT)",
            family_vi="Họ Polyester Thơm (LCP)",
            subclass_en="All-Aromatic Liquid Crystalline Ester Polymer",
            subclass_vi="Polymer Ester Toàn Thơm Tinh thể lỏng",
            linked_basis_slots=("polyester",),
            mandatory_bands=(
                BandSpec(1724, 1752, 0.40, 3.0, "Aryl-aryl ester C=O stretch (~1736-1742 cm^-1)", "C=O Ester toàn thơm LCP (~1736–1742 cm⁻¹)"),
                BandSpec(1146, 1210, 0.55, 3.0, "Dominant aryl-O ester doublet (~1154-1202 cm^-1)", "Cặp đỉnh C–O Ester thơm rất mạnh đặc trưng LCP (1154–1202 cm⁻¹)"),
                BandSpec(1496, 1518, 0.24, 2.5, "Para-hydroxybenzoate aromatic ring (~1504-1508 cm^-1)", "Vòng thơm para-benzoate (~1506 cm⁻¹)"),
                BandSpec(1590, 1614, 0.22, 2.5, "Conjugated aromatic ring C=C (~1600 cm^-1)", "Vòng thơm liên hợp C=C (~1600 cm⁻¹)"),
            ),
            supporting_bands=(
                BandSpec(1238, 1274, 0.35, 1.5, "Aryl C(=O)-O stretch (~1256 cm^-1)", "C(=O)–O thơm (~1256 cm⁻¹)"),
                BandSpec(1040, 1084, 0.25, 1.2, "Aryl-ester C-O (~1048-1072 cm^-1)", "C–O vòng thơm (~1048–1072 cm⁻¹)"),
                BandSpec(1006, 1024, 0.20, 1.2, "Para-aryl in-plane (~1012-1016 cm^-1)", "Vòng thơm para (~1014 cm⁻¹)"),
                BandSpec(1402, 1420, 0.10, 0.8, "Aromatic skeletal (~1412 cm^-1)", "Khung vòng thơm (~1412 cm⁻¹)"),
                BandSpec(1284, 1306, 0.12, 0.8, "Aryl ester mode (~1296 cm^-1)", "Dao động ester thơm (~1296 cm⁻¹)"),
                BandSpec(716, 768, 0.14, 1.0, "Aromatic C-H out-of-plane (~722-756 cm^-1)", "C–H thơm ngoài mặt phẳng (~722–756 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(1524, 1562, 0.25, 2.2, "Amide II absent in pure LCP", "Amide II không có ở LCP thuần"),
                BandSpec(1766, 1788, 0.25, 2.0, "1776 cm^-1 carbonate/imide C=O absent in pure LCP", "Đỉnh 1776 cm⁻¹ không có ở LCP thuần"),
                BandSpec(2840, 2945, 0.45, 2.2, "Strong aliphatic CH2 chain absent in all-aromatic LCP", "Mạch béo CH₂ mạnh không tồn tại ở LCP toàn thơm"),
            ),
        ),
        # --- 34. ANHYDROUS ALUMINUM OXIDE / CORUNDUM CERAMIC (Al2O3) ---
        SpeciesArchetype(
            species_id="alumina_oxide",
            family_id="alumina_oxide",
            subclass_id="inorganic_silicate_oxide",
            name_en="Anhydrous Aluminum Oxide / Alumina Ceramic (Al2O3)",
            name_vi="Oxit Nhôm Khan / Gốm Alumina (Al₂O₃)",
            family_en="Metal Oxide Ceramic (Al2O3)",
            family_vi="Họ Oxit Kim loại Khan (Al₂O₃)",
            subclass_en="Anhydrous Inorganic Metal Oxide",
            subclass_vi="Oxit Kim loại Vô cơ Khan",
            linked_basis_slots=(),
            mandatory_bands=(
                BandSpec(640, 825, 0.55, 3.5, "Broad Al-O lattice phonon band (~650-800 cm^-1, FWHM >= 65 cm^-1)", "Dải rộng dao động mạng Al–O (~650–800 cm⁻¹)", min_fwhm=65.0),
            ),
            supporting_bands=(
                BandSpec(440, 638, 0.20, 1.5, "Far-IR Al-O octahedral mode (<640 cm^-1)", "Dao động mạng Al–O vùng xa (<640 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(3300, 3710, 0.22, 3.0, "Strong M-O-H band indicates hydrated Al(OH)3 (ATH) rather than anhydrous Al2O3", "Đỉnh O–H mạnh chỉ thị Al(OH)₃ (ATH) ngậm nước chứ không phải Al₂O₃ khan"),
                BandSpec(2840, 2970, 0.20, 2.8, "Organic C-H absent in pure Al2O3", "Liên kết C–H hữu cơ không có ở Al₂O₃ thuần"),
                BandSpec(1685, 1785, 0.18, 2.8, "Carbonyl C=O absent in pure Al2O3", "C=O không có ở Al₂O₃ thuần"),
                BandSpec(965, 1135, 0.45, 3.0, "Dominant Si-O-Si band indicates Silicate/Silica rather than Al2O3", "Dải Si–O–Si mạnh chỉ thị Silicat/Silica chứ không phải Al₂O₃"),
                BandSpec(868, 884, 0.18, 2.5, "Sharp 875 cm^-1 CO3^2- indicates CaCO3 rather than Al2O3", "Đỉnh nhọn 875 cm⁻¹ chỉ thị CaCO₃ chứ không phải Al₂O₃"),
                BandSpec(1450, 1620, 0.25, 2.8, "Organic aromatic/CH2 band absent in pure Al2O3", "Đỉnh hữu cơ 1450–1620 cm⁻¹ không có ở Al₂O₃ thuần"),
            ),
        ),
        # --- 35. UNCURED UV ACRYLATE / VINYL-ACRYLATE ADHESIVE OLIGOMER ---
        SpeciesArchetype(
            species_id="acrylate_uncured_oligomer",
            family_id="acrylic",
            subclass_id="aliphatic_ester_acrylate",
            name_en="Uncured UV Acrylate / Vinyl-Acrylate Oligomer Adhesive",
            name_vi="Keo UV Acrylate chưa đóng rắn hoàn toàn / Oligomer Vinyl-Acrylate",
            family_en="Acrylic / Methacrylate (PMMA/Acrylate)",
            family_vi="Họ Nhựa / Keo Acrylic (Acrylate / Methacrylate)",
            subclass_en="Unsaturated Aliphatic Acrylate Ester",
            subclass_vi="Ester Acrylate không no (Keo UV)",
            linked_basis_slots=("acrylic",),
            mandatory_bands=(
                BandSpec(1710, 1734, 0.40, 3.0, "Conjugated alpha,beta-unsaturated acrylate C=O (~1718-1726 cm^-1)", "C=O Ester Acrylate liên hợp chưa đóng rắn (~1718–1726 cm⁻¹)"),
                BandSpec(1145, 1192, 0.35, 3.0, "Acrylate ester C-O stretch (~1158-1174 cm^-1)", "Liên kết C–O Ester Acrylate (~1158–1174 cm⁻¹)"),
                BandSpec(1284, 1332, 0.14, 2.2, "Vinyl =C-H in-plane / acrylate C-O doublet (~1296/1320 cm^-1)", "Đỉnh đôi =C–H / C–O của liên kết đôi Acrylate (~1296/1320 cm⁻¹)"),
                BandSpec(1628, 1648, 0.12, 2.4, "Sharp vinyl C=C stretch (~1636-1640 cm^-1, residual uncured double bond)", "Đỉnh nối đôi vinyl C=C (~1638 cm⁻¹, dấu hiệu keo UV còn dư nối đôi)", max_fwhm=38.0),
            ),
            supporting_bands=(
                BandSpec(902, 920, 0.15, 0.9, "Sharp vinyl =CH2 out-of-plane wag (~910 cm^-1)", "Biến dạng =CH₂ đầu mạch vinyl (~910 cm⁻¹)", max_fwhm=30.0),
                BandSpec(984, 1006, 0.12, 0.8, "Sharp vinyl =C-H out-of-plane twist (~995 cm^-1)", "Xoắn nối đôi vinyl =C–H (~995 cm⁻¹)", max_fwhm=30.0),
                BandSpec(1402, 1426, 0.14, 0.9, "Vinyl =CH2 in-plane scissoring (~1418 cm^-1)", "Dao động kéo cắt nối đôi =CH₂ (~1418 cm⁻¹)"),
                BandSpec(3060, 3105, 0.10, 0.7, "Vinyl =CH2 asymmetric C-H stretch (~3074 cm^-1)", "C–H nối đôi vinyl =CH₂ (~3074 cm⁻¹)"),
                BandSpec(804, 822, 0.12, 0.7, "Acrylate =CH2 twist (~810 cm^-1)", "Xoắn =CH₂ đặc trưng Acrylate (~810 cm⁻¹)"),
                BandSpec(940, 965, 0.12, 0.6, "Methacrylate / oligomer =C-H wag (~950 cm^-1)", "Biến dạng =C–H của Methacrylate (~950 cm⁻¹)"),
                BandSpec(1365, 1392, 0.12, 0.6, "Aliphatic CH3 symmetric bend (~1380 cm^-1)", "Biến dạng CH₃ (~1380 cm⁻¹)"),
                BandSpec(1220, 1260, 0.14, 0.7, "Ester/ether C-O (~1236 cm^-1)", "C–O Ester/Ether (~1236 cm⁻¹)"),
                BandSpec(1065, 1105, 0.14, 0.8, "Oligomer ether/ester C-O (~1080 cm^-1)", "C–O mạch oligomer (~1080 cm⁻¹)"),
                BandSpec(1020, 1048, 0.10, 0.6, "Oligomer C-O (~1032 cm^-1)", "C–O phụ (~1032 cm⁻¹)"),
                BandSpec(1522, 1546, 0.14, 0.5, "Urethane-acrylate minor N-H bend (~1534 cm^-1)", "Liên kết N–H phụ của keo Urethane-Acrylate (~1534 cm⁻¹)"),
                BandSpec(3250, 3550, 0.12, 0.6, "Hydroxy-acrylate / urethane-acrylate O-H/N-H (~3430 cm^-1)", "Nhóm O–H/N–H của keo Hydroxy/Urethane-Acrylate (~3430 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(1524, 1562, 0.38, 2.5, "Dominant Amide II indicates Polyamide/Protein rather than acrylate oligomer", "Đỉnh Amide II quá mạnh chỉ thị Polyamide/Protein thay vì Acrylate"),
                BandSpec(1766, 1788, 0.25, 2.5, "1776 cm^-1 carbonate/imide C=O absent in acrylate", "Đỉnh 1776 cm⁻¹ không có ở Acrylate"),
                BandSpec(1496, 1518, 0.42, 2.2, "Strong para-aromatic ring 1504 cm^-1 suggests Epoxy/PC rather than pure aliphatic acrylate", "Vòng thơm 1504 cm⁻¹ mạnh gợi ý Epoxy/PC hơn là Acrylate thuần"),
            ),
            siblings=(
                SiblingDiscriminator(
                    "acrylic_methacrylate",
                    "Uncured acrylate oligomer shows sharp vinyl C=C (1638 cm^-1), 1296/1320 cm^-1, and 910/995 cm^-1 bands that vanish upon full UV/thermal cure",
                    "Keo UV Acrylate chưa đóng rắn hết còn rõ nối đôi vinyl C=C (1638 cm⁻¹), 1296/1320 và 910/995 cm⁻¹; nhựa PMMA/Acrylic đóng rắn hoàn toàn mất các đỉnh này",
                    1628, 1648,
                    "Chiếu UV bổ sung hoặc sấy nhiệt kiểm tra độ suy giảm đỉnh 1638 cm⁻¹ và 810/910 cm⁻¹ để đánh giá % đóng rắn (Degree of Conversion).",
                    "Post-cure with UV/heat and monitor disappearance of 1638 cm^-1 and 810/910 cm^-1 bands to quantify degree of conversion.",
                ),
            ),
        ),
        # --- 36. KAOLINITE / HYDROUS ALUMINOSILICATE CLAY (Al2Si2O5(OH)4) ---
        SpeciesArchetype(
            species_id="kaolin_clay",
            family_id="silicate_mineral",
            subclass_id="inorganic_silicate_oxide",
            name_en="Kaolin Clay / Hydrous Aluminosilicate (Kaolinite Al2Si2O5(OH)4)",
            name_vi="Đất sét Cao lanh / Khoáng Aluminosilicat (Kaolin Al₂Si₂O₅(OH)₄)",
            family_en="Inorganic Silicate (Kaolin/Talc/SiO2)",
            family_vi="Họ Khoáng Silicat (Kaolin / Talc / SiO₂)",
            subclass_en="Hydrous Aluminosilicate Clay Mineral",
            subclass_vi="Khoáng Sét Aluminosilicat Ngậm Hydroxyl",
            linked_basis_slots=("silicate_mineral",),
            mandatory_bands=(
                BandSpec(3678, 3710, 0.06, 2.8, "Sharp inner-surface Al-OH stretch (~3690 cm^-1)", "Đỉnh kim Al–OH bề mặt trong Kaolin (~3690 cm⁻¹)", max_fwhm=40.0),
                BandSpec(3608, 3632, 0.05, 2.6, "Sharp inner Al-OH stretch (~3620 cm^-1)", "Đỉnh kim Al–OH nội mạng Kaolin (~3620 cm⁻¹)", max_fwhm=36.0),
                BandSpec(985, 1048, 0.50, 3.2, "Strong Si-O stretching doublet (~1000 & 1028 cm^-1)", "Cặp đỉnh Si–O mạnh đặc trưng Kaolin (~1000 & 1028 cm⁻¹)"),
                BandSpec(898, 924, 0.22, 3.0, "Diagnostic Al-OH deformation (~912 cm^-1)", "Đỉnh biến dạng Al–OH đặc trưng Kaolin (~912 cm⁻¹)", max_fwhm=42.0),
            ),
            supporting_bands=(
                BandSpec(1100, 1128, 0.12, 1.5, "Apical Si-O stretch (~1114 cm^-1)", "Si–O đỉnh chóp (~1114 cm⁻¹)"),
                BandSpec(742, 802, 0.08, 1.4, "Al-O-Si skeletal (~750 & 792 cm^-1)", "Khung Al–O–Si (~750 & 792 cm⁻¹)"),
                BandSpec(632, 702, 0.10, 1.2, "Si-O / Al-OH libration (~644-690 cm^-1)", "Dao động khung Kaolin (~644–690 cm⁻¹)"),
                BandSpec(520, 560, 0.14, 1.4, "Si-O-Al bending (~538 cm^-1)", "Biến dạng Si–O–Al (~538 cm⁻¹)"),
                BandSpec(450, 490, 0.12, 1.2, "Si-O-Si bending (~470 cm^-1)", "Biến dạng Si–O–Si (~470 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(1252, 1268, 0.18, 3.0, "Sharp 1260 cm^-1 Si-CH3 indicates Silicone PDMS", "Đỉnh nhọn 1260 cm⁻¹ chỉ thị Silicone PDMS"),
                BandSpec(2840, 2970, 0.25, 2.5, "Strong organic C-H absent in pure Kaolin clay", "C–H hữu cơ mạnh không thuộc Kaolin thuần"),
                BandSpec(1695, 1785, 0.20, 2.5, "Strong C=O absent in pure Kaolin clay", "C=O mạnh không có ở Kaolin thuần"),
                BandSpec(1450, 1615, 0.25, 2.8, "Organic aromatic/CH2 band absent in pure Kaolin clay", "Đỉnh vòng thơm / CH₂ hữu cơ không thuộc Kaolin thuần"),
            ),
        ),
        # --- 37. STARCH / SUCROSE / AMORPHOUS CARBOHYDRATE ---
        SpeciesArchetype(
            species_id="carbohydrate_starch_sugar",
            family_id="cellulose_fiber",
            subclass_id="polysaccharide_bio",
            name_en="Carbohydrate / Starch / Sucrose / Amorphous Polysaccharide",
            name_vi="Tinh bột / Đường / Carbohydrate Sinh học (Starch / Sucrose)",
            family_en="Cellulose / Carbohydrate (Paper/Starch/Sugar)",
            family_vi="Họ Cellulose / Carbohydrate (Giấy / Tinh bột / Đường)",
            subclass_en="Polysaccharide / Disaccharide Carbohydrate",
            subclass_vi="Carbohydrate / Tinh bột / Đường",
            linked_basis_slots=(),
            mandatory_bands=(
                BandSpec(3210, 3510, 0.25, 2.8, "Broad hydrogen-bonded carbohydrate O-H (~3340-3450 cm^-1)", "Dải rộng O–H của Tinh bột / Đường (~3340–3450 cm⁻¹)"),
                BandSpec(1000, 1082, 0.45, 3.5, "Dominant glycosidic C-O / C-O-C peak maximum (~1022-1078 cm^-1, below PVA 1094 cm^-1)", "Đỉnh cực đại C–O / C–O–C đường glycoside (~1022–1078 cm⁻¹, thấp hơn đỉnh 1094 cm⁻¹ của PVA)", is_sharp=True),
                BandSpec(2870, 2950, 0.10, 1.8, "Sugar ring C-H stretch (~2920 cm^-1)", "C–H vòng đường (~2920 cm⁻¹)"),
            ),
            supporting_bands=(
                BandSpec(982, 1008, 0.18, 2.2, "Alpha-glycosidic starch/sucrose ring mode (~994 cm^-1)", "Dao động vòng alpha-glycoside đặc trưng Tinh bột/Đường (~994 cm⁻¹)"),
                BandSpec(912, 942, 0.10, 1.8, "Alpha-1,4 glycosidic linkage (~926 cm^-1)", "Liên kết alpha-1,4 glycoside (~926 cm⁻¹)"),
                BandSpec(1124, 1168, 0.14, 1.4, "Glycosidic bridge C-O-C (~1136-1154 cm^-1)", "Cầu glycoside C–O–C (~1136–1154 cm⁻¹)"),
                BandSpec(1340, 1435, 0.10, 1.0, "CH2 / O-H bend (~1410-1424 cm^-1)", "Biến dạng CH₂ / O–H (~1410–1424 cm⁻¹)"),
                BandSpec(835, 875, 0.08, 1.0, "Alpha-anomeric C-H (~850 cm^-1)", "C–H đồng phân alpha (~850 cm⁻¹)"),
                BandSpec(1622, 1660, 0.08, 0.8, "Bound moisture H-O-H (~1640 cm^-1)", "Ẩm hấp phụ H–O–H (~1640 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(1252, 1268, 0.25, 2.5, "Sharp 1260 cm^-1 Si-CH3 indicates Silicone", "Đỉnh nhọn 1260 cm⁻¹ chỉ thị Silicone"),
                BandSpec(1705, 1785, 0.28, 2.2, "Strong C=O indicates ester/lipid component mixed with carbohydrate", "C=O mạnh gợi ý hỗn hợp chứa Ester/Chất béo cùng Carbohydrate"),
                BandSpec(1520, 1566, 0.24, 2.2, "Amide II indicates Protein/Polyamide mixed with carbohydrate", "Đỉnh Amide II chỉ thị có Protein/Polyamide trộn cùng Carbohydrate"),
            ),
            siblings=(
                SiblingDiscriminator(
                    "cellulose_polysaccharide",
                    "Starch/sucrose displays strong alpha-glycosidic bands at 994 & 926 cm^-1 and broad C-O up to 1078 cm^-1; crystalline cellulose shows beta-glycosidic 898 cm^-1 and 1430/1160/1030 cm^-1",
                    "Tinh bột/Đường có đỉnh alpha-glycoside 994 & 926 cm⁻¹ và C–O lên tới 1078 cm⁻¹; Cellulose kết tinh có đỉnh beta-glycoside 898 cm⁻¹ và 1430/1160/1030 cm⁻¹",
                    982, 1008,
                    "Kiểm tra độ tan trong nước ấm hoặc soi kính hiển vi phân cực (sợi giấy Cellulose không tan nước; đường/tinh bột tan hoặc trương nở).",
                    "Check warm-water solubility or polarized microscopy (cellulose fibers remain insoluble; sugars/starches dissolve or gelatinize).",
                ),
            ),
        ),
        # --- 38. SHORT-CHAIN ORGANIC CARBOXYLATE SALT / WATER-SOLUBLE FLUX RESIDUE ---
        SpeciesArchetype(
            species_id="organic_carboxylate_salt",
            family_id="metal_carboxylate",
            subclass_id="organic_salt_additive",
            name_en="Short-Chain Organic Carboxylate Salt / Flux Residue (Citrate / Acetate / Formate)",
            name_vi="Muối Carboxylate Hữu cơ mạch ngắn / Cặn Flux (Citrate / Acetate / Formate)",
            family_en="Metal Carboxylate / Organic Salt",
            family_vi="Họ Muối Carboxylate / Cặn Flux Hữu cơ",
            subclass_en="Short-Chain Carboxylate Salt",
            subclass_vi="Muối Axit Hữu cơ Carboxylate",
            linked_basis_slots=(),
            mandatory_bands=(
                BandSpec(1578, 1632, 0.45, 3.5, "Strong asymmetric carboxylate COO- stretch (~1582-1622 cm^-1)", "Dao động bất đối xứng muối Carboxylate COO⁻ rất mạnh (~1582–1622 cm⁻¹)"),
                BandSpec(1386, 1424, 0.30, 3.2, "Strong symmetric carboxylate COO- stretch (~1406 cm^-1)", "Dao động đối xứng muối Carboxylate COO⁻ mạnh (~1406 cm⁻¹)"),
                BandSpec(1326, 1368, 0.18, 2.2, "Carboxylate skeletal / C-H bend (~1348 cm^-1)", "Dao động khung muối hữu cơ (~1348 cm⁻¹)"),
            ),
            supporting_bands=(
                BandSpec(3200, 3540, 0.18, 1.4, "Hydrate / alpha-hydroxy O-H stretch (~3454 cm^-1)", "Nhóm O–H muối ngậm nước / hydroxy-carboxylate (~3454 cm⁻¹)"),
                BandSpec(1010, 1132, 0.18, 1.2, "Hydroxy-carboxylate C-O stretch (~1024-1116 cm^-1)", "Liên kết C–O của muối Citrate/Tartrate (~1024–1116 cm⁻¹)"),
                BandSpec(820, 865, 0.08, 1.0, "COO- scissoring (~845 cm^-1)", "Biến dạng góc COO⁻ (~845 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(1695, 1785, 0.28, 2.5, "Strong neutral C=O absent in ionized carboxylate salt", "Đỉnh C=O mạnh không có ở muối Carboxylate trung hòa"),
                BandSpec(1642, 1676, 0.28, 2.6, "Amide I (~1655 cm^-1) indicates Protein/Polyamide rather than carboxylate salt", "Đỉnh Amide I (~1655 cm⁻¹) chỉ thị Protein/Polyamide thay vì muối Carboxylate"),
                BandSpec(2890, 2945, 0.40, 2.4, "Strong long-chain CH2 (~2918 cm^-1) indicates Metal Stearate rather than short-chain carboxylate salt", "Mạch dài CH₂ ~2918 cm⁻¹ chỉ thị muối Stearate thay vì muối hữu cơ mạch ngắn"),
                BandSpec(1520, 1560, 0.28, 2.5, "Amide II (~1540 cm^-1) indicates Polyamide/Protein rather than carboxylate salt", "Đỉnh Amide II ~1540 cm⁻¹ chỉ thị Polyamide/Protein"),
                BandSpec(1488, 1518, 0.28, 2.4, "Para-aromatic ring (~1504 cm^-1) absent in aliphatic carboxylate salt", "Vòng thơm 1504 cm⁻¹ không có ở muối hữu cơ mạch hở"),
                BandSpec(1460, 1488, 0.35, 2.8, "Strong aromatic ring stretch (~1470 cm^-1, e.g. PPS) absent in short-chain carboxylate salt", "Đỉnh vòng thơm ~1470 cm⁻¹ (như PPS) không có ở muối Carboxylate mạch ngắn"),
                BandSpec(795, 826, 0.35, 3.0, "Strong para-aromatic C-H out-of-plane (~812 cm^-1, e.g. PPS) absent in short-chain carboxylate salt", "Đỉnh C–H vòng thơm para ~812 cm⁻¹ (như PPS) không có ở muối Carboxylate mạch ngắn"),
            ),
        ),
        # --- 39. BARIUM SULFATE / BARITE (BaSO4) ---
        SpeciesArchetype(
            species_id="barium_sulfate_barite",
            family_id="inorganic_sulfate",
            subclass_id="inorganic_sulfate_phosphate",
            name_en="Barium Sulfate Mineral Filler (BaSO4 / Barite)",
            name_vi="Khoáng Bari Sunfat (BaSO₄ / Barite — Bột độn tỷ trọng cao)",
            family_en="Inorganic Sulfate (BaSO4 / CaSO4)",
            family_vi="Họ Khoáng Sunfat Vô cơ (BaSO₄ / CaSO₄)",
            subclass_en="Inorganic Sulfate Mineral",
            subclass_vi="Muối Khoáng Vô cơ Sunfat (SO₄²⁻)",
            linked_basis_slots=(),
            mandatory_bands=(
                BandSpec(1055, 1140, 0.60, 3.4, "Dominant SO4^2- v3 asymmetric stretch (~1072-1120 cm^-1)", "Dải mạnh nhất SO₄²⁻ bất đối xứng (~1072–1120 cm⁻¹)"),
                BandSpec(1165, 1212, 0.28, 2.8, "Upper SO4^2- v3 split component (~1178-1196 cm^-1)", "Nhánh tách trên SO₄²⁻ (~1178–1196 cm⁻¹)"),
                BandSpec(974, 994, 0.10, 2.6, "Sharp symmetric SO4^2- v1 mode (~983 cm^-1, diagnostic Barite)", "Đỉnh kim đối xứng SO₄²⁻ (~983 cm⁻¹, chỉ thị Barite BaSO₄)", max_fwhm=28.0, is_sharp=True),
                BandSpec(595, 650, 0.22, 3.0, "Sharp SO4^2- v4 bending doublet (~608 & 636 cm^-1)", "Đỉnh đôi biến dạng sắc nét SO₄²⁻ (~608 & 636 cm⁻¹)"),
            ),
            supporting_bands=(
                BandSpec(625, 650, 0.16, 1.5, "Upper SO4^2- v4 component (~636 cm^-1)", "Nhánh trên SO₄²⁻ v₄ (~636 cm⁻¹)"),
                BandSpec(595, 622, 0.18, 1.5, "Lower SO4^2- v4 component (~608 cm^-1)", "Nhánh dưới SO₄²⁻ v₄ (~608 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(2840, 2970, 0.22, 2.8, "Organic C-H absent in pure Barite BaSO4", "C–H hữu cơ không có ở bột BaSO₄ thuần"),
                BandSpec(1695, 1785, 0.20, 2.8, "Carbonyl C=O absent in pure Barite BaSO4", "C=O không có ở bột BaSO₄ thuần"),
                BandSpec(3250, 3650, 0.25, 2.4, "Strong hydrate O-H indicates Gypsum/hydrated sulfate rather than anhydrous BaSO4", "Dải O–H nước kết tinh mạnh chỉ thị Thạch cao/Sunfat ngậm nước thay vì BaSO₄ khan"),
                BandSpec(1600, 1695, 0.22, 2.4, "Hydrate H-O-H bend (~1620-1684 cm^-1) indicates Gypsum rather than anhydrous BaSO4", "Đỉnh H–O–H nước kết tinh chỉ thị Thạch cao thay vì BaSO₄ khan"),
                BandSpec(1252, 1268, 0.20, 2.8, "Sharp 1260 cm^-1 Si-CH3 indicates Silicone PDMS", "Đỉnh nhọn 1260 cm⁻¹ chỉ thị Silicone PDMS"),
                BandSpec(1465, 1525, 0.22, 2.8, "Aromatic ring absent in inorganic BaSO4", "Vòng thơm không thuộc khoáng vô cơ BaSO₄"),
            ),
        ),
        # --- 40. CALCIUM SULFATE / GYPSUM / HYDRATED INORGANIC SULFATE (CaSO4·2H2O) ---
        SpeciesArchetype(
            species_id="calcium_sulfate_gypsum",
            family_id="inorganic_sulfate",
            subclass_id="inorganic_sulfate_phosphate",
            name_en="Calcium Sulfate / Gypsum / Hydrated Sulfate Mineral (CaSO4·2H2O)",
            name_vi="Khoáng Thạch cao / Sunfat Ngậm nước (CaSO₄·2H₂O / Muối Sunfat Hydrat)",
            family_en="Inorganic Sulfate (BaSO4 / CaSO4)",
            family_vi="Họ Khoáng Sunfat Vô cơ (CaSO₄ / BaSO₄)",
            subclass_en="Hydrated Inorganic Sulfate Mineral",
            subclass_vi="Muối Khoáng Vô cơ Sunfat Ngậm nước",
            linked_basis_slots=(),
            mandatory_bands=(
                BandSpec(1090, 1175, 0.55, 3.4, "Strong SO4^2- v3 asymmetric stretch (~1112-1145 cm^-1)", "Dải mạnh SO₄²⁻ bất đối xứng (~1112–1145 cm⁻¹)"),
                BandSpec(3380, 3580, 0.35, 3.0, "Crystalline hydrate O-H stretch (~3405-3545 cm^-1)", "Dải O–H nước kết tinh của muối Sunfat ngậm nước (~3405–3545 cm⁻¹)"),
                BandSpec(1612, 1690, 0.16, 3.0, "Crystalline hydrate H-O-H bending (~1621-1684 cm^-1)", "Đỉnh biến dạng nước kết tinh H–O–H (~1621–1684 cm⁻¹)"),
                BandSpec(656, 682, 0.14, 3.0, "Sharp SO4^2- v4 upper bending (~669 cm^-1, mandatory Gypsum discriminator)", "Đỉnh biến dạng sắc nét SO₄²⁻ nhánh trên (~669 cm⁻¹, tiêu chuẩn bắt buộc phân biệt Thạch cao)", max_fwhm=45.0),
            ),
            supporting_bands=(
                BandSpec(592, 622, 0.14, 1.8, "SO4^2- v4 lower bending (~602 cm^-1)", "Biến dạng SO₄²⁻ nhánh dưới (~602 cm⁻¹)"),
                BandSpec(1672, 1694, 0.08, 1.2, "Second Gypsum H-O-H bend (~1684 cm^-1)", "Đỉnh nước kết tinh thứ hai của Thạch cao (~1684 cm⁻¹)"),
                BandSpec(995, 1020, 0.08, 1.0, "Weak SO4^2- v1 symmetric mode (~1006 cm^-1)", "Dao động đối xứng SO₄²⁻ (~1006 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(712, 775, 0.22, 2.8, "Strong 725-770 cm^-1 Al-O lattice band indicates hydrated alumina/boehmite rather than Gypsum", "Đỉnh mạng Al–O 725–770 cm⁻¹ chỉ thị nhôm hydroxit/boehmite thay vì Thạch cao"),
                BandSpec(2840, 2970, 0.22, 2.8, "Organic C-H absent in pure hydrated sulfate", "C–H hữu cơ không có ở muối Sunfat ngậm nước thuần"),
                BandSpec(1705, 1785, 0.20, 2.8, "Carbonyl C=O absent in pure hydrated sulfate", "C=O không có ở muối Sunfat ngậm nước thuần"),
                BandSpec(1515, 1565, 0.22, 2.8, "Amide II absent in inorganic sulfate", "Amide II không có ở muối Sunfat vô cơ"),
                BandSpec(1470, 1515, 0.22, 2.8, "Aromatic ring absent in inorganic sulfate", "Vòng thơm không có ở muối Sunfat vô cơ"),
                BandSpec(1252, 1268, 0.20, 2.8, "Sharp 1260 cm^-1 Si-CH3 indicates Silicone PDMS", "Đỉnh nhọn 1260 cm⁻¹ chỉ thị Silicone PDMS"),
            ),
        ),
        # --- 41. CALCIUM PHOSPHATE / HYDROXYAPATITE (Ca3(PO4)2 / Ca10(PO4)6(OH)2) ---
        SpeciesArchetype(
            species_id="calcium_phosphate_apatite",
            family_id="inorganic_phosphate",
            subclass_id="inorganic_sulfate_phosphate",
            name_en="Calcium Phosphate / Hydroxyapatite Mineral (Ca3(PO4)2)",
            name_vi="Khoáng Canxi Phốt-phát / Hydroxyapatite (Ca₃(PO₄)₂)",
            family_en="Inorganic Phosphate (Ca3(PO4)2 / Apatite)",
            family_vi="Họ Khoáng Phốt-phát Vô cơ (Ca₃(PO₄)₂ / Apatite)",
            subclass_en="Inorganic Orthophosphate Mineral",
            subclass_vi="Muối Khoáng Vô cơ Phốt-phát (PO₄³⁻)",
            linked_basis_slots=(),
            mandatory_bands=(
                BandSpec(1010, 1072, 0.60, 3.5, "Dominant PO4^3- v3 asymmetric stretch (~1028-1048 cm^-1)", "Dải mạnh nhất PO₄³⁻ bất đối xứng (~1028–1048 cm⁻¹)"),
                BandSpec(592, 622, 0.20, 3.0, "Sharp PO4^3- v4 upper bend (~602 cm^-1)", "Đỉnh biến dạng PO₄³⁻ nhánh trên (~602 cm⁻¹)", max_fwhm=38.0),
                BandSpec(552, 582, 0.22, 3.0, "Sharp PO4^3- v4 lower bend (~564 cm^-1)", "Đỉnh biến dạng PO₄³⁻ nhánh dưới (~564 cm⁻¹)", max_fwhm=38.0),
            ),
            supporting_bands=(
                BandSpec(1078, 1112, 0.22, 1.5, "PO4^3- v3 upper shoulder (~1092 cm^-1)", "Vai cao tần PO₄³⁻ (~1092 cm⁻¹)"),
                BandSpec(950, 976, 0.08, 1.8, "Sharp symmetric PO4^3- v1 stretch (~962 cm^-1)", "Đỉnh đối xứng PO₄³⁻ (~962 cm⁻¹)"),
                BandSpec(3555, 3585, 0.05, 1.4, "Hydroxyapatite structural OH stretch (~3572 cm^-1)", "Nhóm O–H mạng Hydroxyapatite (~3572 cm⁻¹)"),
                BandSpec(622, 642, 0.08, 1.0, "Hydroxyapatite OH libration (~632 cm^-1)", "Dao động lắc O–H Hydroxyapatite (~632 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(2840, 2970, 0.22, 2.8, "Organic C-H absent in pure inorganic phosphate", "C–H hữu cơ không có ở muối Phốt-phát thuần"),
                BandSpec(1695, 1785, 0.20, 2.8, "Carbonyl C=O absent in pure inorganic phosphate", "C=O không có ở muối Phốt-phát thuần"),
                BandSpec(1252, 1268, 0.20, 2.8, "Sharp 1260 cm^-1 Si-CH3 indicates Silicone PDMS", "Đỉnh nhọn 1260 cm⁻¹ chỉ thị Silicone PDMS"),
                BandSpec(1470, 1520, 0.22, 2.8, "Aromatic ring absent in inorganic phosphate", "Vòng thơm không có ở muối Phốt-phát vô cơ"),
                BandSpec(3660, 3710, 0.10, 2.6, "Sharp Mg-OH/Al-OH (3676-3698 cm^-1) indicates Talc/Kaolin/Brucite rather than phosphate", "Đỉnh kim 3676–3698 cm⁻¹ chỉ thị Talc/Kaolin/Brucite thay vì Phốt-phát"),
                BandSpec(785, 818, 0.12, 2.6, "SiO2 800 cm^-1 mode indicates Silica/Quartz rather than phosphate", "Đỉnh 800 cm⁻¹ chỉ thị Silica/Thạch anh thay vì Phốt-phát"),
            ),
        ),
        # --- 42. TALC / MAGNESIUM SILICATE (Mg3Si4O10(OH)2) ---
        SpeciesArchetype(
            species_id="talc_magnesium_silicate",
            family_id="silicate_mineral",
            subclass_id="inorganic_silicate_oxide",
            name_en="Talc / Hydrous Magnesium Silicate (Mg3Si4O10(OH)2)",
            name_vi="Bột Tan Talc / Silicat Magiê (Mg₃Si₄O₁₀(OH)₂)",
            family_en="Inorganic Silicate (Talc/SiO2/Kaolin)",
            family_vi="Họ Khoáng Silicat (Talc / SiO₂ / Kaolin)",
            subclass_en="Phyllosilicate Mineral (Talc)",
            subclass_vi="Khoáng Silicat Lớp (Bột Tan Talc)",
            linked_basis_slots=("silicate_mineral",),
            mandatory_bands=(
                BandSpec(3665, 3688, 0.05, 3.2, "Razor-sharp structural Mg3-OH stretch (~3676 cm^-1, textbook Talc)", "Đỉnh kim Mg₃–OH cực nhọn (~3676 cm⁻¹, dấu vân tay của Bột Tan Talc)", max_fwhm=28.0, is_sharp=True),
                BandSpec(995, 1040, 0.65, 3.4, "Dominant phyllosilicate Si-O-Si stretch (~1014-1020 cm^-1)", "Dải mạnh nhất Si–O–Si của Bột Tan Talc (~1018 cm⁻¹)"),
                BandSpec(660, 682, 0.18, 3.2, "Sharp Si-O-Mg / OH libration (~670 cm^-1)", "Đỉnh sắc nét Si–O–Mg đặc trưng Bột Tan Talc (~670 cm⁻¹)", max_fwhm=40.0),
            ),
            supporting_bands=(
                BandSpec(445, 482, 0.14, 1.8, "Si-O-Si bending (~465 cm^-1)", "Biến dạng Si–O–Si (~465 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(3608, 3632, 0.08, 2.8, "Inner Al-OH 3620 cm^-1 indicates Kaolin clay rather than Talc", "Đỉnh 3620 cm⁻¹ chỉ thị đất sét Kaolin thay vì Bột Tan Talc"),
                BandSpec(900, 924, 0.18, 2.8, "Al-OH bend 912 cm^-1 indicates Kaolin clay rather than Talc", "Đỉnh 912 cm⁻¹ chỉ thị đất sét Kaolin thay vì Bột Tan Talc"),
                BandSpec(1252, 1268, 0.18, 3.0, "Sharp 1260 cm^-1 Si-CH3 indicates Silicone PDMS", "Đỉnh nhọn 1260 cm⁻¹ chỉ thị Silicone PDMS"),
                BandSpec(2840, 2970, 0.25, 2.5, "Strong organic C-H absent in pure Talc", "C–H hữu cơ mạnh không thuộc Talc thuần"),
                BandSpec(1695, 1785, 0.20, 2.5, "Carbonyl C=O absent in pure Talc", "C=O không có ở Talc thuần"),
                BandSpec(1450, 1615, 0.25, 2.8, "Organic aromatic/CH2 band absent in pure Talc", "Đỉnh vòng thơm / CH₂ không có ở Talc thuần"),
            ),
        ),
        # --- 43. CRYSTALLINE QUARTZ / ALPHA-SILICA (alpha-SiO2) ---
        SpeciesArchetype(
            species_id="quartz_crystalline_silica",
            family_id="silicate_mineral",
            subclass_id="inorganic_silicate_oxide",
            name_en="Crystalline Alpha-Quartz Silica (α-SiO2)",
            name_vi="Thạch anh Tinh thể (α-SiO₂ — Cát / Bột Thạch anh)",
            family_en="Inorganic Silicate (Quartz/SiO2/Talc)",
            family_vi="Họ Khoáng Silicat (Thạch anh / SiO₂ / Talc)",
            subclass_en="Crystalline Tectosilicate Mineral",
            subclass_vi="Khoáng Silicat Tinh thể (Thạch anh α-SiO₂)",
            linked_basis_slots=("silicate_mineral",),
            mandatory_bands=(
                BandSpec(1055, 1118, 0.65, 3.4, "Dominant Si-O-Si asymmetric stretch (~1080-1095 cm^-1)", "Dải mạnh nhất Si–O–Si của Thạch anh (~1084 cm⁻¹)"),
                BandSpec(790, 810, 0.14, 3.0, "Quartz symmetric Si-O-Si doublet upper (~798 cm^-1)", "Nhánh trên cặp đỉnh đôi đặc trưng Thạch anh (~798 cm⁻¹)", max_fwhm=28.0, is_sharp=True),
                BandSpec(768, 788, 0.12, 3.0, "Quartz symmetric Si-O-Si doublet lower (~779 cm^-1)", "Nhánh dưới cặp đỉnh đôi đặc trưng Thạch anh (~779 cm⁻¹)", max_fwhm=28.0, is_sharp=True),
            ),
            supporting_bands=(
                BandSpec(686, 704, 0.08, 2.0, "Sharp crystalline Quartz Si-O bend (~695 cm^-1)", "Đỉnh tinh thể Thạch anh (~695 cm⁻¹)", max_fwhm=24.0),
                BandSpec(1145, 1185, 0.18, 1.4, "Quartz Si-O upper shoulder (~1165 cm^-1)", "Vai cao tần Si–O Thạch anh (~1165 cm⁻¹)"),
                BandSpec(450, 525, 0.18, 1.4, "Far-IR Si-O-Si bending (~462 & 512 cm^-1)", "Biến dạng Si–O–Si vùng xa (~462 & 512 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(1252, 1268, 0.18, 3.0, "Sharp 1260 cm^-1 Si-CH3 indicates Silicone PDMS", "Đỉnh nhọn 1260 cm⁻¹ chỉ thị Silicone PDMS"),
                BandSpec(2840, 2970, 0.22, 2.8, "Strong organic C-H absent in pure Quartz", "C–H hữu cơ mạnh không thuộc Thạch anh thuần"),
                BandSpec(1695, 1785, 0.20, 2.8, "Carbonyl C=O absent in pure Quartz", "C=O không có ở Thạch anh thuần"),
                BandSpec(1450, 1615, 0.22, 2.8, "Organic aromatic/CH2 band absent in pure Quartz", "Đỉnh vòng thơm / CH₂ không có ở Thạch anh thuần"),
                BandSpec(3660, 3710, 0.10, 2.6, "Sharp Mg-OH/Al-OH indicates Talc/Kaolin rather than Quartz", "Đỉnh kim O–H 3676–3698 cm⁻¹ chỉ thị Talc/Kaolin thay vì Thạch anh"),
            ),
        ),
        # --- 44. DOLOMITE / CALCIUM MAGNESIUM CARBONATE (CaMg(CO3)2) ---
        SpeciesArchetype(
            species_id="dolomite_magnesium_carbonate",
            family_id="carbonate_caco3",
            subclass_id="inorganic_carbonate",
            name_en="Dolomite / Calcium Magnesium Carbonate (CaMg(CO3)2)",
            name_vi="Khoáng Đô-lô-mít / Cacbonat Canxi–Magiê (CaMg(CO₃)₂)",
            family_en="Carbonate Mineral (Dolomite/CaCO3)",
            family_vi="Họ Khoáng Cacbonat (Dolomite / CaCO₃)",
            subclass_en="Inorganic Carbonate Salt",
            subclass_vi="Muối Khoáng Vô cơ Cacbonat",
            linked_basis_slots=("carbonate_caco3",),
            mandatory_bands=(
                BandSpec(1400, 1495, 0.50, 3.0, "Broad CO3^2- v3 asymmetric stretch (~1435-1455 cm^-1)", "Dải rộng CO₃²⁻ bất đối xứng của Dolomite (~1440 cm⁻¹)"),
                BandSpec(874, 890, 0.20, 3.4, "Sharp Dolomite CO3^2- v2 bend (~880 cm^-1)", "Đỉnh kim CO₃²⁻ v₂ của Dolomite (~880 cm⁻¹)", max_fwhm=28.0, is_sharp=True),
                BandSpec(722, 738, 0.08, 3.2, "Sharp Dolomite CO3^2- v4 bend (~728 cm^-1, blue-shifted vs Calcite 712)", "Đỉnh kim CO₃²⁻ v₄ của Dolomite (~728 cm⁻¹, cao hơn Calcite 712 cm⁻¹)", max_fwhm=24.0, is_sharp=True),
            ),
            supporting_bands=(
                BandSpec(1810, 1830, 0.03, 0.8, "Carbonate combination overtone (~1820 cm^-1)", "Đỉnh hòa âm Cacbonat (~1820 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(704, 718, 0.10, 2.4, "712 cm^-1 v4 bend indicates Calcite CaCO3 rather than Dolomite (728 cm^-1)", "Đỉnh 712 cm⁻¹ chỉ thị Calcite CaCO₃ thay vì Dolomite (728 cm⁻¹)"),
                BandSpec(2840, 2970, 0.25, 2.5, "Strong organic C-H absent in pure Dolomite", "C–H hữu cơ mạnh không thuộc khoáng Dolomite thuần"),
                BandSpec(1695, 1785, 0.25, 2.5, "Carbonyl C=O absent in pure Dolomite", "C=O không có ở khoáng Dolomite thuần"),
            ),
            siblings=(
                SiblingDiscriminator(
                    "calcium_carbonate_caco3",
                    "Dolomite shows Mg-shifted CO3^2- v4 at 728 cm^-1 and v2 at 880 cm^-1; Calcite CaCO3 shows 712 cm^-1 and 875 cm^-1",
                    "Dolomite có đỉnh CO₃²⁻ v₄ dịch lên 728 cm⁻¹ và v₂ tại 880 cm⁻¹; Calcite CaCO₃ nằm tại 712 cm⁻¹ và 875 cm⁻¹",
                    722, 738,
                    "Xác nhận hàm lượng Mg/Ca bằng SEM-EDS hoặc XRF để phân biệt chính xác Dolomite vs Calcite.",
                    "Confirm Mg/Ca ratio via SEM-EDS or XRF to separate Dolomite from Calcite.",
                ),
            ),
        ),
        # --- 45. BASIC MAGNESIUM CARBONATE / HYDROMAGNESITE / ARAGONITE ---
        SpeciesArchetype(
            species_id="basic_magnesium_carbonate_aragonite",
            family_id="carbonate_caco3",
            subclass_id="inorganic_carbonate",
            name_en="Basic Magnesium Carbonate / Hydromagnesite / Aragonite (4MgCO3·Mg(OH)2·4H2O)",
            name_vi="Cacbonat Magiê Kiềm / Hydromagnesite / Aragonite (4MgCO₃·Mg(OH)₂·4H₂O)",
            family_en="Carbonate Mineral (Hydromagnesite/Aragonite)",
            family_vi="Họ Khoáng Cacbonat (Hydromagnesite / Aragonite / CaCO₃)",
            subclass_en="Basic / Orthorhombic Inorganic Carbonate",
            subclass_vi="Muối Khoáng Cacbonat Kiềm / Đa hình Aragonite",
            linked_basis_slots=("carbonate_caco3",),
            mandatory_bands=(
                BandSpec(1462, 1502, 0.40, 3.0, "Split CO3^2- v3 upper doublet (~1480-1492 cm^-1)", "Nhánh trên cặp tách đôi CO₃²⁻ v₃ (~1480–1492 cm⁻¹)"),
                BandSpec(1405, 1445, 0.40, 3.0, "Split CO3^2- v3 lower doublet (~1420-1432 cm^-1)", "Nhánh dưới cặp tách đôi CO₃²⁻ v₃ (~1420–1432 cm⁻¹)"),
                BandSpec(844, 864, 0.10, 3.4, "Sharp CO3^2- v2 bend (~854 cm^-1, Hydromagnesite/Aragonite)", "Đỉnh kim CO₃²⁻ v₂ đặc trưng Hydromagnesite/Aragonite (~854 cm⁻¹)", max_fwhm=28.0, is_sharp=True),
                BandSpec(694, 718, 0.08, 2.4, "CO3^2- v4 in-plane bend (~700-712 cm^-1)", "Biến dạng CO₃²⁻ v₄ trong mặt phẳng (~700–712 cm⁻¹)"),
            ),
            supporting_bands=(
                BandSpec(3635, 3710, 0.08, 1.8, "Sharp Mg-OH stretch (~3648 / 3698 cm^-1, Hydromagnesite)", "Đỉnh kim Mg–OH của Hydromagnesite (~3648 / 3698 cm⁻¹)"),
                BandSpec(3380, 3540, 0.10, 1.2, "Hydrate O-H stretch (~3446 cm^-1)", "Nước kết tinh O–H (~3446 cm⁻¹)"),
                BandSpec(785, 815, 0.08, 1.0, "Basic carbonate OH/CO3 libration (~796-800 cm^-1)", "Dao động khung Cacbonat kiềm (~796–800 cm⁻¹)"),
                BandSpec(650, 675, 0.08, 1.0, "Mg-O / carbonate lattice bend (~662 cm^-1)", "Dao động mạng Mg–O (~662 cm⁻¹)"),
                BandSpec(1075, 1130, 0.06, 0.8, "Symmetric CO3^2- v1 mode (~1083-1118 cm^-1)", "Dao động đối xứng CO₃²⁻ v₁ (~1083–1118 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(2840, 2970, 0.22, 2.8, "Organic C-H absent in pure basic magnesium carbonate", "C–H hữu cơ không có ở Cacbonat kiềm thuần"),
                BandSpec(1695, 1785, 0.22, 2.8, "Carbonyl C=O absent in pure basic magnesium carbonate", "C=O không có ở Cacbonat kiềm thuần"),
                BandSpec(1580, 1625, 0.22, 2.5, "Aromatic 1600 cm^-1 absent in pure basic magnesium carbonate", "Vòng thơm 1600 cm⁻¹ không có ở Cacbonat kiềm thuần"),
            ),
        ),
        # --- 46. SODIUM / POTASSIUM BICARBONATE (NaHCO3 / KHCO3) ---
        SpeciesArchetype(
            species_id="sodium_bicarbonate",
            family_id="inorganic_bicarbonate",
            subclass_id="inorganic_carbonate",
            name_en="Sodium / Potassium Bicarbonate Salt (NaHCO3 / Baking Soda)",
            name_vi="Muối Natri Bicacbonat (NaHCO₃ / Baking Soda — Cặn muối kiềm)",
            family_en="Inorganic Bicarbonate (NaHCO3/KHCO3)",
            family_vi="Họ Muối Bicacbonat Vô cơ (NaHCO₃ / KHCO₃)",
            subclass_en="Inorganic Bicarbonate Salt",
            subclass_vi="Muối Khoáng Vô cơ Bicacbonat (HCO₃⁻)",
            linked_basis_slots=(),
            mandatory_bands=(
                BandSpec(1600, 1675, 0.40, 3.0, "Bicarbonate C=O / asym CO2 stretch (~1615-1660 cm^-1)", "Dao động C=O bất đối xứng của Bicacbonat HCO₃⁻ (~1615–1660 cm⁻¹)"),
                BandSpec(1285, 1418, 0.35, 2.8, "Bicarbonate C-OH bend / sym CO2 stretch (~1300-1405 cm^-1)", "Dao động C–OH / CO₂ đối xứng của Bicacbonat (~1300–1405 cm⁻¹)"),
                BandSpec(985, 1055, 0.25, 2.8, "Bicarbonate C-O(H) stretch (~995-1045 cm^-1)", "Liên kết C–O(H) đặc trưng Bicacbonat (~995–1045 cm⁻¹)"),
                BandSpec(824, 846, 0.25, 3.4, "Sharp bicarbonate CO3 out-of-plane bend (~835 cm^-1)", "Đỉnh kim biến dạng ngoài mặt phẳng HCO₃⁻ (~835 cm⁻¹)", max_fwhm=28.0, is_sharp=True),
            ),
            supporting_bands=(
                BandSpec(1430, 1472, 0.14, 1.4, "Bicarbonate in-plane C-O-H bend (~1455 cm^-1)", "Dao động uốn phẳng C–O–H của Bicacbonat (~1455 cm⁻¹)"),
                BandSpec(684, 710, 0.20, 2.0, "Sharp bicarbonate in-plane bend (~695 cm^-1)", "Đỉnh biến dạng trong mặt phẳng HCO₃⁻ (~695 cm⁻¹)", max_fwhm=28.0),
                BandSpec(1900, 1950, 0.08, 1.0, "Strong H-bonded bicarbonate OH overtone (~1925 cm^-1)", "Đỉnh hòa âm O–H liên kết hydro mạnh của HCO₃⁻ (~1925 cm⁻¹)"),
                BandSpec(2450, 2650, 0.08, 1.0, "H-bonded bicarbonate O-H stretch (~2540 cm^-1)", "Liên kết O–H hydro mạnh của Bicacbonat (~2540 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(2840, 2970, 0.22, 2.8, "Organic C-H absent in pure NaHCO3", "C–H hữu cơ không có ở NaHCO₃ thuần"),
                BandSpec(1705, 1785, 0.22, 2.8, "Organic ester/carbonate C=O absent in pure NaHCO3", "C=O hữu cơ không có ở NaHCO₃ thuần"),
                BandSpec(1520, 1562, 0.22, 2.8, "Amide II absent in inorganic bicarbonate", "Amide II không có ở Bicacbonat vô cơ"),
                BandSpec(1470, 1518, 0.22, 2.8, "Aromatic ring absent in inorganic bicarbonate", "Vòng thơm không có ở Bicacbonat vô cơ"),
                BandSpec(1252, 1268, 0.20, 2.8, "Sharp 1260 cm^-1 Si-CH3 indicates Silicone PDMS", "Đỉnh nhọn 1260 cm⁻¹ chỉ thị Silicone PDMS"),
            ),
        ),
        # --- 47. MAGNESIUM HYDROXIDE / BRUCITE (Mg(OH)2 / MDH) ---
        SpeciesArchetype(
            species_id="magnesium_hydroxide_mdh",
            family_id="alumina_hydroxide",
            subclass_id="inorganic_hydroxide",
            name_en="Magnesium Hydroxide Flame Retardant (Mg(OH)2 / Brucite / MDH)",
            name_vi="Bột Chống cháy Magiê Hydroxit (Mg(OH)₂ / Brucite / MDH)",
            family_en="Metal Hydroxide (Mg(OH)2/Al(OH)3)",
            family_vi="Họ Hydroxit Kim loại (Mg(OH)₂ / Al(OH)₃)",
            subclass_en="Inorganic Hydroxide Mineral",
            subclass_vi="Khoáng Hydroxit Vô cơ",
            linked_basis_slots=("alumina_hydroxide",),
            mandatory_bands=(
                BandSpec(3682, 3712, 0.45, 3.5, "Razor-sharp free Brucite Mg-OH stretch (~3698 cm^-1)", "Đỉnh kim cực sắc nét Mg–OH của Brucite Mg(OH)₂ (~3698 cm⁻¹)", max_fwhm=38.0, is_sharp=True),
                BandSpec(420, 560, 0.35, 3.0, "Broad Far-IR Mg-O lattice mode (~440-530 cm^-1)", "Dải mạng tinh thể Mg–O vùng xa (~440–530 cm⁻¹)"),
            ),
            supporting_bands=(
                BandSpec(1400, 1490, 0.08, 0.8, "Trace surface carbonation CO3^2- (~1425-1480 cm^-1)", "Vết cacbonat hóa bề mặt nhẹ (~1425–1480 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(980, 1065, 0.35, 3.0, "Strong 1010-1030 cm^-1 band indicates Al(OH)3 / Kaolin / Talc rather than Mg(OH)2", "Đỉnh mạnh 1010–1030 cm⁻¹ chỉ thị Al(OH)₃ / Kaolin / Talc thay vì Mg(OH)₂"),
                BandSpec(844, 884, 0.14, 2.8, "Sharp CO3 v2 (854/875 cm^-1) indicates Hydromagnesite/CaCO3 rather than pure Mg(OH)2", "Đỉnh nhọn CO₃ v₂ (854/875 cm⁻¹) chỉ thị Hydromagnesite/CaCO₃ thay vì Mg(OH)₂ thuần"),
                BandSpec(2840, 2970, 0.22, 2.8, "Organic C-H absent in pure Mg(OH)2", "C–H hữu cơ không có ở Mg(OH)₂ thuần"),
                BandSpec(1695, 1785, 0.20, 2.8, "Carbonyl C=O absent in pure Mg(OH)2", "C=O không có ở Mg(OH)₂ thuần"),
                BandSpec(1470, 1520, 0.25, 2.8, "Aromatic ring absent in pure Mg(OH)2", "Vòng thơm không có ở Mg(OH)₂ thuần"),
            ),
        ),
        # --- 48. TITANIUM DIOXIDE WHITE PIGMENT (TiO2 — RUTILE / ANATASE) ---
        SpeciesArchetype(
            species_id="titanium_dioxide_tio2",
            family_id="inorganic_oxide",
            subclass_id="inorganic_silicate_oxide",
            name_en="Titanium Dioxide White Pigment (TiO2 — Rutile / Anatase)",
            name_vi="Bột trắng Titan Đioxit (TiO₂ — Rutile / Anatase)",
            family_en="Inorganic Metal Oxide (TiO2 / Fe2O3)",
            family_vi="Họ Oxit Kim loại Vô cơ (TiO₂ / Fe₂O₃)",
            subclass_en="Anhydrous Inorganic Metal Oxide",
            subclass_vi="Oxit Kim loại Vô cơ Khan",
            linked_basis_slots=(),
            mandatory_bands=(
                BandSpec(460, 665, 0.60, 3.5, "Broad Ti-O-Ti lattice phonon band (~500-650 cm^-1, FWHM >= 75 cm^-1)", "Dải rộng dao động mạng Ti–O–Ti (~500–650 cm⁻¹, bột trắng TiO₂)", min_fwhm=75.0),
            ),
            supporting_bands=(
                BandSpec(400, 442, 0.25, 1.2, "Lower Ti-O lattice tail (<442 cm^-1)", "Sườn mạng Ti–O vùng rất xa (<442 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(445, 488, 0.35, 2.8, "Sharp resolved 465 cm^-1 band indicates Hematite Fe2O3 doublet rather than single broad TiO2 envelope", "Đỉnh sắc nét 465 cm⁻¹ chỉ thị cặp đỉnh đôi Oxit sắt Hematite Fe₂O₃ thay vì dải rộng đơn TiO₂", max_fwhm=65.0),
                BandSpec(680, 825, 0.45, 2.8, "Higher-frequency M-O peak (>680 cm^-1) indicates Al2O3 rather than TiO2", "Đỉnh oxit > 680 cm⁻¹ chỉ thị Al₂O₃ thay vì TiO₂"),
                BandSpec(3300, 3710, 0.22, 3.0, "Strong M-OH band indicates ATH/MDH hydroxide rather than anhydrous TiO2", "Đỉnh O–H mạnh chỉ thị Hydroxit thay vì TiO₂ khan"),
                BandSpec(2840, 2970, 0.20, 2.8, "Organic C-H absent in pure TiO2", "C–H hữu cơ không có ở TiO₂ thuần"),
                BandSpec(1685, 1785, 0.18, 2.8, "Carbonyl C=O absent in pure TiO2", "C=O không có ở TiO₂ thuần"),
                BandSpec(965, 1160, 0.35, 3.0, "Mid-IR oxyanion (Si-O / SO4 / PO4) absent in pure TiO2", "Đỉnh oxyanion 965–1160 cm⁻¹ không có ở TiO₂ thuần"),
                BandSpec(1340, 1620, 0.22, 2.8, "Carbonate/nitrate/organic band absent in pure TiO2", "Đỉnh 1340–1620 cm⁻¹ không có ở TiO₂ thuần"),
                BandSpec(820, 890, 0.18, 2.8, "Carbonate/nitrate v2 absent in pure TiO2", "Đỉnh 820–890 cm⁻¹ không có ở TiO₂ thuần"),
            ),
            siblings=(
                SiblingDiscriminator(
                    "iron_oxide_ferrite",
                    "TiO2 exhibits one broad Ti-O-Ti envelope (500-650 cm^-1, FWHM >= 75); Hematite Fe2O3 shows a narrower resolved doublet (540 & 468 cm^-1)",
                    "TiO₂ có một dải mạng rất rộng 500–650 cm⁻¹; Oxit sắt Fe₂O₃ có cặp đỉnh đôi hẹp hơn tại 540 & 468 cm⁻¹",
                    460, 665,
                    "Xác nhận nguyên tố Ti vs Fe vs Al bằng SEM-EDS hoặc XRF (hoặc Raman để phân biệt pha Rutile/Anatase).",
                    "Confirm Ti vs Fe vs Al elemental composition via SEM-EDS/XRF (or Raman for Rutile vs Anatase polymorph).",
                ),
            ),
        ),
        # --- 49. IRON OXIDE / HEMATITE / FERRITE MAGNET DUST (Fe2O3 / Fe3O4) ---
        SpeciesArchetype(
            species_id="iron_oxide_ferrite",
            family_id="inorganic_oxide",
            subclass_id="inorganic_silicate_oxide",
            name_en="Iron Oxide / Hematite / Ferrite Magnet Dust (α-Fe2O3 / Fe3O4)",
            name_vi="Oxit Sắt / Hematite / Bụi Nam châm Ferrite (α-Fe₂O₃ / Fe₃O₄)",
            family_en="Inorganic Metal Oxide (Fe2O3 / TiO2)",
            family_vi="Họ Oxit Kim loại Vô cơ (Fe₂O₃ / TiO₂)",
            subclass_en="Anhydrous Inorganic Metal Oxide",
            subclass_vi="Oxit Kim loại Vô cơ Khan",
            linked_basis_slots=(),
            mandatory_bands=(
                BandSpec(520, 585, 0.55, 3.5, "Strong Fe-O stretching band (~535-575 cm^-1, Hematite/Ferrite)", "Dải mạnh liên kết Fe–O (~535–575 cm⁻¹, Hematite / Bụi nam châm Ferrite)"),
                BandSpec(440, 495, 0.35, 3.0, "Secondary Fe-O lattice band (~455-480 cm^-1, Hematite)", "Đỉnh mạng Fe–O thứ cấp (~455–480 cm⁻¹, oxit sắt α-Fe₂O₃)"),
            ),
            supporting_bands=(
                BandSpec(3100, 3450, 0.12, 0.8, "Surface Fe-OH / rust moisture (~3180-3400 cm^-1)", "Ẩm gỉ sắt Fe–OH bề mặt (~3180–3400 cm⁻¹)"),
                BandSpec(785, 905, 0.10, 1.0, "Goethite Fe-O-H bend (~795 & 890 cm^-1, hydrated rust)", "Biến dạng gỉ sắt ngậm nước Goethite (~795 & 890 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(650, 820, 0.45, 2.8, "Strong Al-O band > 650 cm^-1 indicates Al2O3 rather than Fe2O3", "Dải Al–O > 650 cm⁻¹ chỉ thị Al₂O₃ thay vì Fe₂O₃"),
                BandSpec(2840, 2970, 0.20, 2.8, "Organic C-H absent in pure Fe2O3", "C–H hữu cơ không có ở Fe₂O₃ thuần"),
                BandSpec(1685, 1785, 0.18, 2.8, "Carbonyl C=O absent in pure Fe2O3", "C=O không có ở Fe₂O₃ thuần"),
                BandSpec(965, 1160, 0.35, 3.0, "Mid-IR oxyanion (Si-O / SO4 / PO4) absent in pure Fe2O3", "Đỉnh oxyanion 965–1160 cm⁻¹ không có ở Fe₂O₃ thuần"),
                BandSpec(1340, 1620, 0.22, 2.8, "Carbonate/nitrate/organic band absent in pure Fe2O3", "Đỉnh 1340–1620 cm⁻¹ không có ở Fe₂O₃ thuần"),
                BandSpec(3640, 3710, 0.20, 2.8, "Sharp Brucite/Talc/Kaolin OH absent in pure Fe2O3", "Đỉnh kim O–H 3640–3710 cm⁻¹ không có ở Fe₂O₃ thuần"),
            ),
        ),
        # --- 50. INORGANIC NITRATE SALT (NaNO3 / KNO3 / Ca(NO3)2) ---
        SpeciesArchetype(
            species_id="inorganic_nitrate",
            family_id="inorganic_nitrate",
            subclass_id="inorganic_nitrate_salt",
            name_en="Inorganic Nitrate Salt (NaNO3 / KNO3 / Ionic Salt Residue)",
            name_vi="Muối Nitrat Vô cơ (NaNO₃ / KNO₃ — Cặn muối Ion)",
            family_en="Inorganic Nitrate Salt (NaNO3/KNO3)",
            family_vi="Họ Muối Nitrat Vô cơ (NaNO₃ / KNO₃)",
            subclass_en="Inorganic Nitrate Salt",
            subclass_vi="Muối Khoáng Vô cơ Nitrat (NO₃⁻)",
            linked_basis_slots=(),
            mandatory_bands=(
                BandSpec(1340, 1412, 0.65, 3.5, "Dominant ionic NO3^- v3 asymmetric stretch (~1355-1395 cm^-1)", "Dải mạnh nhất NO₃⁻ bất đối xứng (~1355–1395 cm⁻¹)"),
                BandSpec(822, 844, 0.14, 3.4, "Razor-sharp NO3^- v2 out-of-plane bend (~832-838 cm^-1)", "Đỉnh kim sắc nét NO₃⁻ v₂ ngoài mặt phẳng (~832–838 cm⁻¹)", max_fwhm=24.0, is_sharp=True),
            ),
            supporting_bands=(
                BandSpec(712, 732, 0.05, 1.4, "Weak sharp NO3^- v4 in-plane bend (~725 cm^-1)", "Biến dạng yếu NO₃⁻ v₄ (~725 cm⁻¹)", max_fwhm=22.0),
                BandSpec(1775, 1805, 0.03, 0.8, "Nitrate v1+v4 combination overtone (~1790 cm^-1)", "Đỉnh hòa âm Nitrat (~1790 cm⁻¹)"),
                BandSpec(1040, 1065, 0.04, 0.8, "Weak NO3^- v1 symmetric stretch (~1050 cm^-1)", "Dao động đối xứng yếu NO₃⁻ (~1050 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(2840, 2970, 0.22, 2.8, "Organic C-H absent in pure inorganic nitrate", "C–H hữu cơ không có ở muối Nitrat thuần"),
                BandSpec(1600, 1780, 0.22, 2.8, "Carbonyl / Bicarbonate 1620-1660 absent in pure inorganic nitrate", "Đỉnh C=O hoặc Bicacbonat 1620–1660 cm⁻¹ không có ở muối Nitrat thuần"),
                BandSpec(985, 1160, 0.30, 2.8, "Strong 1000-1150 band (Bicarbonate/Silicate/Sulfate) absent in pure nitrate", "Đỉnh mạnh 1000–1150 cm⁻¹ không có ở muối Nitrat thuần"),
                BandSpec(1470, 1525, 0.22, 2.8, "Aromatic ring absent in inorganic nitrate", "Vòng thơm không có ở muối Nitrat vô cơ"),
                BandSpec(865, 888, 0.15, 2.8, "Sharp 875 cm^-1 CO3^2- v2 indicates Carbonate rather than Nitrate (835 cm^-1)", "Đỉnh 875 cm⁻¹ chỉ thị Cacbonat thay vì Nitrat (835 cm⁻¹)"),
            ),
        ),
    ]
