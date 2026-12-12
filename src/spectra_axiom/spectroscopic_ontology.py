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
    """Return the universal first-principles IR vibrational ontology (~27 industrial & OOD archetypes)."""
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
            ),
            forbidden_if_pure=(
                BandSpec(3220, 3520, 0.28, 1.8, "Strong O-H/N-H absent in dry PC", "Đỉnh O–H / N–H mạnh bất thường với PC thuần"),
                BandSpec(1525, 1565, 0.22, 1.8, "Amide II absent in PC", "Đỉnh Amide II không có ở PC thuần"),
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
                BandSpec(718, 750, 0.12, 1.0, "Imide ring deformation (~725-745 cm^-1)", "Biến dạng vòng Imide (~725–745 cm⁻¹)"),
                BandSpec(1162, 1182, 0.12, 0.8, "Aromatic C-H in-plane (~1170 cm^-1)", "C–H thơm (~1170 cm⁻¹)"),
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
        # --- 3. AROMATIC POLYESTER (PET / PBT / PEN / LCP / PAR) ---
        SpeciesArchetype(
            species_id="polyester_aromatic",
            family_id="polyester",
            subclass_id="aromatic_ester_polymer",
            name_en="Aromatic Polyester (PET / PBT / PEN / LCP / PAR)",
            name_vi="Nhựa Polyester Thơm (PET / PBT / PEN / LCP)",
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
                BandSpec(865, 882, 0.08, 0.7, "Aromatic C-H (~872 cm^-1)", "C–H thơm (~872 cm⁻¹)"),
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
                BandSpec(1230, 1310, 0.20, 1.5, "C-C(=O)-O stretch (~1240-1300 cm^-1)", "Dao động C–C(=O)–O (1240–1300 cm⁻¹)"),
                BandSpec(1630, 1646, 0.08, 1.2, "Uncured methacrylate C=C (~1638 cm^-1)", "Liên kết đôi C=C monome chưa đóng rắn (~1638 cm⁻¹)"),
                BandSpec(806, 824, 0.08, 1.0, "Methacrylate =CH2 twist (~814 cm^-1)", "Dao động =CH₂ monome (~814 cm⁻¹)"),
                BandSpec(975, 1002, 0.08, 0.8, "O-CH3 / skeletal (~988 cm^-1)", "Khung O–CH₃ (~988 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(1522, 1560, 0.25, 2.0, "Strong Amide II suggests Polyurethane/Polyamide instead of pure acrylic", "Đỉnh Amide II mạnh gợi ý PU/Polyamide thay vì Acrylic thuần"),
                BandSpec(1496, 1516, 0.38, 1.8, "Strong para-aryl 1504 cm^-1 suggests aromatic PC/Epoxy/PI rather than pure acrylic", "Vòng thơm 1504 cm⁻¹ mạnh bất thường với Acrylic thuần"),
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
                BandSpec(706, 730, 0.18, 1.0, "C-S / ring bend (~718 cm^-1)", "Biến dạng C–S (~718 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(1700, 1785, 0.30, 2.0, "Strong C=O absent in pure PSU/PES", "C=O mạnh không có ở PSU/PES thuần"),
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
                BandSpec(1448, 1466, 0.18, 2.0, "CH2/CH3 bend (~1456 cm^-1)", "Biến dạng CH₂/CH₃ (~1456 cm⁻¹)"),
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
                BandSpec(692, 708, 0.22, 2.2, "Sharp 700 cm^-1 phenyl ring absent in pure PP", "Vòng phenyl 700 cm⁻¹ không thuộc PP thuần"),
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
                BandSpec(1486, 1502, 0.20, 2.2, "Aromatic ring C=C (~1493 cm^-1)", "Vòng thơm C=C (~1493 cm⁻¹)"),
                BandSpec(3018, 3038, 0.14, 2.0, "Aromatic =C-H stretch (~3026 cm^-1)", "C–H thơm (~3026 cm⁻¹)"),
            ),
            supporting_bands=(
                BandSpec(1446, 1460, 0.20, 1.2, "Aromatic/CH2 bend (~1452 cm^-1)", "Biến dạng vòng thơm/CH₂ (~1452 cm⁻¹)"),
                BandSpec(1594, 1610, 0.10, 1.0, "Phenyl C=C (~1601 cm^-1)", "Vòng thơm (~1601 cm⁻¹)"),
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
                BandSpec(1420, 1442, 0.30, 2.2, "PVC CH2 deformation (~1428-1434 cm^-1)", "Biến dạng CH₂ đặc trưng PVC (~1430 cm⁻¹)"),
                BandSpec(1244, 1266, 0.35, 3.0, "Diagnostic CH-Cl wagging (~1254 cm^-1)", "Dao động lắc CH–Cl đặc trưng PVC (~1254 cm⁻¹)"),
                BandSpec(605, 705, 0.22, 3.0, "C-Cl stretching doublet (~616 / 690 cm^-1)", "Liên kết C–Cl đặc trưng PVC (616 / 690 cm⁻¹)"),
                BandSpec(954, 976, 0.16, 1.8, "Trans C-H rock (~966 cm^-1)", "Khung PVC (~966 cm⁻¹)"),
            ),
            supporting_bands=(
                BandSpec(1320, 1344, 0.18, 1.4, "CH-Cl bend (~1332 cm^-1)", "Biến dạng CH–Cl (~1332 cm⁻¹)"),
                BandSpec(2904, 2926, 0.22, 1.2, "Aliphatic CH/CH2 (~2914 cm^-1)", "C–H mạch chính (~2914 cm⁻¹)"),
                BandSpec(1085, 1110, 0.14, 0.8, "C-C skeletal (~1098 cm^-1)", "Khung C–C (~1098 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(3220, 3520, 0.35, 2.2, "Strong broad O-H suggests PVA/PVOH rather than PVC", "Đỉnh O–H rộng mạnh gợi ý PVA chứ không phải PVC"),
                BandSpec(1766, 1786, 0.25, 2.0, "1776 cm^-1 C=O absent in PVC", "Đỉnh 1776 cm⁻¹ không có ở PVC"),
            ),
            siblings=(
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
                BandSpec(1385, 1465, 0.50, 3.0, "Broad CO3^2- asymmetric stretch (~1420 cm^-1)", "Dải rộng CO₃²⁻ bất đối xứng (~1420 cm⁻¹)"),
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
                BandSpec(950, 1080, 0.35, 2.5, "Al-O-H / M-O-H deformation (~970-1030 cm^-1)", "Biến dạng M–O–H (~970–1030 cm⁻¹)"),
            ),
            supporting_bands=(
                BandSpec(650, 790, 0.20, 1.8, "Al-O / M-O lattice mode (~735 cm^-1)", "Dao động mạng Al–O (~735 cm⁻¹)"),
            ),
            forbidden_if_pure=(
                BandSpec(2840, 2970, 0.22, 2.8, "Organic C-H absent in pure Al(OH)3/Mg(OH)2", "Đỉnh C–H hữu cơ không có ở Al(OH)₃ thuần"),
                BandSpec(1695, 1785, 0.20, 2.5, "C=O absent in pure metal hydroxide", "C=O không có ở Hydroxit kim loại thuần"),
                BandSpec(1605, 1650, 0.25, 2.2, "Strong H-O-H hydrate bend (~1620 cm^-1) indicates hydrate salt (e.g. Gypsum) rather than Al(OH)3", "Đỉnh nước kết tinh ~1620 cm⁻¹ gợi ý muối ngậm nước hơn là Al(OH)₃"),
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
                BandSpec(888, 908, 0.06, 1.5, "Beta-glycosidic linkage (~898 cm^-1)", "Liên kết beta-glycoside (~898 cm⁻¹)"),
                BandSpec(1625, 1658, 0.08, 0.8, "Adsorbed moisture H-O-H (~1640 cm^-1)", "Ẩm hấp phụ trên sợi giấy (~1640 cm⁻¹)"),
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
                BandSpec(3220, 3420, 0.25, 2.2, "Broad N-H / O-H stretch (~3290 cm^-1)", "Dải rộng N–H / O–H (~3290 cm⁻¹)"),
                BandSpec(1635, 1672, 0.45, 3.0, "Broad Amide I (~1650 cm^-1)", "Amide I rộng đặc trưng Protein (~1650 cm⁻¹)", min_fwhm=32.0),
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
    ]
