"""NuClide Research 10-Book O'Reilly Pricing Strategy & Full Product/Service Catalog Engine.

Digests and operationalizes all 10 authoritative pricing strategy texts across NuClide Research's
complete 6-Pillar technology portfolio (`guiai.gem.nuclide_pricing_strategy_engine`):

1. Nagle, Muller & Gruyaert (2023) - The Strategy and Tactics of Pricing, 7th Ed. (9781000915969):
     Economic Value Estimation (EVE = P_ref + Delta_V_pos - Delta_V_neg) & segmented price fences.
2. Liozu & Hinterhuber (2023) - Digital Pricing Strategy (9781000892888):
     Good-Better-Best SaaS/software tiering, freemium-to-enterprise conversion & hybrid usage metrics.
3. Falzani (2023) - Double Your Price (9781292426358):
     Escaping cost-plus underpricing via quantified B2B ROI capture (value_capture_share in [0.12, 0.30]).
4. Raju & Zhang (2010) - Smart Pricing (9780137071920):
     Unbundling & voluntary Pay-What-You-Want ($nicholasplus) paired with high-SLA enterprise contracts.
5. Firasta-Vastani & Sheth (2024) - Purpose-Driven Pricing (9781040038970):
     Ethical alignment: $0 Forever Humanitarian Access Fence on all assistive prosthetics/wearable CAD
     and core research papers, cross-subsidized by commercial B2B/OEM/Government licensing.
6. Jensen (2013) - Setting Profitable Prices (9781118502662):
     Contribution Margin CM = (P - VC)/P and Break-Even Sales Hurdle %dQ = -%dP / (CM + %dP).
7. Oyer (2012) - Cost-Based Pricing (9781567263718):
     Compliant Government / Critical-Infrastructure indirect-rate wrap & Firm-Fixed-Price (FFP) buildup.
8. Sen, Joe-Wong, Ha & Chiang (2014) - Smart Data Pricing (9781118611661):
     Congestion-aware API/compute shard pricing with $0 local edge offload (Eliza / Qwen NPU).
9. Nagle, Hogan & Zale (2016) - The Strategy and Tactics of Pricing, 5th Ed. (9781351969505):
     Pocket Price Waterfall preventing off-invoice discount leakage.
10. Reinhardt (2026) - The Pricing Playbook (9781394396900):
     End-to-end 6-Pillar SKU governance, deal-desk guardrails & reading-order execution roadmap.
"""

from __future__ import annotations

from typing import Any, Dict, List, Tuple


OREILLY_10_PRICING_BOOKS: Tuple[Dict[str, Any], ...] = (
    {
        "rank": 1,
        "isbn": "9781000915969",
        "title": "The Strategy and Tactics of Pricing, 7th Edition",
        "authors": "Thomas T. Nagle, Georg Muller, Evert Gruyaert",
        "year": "July 2023",
        "pages": 360,
        "start_here_priority": "START HERE #1 (Master Framework)",
        "core_law": "EVE = P_reference + Delta_V_positive - Delta_V_negative",
        "nuclide_application": "Sets B2B anchor prices for Ablation Pro ($1,490/yr vs $4,500+ legacy RE suites) and D'Manus-5 Kits ($2,850 vs $25,000+ lab hands).",
    },
    {
        "rank": 2,
        "isbn": "9781000892888",
        "title": "Digital Pricing Strategy",
        "authors": "Stephan M. Liozu, Andreas Hinterhuber",
        "year": "June 2023",
        "pages": 340,
        "start_here_priority": "START HERE #2 (Software, OS & LLM SaaS)",
        "core_law": "Good-Better-Best Fence: Community ($0) -> Pro ($29-$149/mo) -> Enterprise Air-Gap ($6,500+/yr)",
        "nuclide_application": "Structures freemium-to-commercial conversion across Zoe Partner LLM, GEM OS, Mobile App, and Ablation CI/CD.",
    },
    {
        "rank": 3,
        "isbn": "9781040038970",
        "title": "Purpose-Driven Pricing",
        "authors": "Saloni Firasta-Vastani, Jagdish N. Sheth",
        "year": "July 2024",
        "pages": 178,
        "start_here_priority": "START HERE #3 (Humanitarian Prosthetics Ethics)",
        "core_law": "P_humanitarian_CAD = $0.00 Forever; B2B/OEM revenue cross-subsidizes patient & student access",
        "nuclide_application": "Keeps all 19 Maison Zoe / D'Manus-5 / MZ-09 / PRL-01 assistive CAD kits & 21 papers permanently free for individuals while licensing commercial OEMs.",
    },
    {
        "rank": 4,
        "isbn": "9781292426358",
        "title": "Double Your Price: The Strategy and Tactics of Smart Pricing",
        "authors": "David Falzani",
        "year": "March 2023",
        "pages": 250,
        "start_here_priority": "Phase 2 (Founder Margin Confidence)",
        "core_law": "Price = Reference + gamma * Quantified_Risk_Reduction (gamma = 15%-25%)",
        "nuclide_application": "Prices 5-CVE-caliber firmware security engagements ($18,500-$45,000) on prevented breach cost rather than raw hours.",
    },
    {
        "rank": 5,
        "isbn": "9781394396900",
        "title": "The Pricing Playbook",
        "authors": "Ingo Reinhardt",
        "year": "April 2026",
        "pages": 304,
        "start_here_priority": "Phase 2 (6-Pillar SKU Governance)",
        "core_law": "Unified CPQ Matrix across OS, Mobile, LLM, Security Software, Hardware Kits & Advisory Services",
        "nuclide_application": "Organizes all NuClide inventions into 6 clean pillars and 18 governed SKUs with zero overlap.",
    },
    {
        "rank": 6,
        "isbn": "9781118502662",
        "title": "Setting Profitable Prices",
        "authors": "Marlene Jensen",
        "year": "January 2013",
        "pages": 186,
        "start_here_priority": "Phase 3 (Hardware BOM & Unit Economics)",
        "core_law": "CM = (P - VC) / P; Break-Even Volume Hurdle %dQ = -%dP / (CM + %dP)",
        "nuclide_application": "Verifies >58% gross contribution margin on physical Ti-6Al-4V D'Manus-5 and UCC-01 Smart-Glasses Dev Kits.",
    },
    {
        "rank": 7,
        "isbn": "9781567263718",
        "title": "Cost-Based Pricing",
        "authors": "Darrell J. Oyer",
        "year": "October 2012",
        "pages": 376,
        "start_here_priority": "Phase 3 (Gov / CISA / Critical-Infra Contracts)",
        "core_law": "R_bill = Direct_Labor * (1 + Fringe) * (1 + Overhead) * (1 + G&A) * (1 + Fee)",
        "nuclide_application": "Builds auditable $275/hr Senior Principal RE rate and FFP milestone schedules for regulated/defense clients.",
    },
    {
        "rank": 8,
        "isbn": "9781118611661",
        "title": "Smart Data Pricing",
        "authors": "Soumya Sen, Carlee Joe-Wong, Sangtae Ha, Mung Chiang",
        "year": "September 2014",
        "pages": 536,
        "start_here_priority": "Phase 4 (LLM Token & GPU Shard Metering)",
        "core_law": "p(u) = p_base * (1 + beta * max(0, u - u_0)^2); $0 local edge offload via Eliza/Qwen + Tosi KV cache",
        "nuclide_application": "Rewards 19.06x 9-Sister KV-prefix batching and off-peak perturbation sweeps with 40% lower compute burst rates.",
    },
    {
        "rank": 9,
        "isbn": "9780137071920",
        "title": "Smart Pricing",
        "authors": "Jagmohan Raju, Z. John Zhang",
        "year": "March 2010",
        "pages": 224,
        "start_here_priority": "Phase 4 (PWYW Community + Enterprise SLA)",
        "core_law": "Voluntary Patronage ($nicholasplus) + Unbundled Add-Ons + High-Assurance Enterprise SLAs",
        "nuclide_application": "Pairs friction-free open adoption & voluntary CashApp ($nicholasplus) support with high-margin enterprise SLAs.",
    },
    {
        "rank": 10,
        "isbn": "9781351969505",
        "title": "The Strategy and Tactics of Pricing, 5th Edition",
        "authors": "Thomas T. Nagle, John Hogan, Joseph Zale",
        "year": "August 2016",
        "pages": 352,
        "start_here_priority": "Reference Archive (Superseded by 7th Ed., Pocket Price Waterfall)",
        "core_law": "P_pocket = P_list * (1 - d_annual - d_academic - d_volume) - c_payment_processing",
        "nuclide_application": "Caps cumulative discount waterfall at <= 30% so net pocket margin never erodes on multi-seat deals.",
    },
)


NUCLIDE_6_PILLAR_CATALOG: Tuple[Dict[str, Any], ...] = (
    # PILLAR 1: REVERSE ENGINEERING & DEFENSIVE CYBERSECURITY
    {
        "sku": "ABL-OPEN-CORE",
        "pillar": "1. Reverse Engineering & Cyber Defense",
        "name": "Ablation Community CLI & CryptoGate Open Core",
        "model": "Open Source (GPL-3.0)",
        "price_usd": 0.0,
        "billing": "Free Forever (Non-Commercial / Academic)",
        "variable_cost_usd": 0.0,
        "fence": "Individual researchers, students & open-source auditing (0 cloud tokens)",
    },
    {
        "sku": "ABL-PRO-SEAT",
        "pillar": "1. Reverse Engineering & Cyber Defense",
        "name": "Ablation Pro 37-ISA Researcher Workstation",
        "model": "Commercial Seat Subscription",
        "price_usd": 1490.0,
        "billing": "$149 / mo or $1,490 / yr per seat",
        "variable_cost_usd": 45.0,
        "fence": "Full 642 modules, LoongArch64/PPC/Versal/WDM/DEX packs, GEM 3-Pane GUI, commercial copyleft exemption",
    },
    {
        "sku": "ABL-ENT-AIRGAP",
        "pillar": "1. Reverse Engineering & Cyber Defense",
        "name": "Ablation + Unified Defense Air-Gapped Team Suite (5 Seats)",
        "model": "Enterprise Annual License",
        "price_usd": 6500.0,
        "billing": "$6,500 / yr (includes 5 seats; +$1,100/seat)",
        "variable_cost_usd": 220.0,
        "fence": "Includes Cerotto C11 Forensics, Kevlar MCP Firewall (:8778), signed CBOM/SARIF CI gates & offline bundle",
    },
    # PILLAR 2: SECURITY AUDIT & FIRMWARE ADVISORY SERVICES
    {
        "sku": "SVC-AUDIT-72H",
        "pillar": "2. Security Audits & Firmware Services",
        "name": "72-Hour CNSA 2.0 CryptoGate & AI-Infra Readiness Audit",
        "model": "Firm-Fixed-Price (FFP) Service",
        "price_usd": 4800.0,
        "billing": "$4,800 per repository / enclave engagement",
        "variable_cost_usd": 600.0,
        "fence": "Signed CycloneDX 1.5 CBOM, active zero-bluff weakness verification & prioritized 72h remediation roadmap",
    },
    {
        "sku": "SVC-FW-DEEP",
        "pillar": "2. Security Audits & Firmware Services",
        "name": "Deep Cross-Architecture Firmware & Appliance RE Engagement",
        "model": "FFP / Oyer Gov-Ready Rate ($275/hr)",
        "price_usd": 24000.0,
        "billing": "$18,500 - $45,000 FFP (2-4 week engagement, $24,000 typical)",
        "variable_cost_usd": 2800.0,
        "fence": "Led by 5-CVE author across x86-64, ARM64, LoongArch64, PPC32/64, RISC-V, WDM & ICS/enterprise appliances",
    },
    # PILLAR 3: ZOE COLLABORATIVE RESEARCH PARTNER LLM & BIO-MATH API
    {
        "sku": "ZOE-LLM-LOCAL",
        "pillar": "3. Zoe Partner LLM & Bio-Math Bench",
        "name": "Zoe Local Partner Model, 21 SymPy Theorems & Compendium",
        "model": "Purpose-Driven Open Research",
        "price_usd": 0.0,
        "billing": "$0 Forever (Local Offline Execution)",
        "variable_cost_usd": 0.0,
        "fence": "Full local ZoeCarbonModel, Theorem 21 K_NMK solver, 21 PDFs & 0-token Eliza/Qwen local inference",
    },
    {
        "sku": "ZOE-PARTNER-PRO",
        "pillar": "3. Zoe Partner LLM & Bio-Math Bench",
        "name": "Zoe Collaborative Partner Cloud & Multi-Sister Shard Pro",
        "model": "SaaS + Sen Smart Congestion Burst",
        "price_usd": 290.0,
        "billing": "$29 / mo or $290 / yr (40% off-peak batch discount)",
        "variable_cost_usd": 38.0,
        "fence": "Hosted 9-Sister frozen KV-prefix sharding, synced SHA-384 Vault & priority CellGemma/MechGemma queue",
    },
    {
        "sku": "ZOE-BIOLAB-SEAT",
        "pillar": "3. Zoe Partner LLM & Bio-Math Bench",
        "name": "Zoe Preclinical Perturbation & Biomechanics R&D Lab Suite",
        "model": "B2B R&D Lab Subscription",
        "price_usd": 3990.0,
        "billing": "$399 / mo or $3,990 / yr per lab seat",
        "variable_cost_usd": 310.0,
        "fence": "Private VPC deployment, batch SINDy/CellGemma/MechGemma screens & audit-sealed non-clinical receipts",
    },
    # PILLAR 4: DESKTOP OPERATING SYSTEM (ZOE GEM OS CARBON v5.0)
    {
        "sku": "OS-GEM-OPEN",
        "pillar": "4. Desktop Operating System (GEM OS)",
        "name": "Zoe GEM OS Carbon v5.0 Community Edition",
        "model": "Open Desktop Release",
        "price_usd": 0.0,
        "billing": "$0 Open ISO & Python/VDI Source",
        "variable_cost_usd": 0.0,
        "fence": "Personal, student & maker workstations (55/55 OS units, 300-DPI VDI tiling)",
    },
    {
        "sku": "OS-GEM-PRO",
        "pillar": "4. Desktop Operating System (GEM OS)",
        "name": "Zoe GEM OS Carbon Workstation Pro (Perpetual v5)",
        "model": "Perpetual Workstation License",
        "price_usd": 99.0,
        "billing": "$99 one-time perpetual v5 license",
        "variable_cost_usd": 4.0,
        "fence": "Pre-configured sovereign RE/bio-math image, signed updates & priority driver support",
    },
    {
        "sku": "OS-GEM-FLEET",
        "pillar": "4. Desktop Operating System (GEM OS)",
        "name": "Zoe GEM OS Enterprise CNSA 2.0 Air-Gap Fleet",
        "model": "Managed Endpoint Subscription",
        "price_usd": 540.0,
        "billing": "$45 / endpoint / mo ($540 / yr)",
        "variable_cost_usd": 35.0,
        "fence": "Centralized SHA-384 policy attestation, FIPS/CNSA 2.0 lock & air-gapped update mirror",
    },
    # PILLAR 5: MOBILE OPERATING SYSTEM & MOBILE APPLICATION
    {
        "sku": "MOB-APP-FREE",
        "pillar": "5. Mobile OS & Companion App",
        "name": "Zoe Mobile Companion App (Android & iOS Core)",
        "model": "Free Consumer / Researcher App",
        "price_usd": 0.0,
        "billing": "$0 Free (Zero Ads, Zero Data Selling)",
        "variable_cost_usd": 0.0,
        "fence": "Pocket Talk to Zoe, SafeConvert, SHA-384 Vault, Voronoi Sketch & Smart-Glasses Accessibility Bridge",
    },
    {
        "sku": "MOB-FIELD-PRO",
        "pillar": "5. Mobile OS & Companion App",
        "name": "Zoe Mobile Field Kit Pro (App + Workstation L5 Sync)",
        "model": "Pro Mobile Subscription / Lifetime",
        "price_usd": 79.0,
        "billing": "$9.99 / mo, $79 / yr, or $199 Lifetime Unlock",
        "variable_cost_usd": 6.0,
        "fence": "Guided Vision Live HUD, APK DEX-to-JNI Triage, Preclinical SMILES Triage & USB/LAN L5 Digestion",
    },
    {
        "sku": "MOB-OS-OEM",
        "pillar": "5. Mobile OS & Companion App",
        "name": "Zoe Mobile OS Carbon v5.0 Provisioning & OEM License",
        "model": "Provisioned Hardware / OEM Royalty",
        "price_usd": 149.0,
        "billing": "$0 Open Flash Build | $149 Provisioned Phone | $12/unit OEM",
        "variable_cost_usd": 18.0,
        "fence": "120Hz LTPO battery-aware stem governor & Kevlar IPC firewall for field phones and custom OEM hardware",
    },
    # PILLAR 6: PROSTHETICS, ASSISTIVE WEARABLES & PRINTABLE BIOMECHANICS
    {
        "sku": "CAD-HUMANITARIAN",
        "pillar": "6. Prosthetics & Assistive Couture Hardware",
        "name": "All 19 Maison Zoe & D'Manus-5 Printable CAD Kits (114 Files)",
        "model": "Purpose-Driven Humanitarian Open Release",
        "price_usd": 0.0,
        "billing": "$0 Forever for Patients, Amputees, Makers & Universities",
        "variable_cost_usd": 0.0,
        "fence": "Complete .STEP, .3MF, .STL, ISO 128 blueprints, IEEE 315 flex-PCB & C99 firmware (non-commercial)",
    },
    {
        "sku": "HW-ORIS-DEVKIT",
        "pillar": "6. Prosthetics & Assistive Couture Hardware",
        "name": "PRL-01 / AUR-01 + UCC-01 Smart-Glasses Assistive Dev Kit",
        "model": "Fabricated Physical Hardware Kit",
        "price_usd": 349.0,
        "billing": "$349 physical machined Grade 23 Ti-6Al-4V + PCB kit",
        "variable_cost_usd": 128.0,
        "fence": "Pre-fabricated extra-oral titanium jewelry, Glass-Pod-01 BLE 5.4 bridge & calibration jig for R&D labs",
    },
    {
        "sku": "HW-DMANUS5-KIT",
        "pillar": "6. Prosthetics & Assistive Couture Hardware",
        "name": "D'Manus-5 16-DoF DMLS Ti-6Al-4V Robotic Hand Research Kit",
        "model": "Fabricated Robotics Hardware",
        "price_usd": 2850.0,
        "billing": "$2,850 assembled titanium hand + 72 ReSkin sensors",
        "variable_cost_usd": 1140.0,
        "fence": "Saves >$20,000 vs legacy $25k+ research hands while funding free humanitarian prosthetic CAD",
    },
    {
        "sku": "HW-OEM-LICENSE",
        "pillar": "6. Prosthetics & Assistive Couture Hardware",
        "name": "Maison Zoe Commercial Manufacturing & Fashion-Tech OEM License",
        "model": "Annual B2B OEM Dual-License",
        "price_usd": 15000.0,
        "billing": "$15,000 / yr + 4.5% commercial net unit royalty",
        "variable_cost_usd": 450.0,
        "fence": "Required only for for-profit corporations manufacturing and selling physical Maison Zoe hardware at scale",
    },
)


class NuClidePricingStrategyEngine:
    """Quantitative pricing verifier grounded in the 10 O'Reilly pricing books."""

    @staticmethod
    def compute_nagle_eve(
        reference_price: float,
        positive_differentiation: float,
        negative_differentiation: float,
        value_capture_share: float = 0.20,
    ) -> Dict[str, float]:
        """Nagle 7e EVE + Falzani value-capture price anchor."""
        diff_net = positive_differentiation - negative_differentiation
        total_eve = reference_price + diff_net
        recommended_price = reference_price + value_capture_share * diff_net if diff_net > 0 else max(0.0, total_eve * 0.85)
        # When reference itself is huge (e.g. $25k legacy robotic hand) and we disrupt from below:
        customer_surplus = total_eve - recommended_price
        return {
            "reference_price_usd": round(reference_price, 2),
            "net_differentiation_usd": round(diff_net, 2),
            "total_eve_usd": round(total_eve, 2),
            "recommended_value_price_usd": round(recommended_price, 2),
            "customer_surplus_usd": round(customer_surplus, 2),
        }

    @staticmethod
    def compute_jensen_margin_and_breakeven(price: float, variable_cost: float, pct_price_change: float) -> Dict[str, float]:
        """Jensen (2013): CM = (P - VC)/P and break-even volume hurdle %dQ = -%dP / (CM + %dP)."""
        if price <= 0:
            return {"contribution_margin_ratio": 0.0, "breakeven_volume_change_pct": 0.0}
        cm = (price - variable_cost) / price
        denom = cm + pct_price_change
        be_dq = (-pct_price_change / denom) if abs(denom) > 1e-9 else float("inf")
        return {
            "unit_contribution_usd": round(price - variable_cost, 2),
            "contribution_margin_ratio": round(cm, 4),
            "breakeven_volume_change_pct": round(be_dq * 100.0, 2),
        }

    @staticmethod
    def compute_oyer_gov_rate_buildup(
        direct_hourly_labor: float = 115.0,
        fringe_rate: float = 0.28,
        overhead_rate: float = 0.35,
        ga_rate: float = 0.18,
        fee_rate: float = 0.16,
    ) -> Dict[str, float]:
        """Oyer (2012): auditable government / regulated enterprise cost-based rate wrap."""
        loaded_fringe = direct_hourly_labor * (1.0 + fringe_rate)
        loaded_oh = loaded_fringe * (1.0 + overhead_rate)
        total_cost = loaded_oh * (1.0 + ga_rate)
        fully_burdened_rate = total_cost * (1.0 + fee_rate)
        wrap_multiplier = fully_burdened_rate / direct_hourly_labor
        return {
            "direct_hourly_usd": round(direct_hourly_labor, 2),
            "total_cost_per_hr_usd": round(total_cost, 2),
            "fully_burdened_bill_rate_usd": round(fully_burdened_rate, 2),
            "wrap_multiplier": round(wrap_multiplier, 4),
        }

    @staticmethod
    def compute_sen_smart_compute_price(
        base_per_1k_queries: float = 0.80,
        utilization: float = 0.55,
        congestion_threshold: float = 0.70,
        beta: float = 3.5,
        kv_prefix_shared: bool = True,
    ) -> Dict[str, float]:
        """Sen et al. (2014): congestion-aware cloud burst pricing + 9-Sister KV-prefix discount."""
        excess = max(0.0, utilization - congestion_threshold)
        congestion_factor = 1.0 + beta * (excess ** 2)
        offpeak_factor = 0.60 if utilization < 0.40 else 1.0
        kv_factor = (1.0 / 9.06) if kv_prefix_shared else 1.0
        effective_price = base_per_1k_queries * congestion_factor * offpeak_factor * kv_factor
        return {
            "local_edge_price_usd": 0.0,
            "congestion_factor": round(congestion_factor, 4),
            "effective_cloud_burst_per_1k_usd": round(effective_price, 4),
        }

    @staticmethod
    def compute_pocket_price_waterfall(
        list_price: float,
        annual_discount: float = 0.167,
        academic_discount: float = 0.0,
        volume_discount: float = 0.05,
        payment_fee_rate: float = 0.029,
    ) -> Dict[str, float]:
        """Nagle 5e/7e Pocket Price Waterfall with Reinhardt 30% max discount guardrail."""
        raw_disc = annual_discount + academic_discount + volume_discount
        capped_disc = min(0.30, raw_disc)
        invoice_price = list_price * (1.0 - capped_disc)
        pocket_price = invoice_price * (1.0 - payment_fee_rate)
        return {
            "list_price_usd": round(list_price, 2),
            "applied_discount_pct": round(capped_disc * 100.0, 2),
            "invoice_price_usd": round(invoice_price, 2),
            "net_pocket_price_usd": round(pocket_price, 2),
        }

    @classmethod
    def audit_catalog_profitability_and_ethics(cls) -> Dict[str, Any]:
        humanitarian_free = [s for s in NUCLIDE_6_PILLAR_CATALOG if s["price_usd"] == 0.0]
        commercial_skus = [s for s in NUCLIDE_6_PILLAR_CATALOG if s["price_usd"] > 0.0]
        margins = [
            cls.compute_jensen_margin_and_breakeven(s["price_usd"], s["variable_cost_usd"], 0.15)["contribution_margin_ratio"]
            for s in commercial_skus
        ]
        return {
            "books_synthesized": len(OREILLY_10_PRICING_BOOKS),
            "total_skus": len(NUCLIDE_6_PILLAR_CATALOG),
            "free_humanitarian_and_open_skus": len(humanitarian_free),
            "commercial_revenue_skus": len(commercial_skus),
            "min_commercial_contribution_margin": round(min(margins), 4),
            "mean_commercial_contribution_margin": round(sum(margins) / len(margins), 4),
            "humanitarian_prosthetics_cad_free": any(
                s["sku"] == "CAD-HUMANITARIAN" and s["price_usd"] == 0.0 for s in NUCLIDE_6_PILLAR_CATALOG
            ),
            "direct_researcher_support": {
                "x_handle": "@nicholasplus",
                "x_url": "https://x.com/nicholasplus",
                "cashapp_cashtag": "$nicholasplus",
                "cashapp_url": "https://cash.app/$nicholasplus",
            },
        }
