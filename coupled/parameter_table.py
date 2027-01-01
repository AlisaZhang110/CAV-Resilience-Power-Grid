"""
parameter_table.py -- every parameter of the model, for the paper. Values are read from the code.

    python -m coupled.parameter_table [esrel_template.docx]
        -> results/parameters.csv, and with the template also results/model_diagram_and_parameters.docx

Source column: a reference; "Assumed" = chosen for this study; "Calibrated" = fitted, to what is named. Rates that come from
the project's Failure Mode Table (data/Failure_Mode_Table.xlsx) are cited to the original source, which is on its Sources sheet.
"""
import csv
import os
import sys

from . import config as C
from av_traffic_sim_tod import CIRCUITY, EDGE_HAZARDS, EDGES, NODES, Params

HERE = os.path.dirname(os.path.abspath(__file__))
CSV = os.path.join(HERE, "results", "parameters.csv")
SHORT = {1: "Santa Monica", 2: "Sawtelle", 3: "West Hollywood", 4: "LAX", 5: "Culver City", 6: "Downtown",
         7: "Playa del Rey", 8: "Mid-City", 9: "Hollywood", 10: "Pasadena"}


def rows():
    from grid_layer.feeder import Feeder
    from .scenarios import build_scenarios
    from . import resilience as R
    import inspect
    P, G, f = Params(), C.GP, Feeder()
    sc = build_scenarios(f)
    from . import paper_scenarios as K                     # the table describes the runs of the paper
    n_ord, n_scen = (inspect.signature(K.site_jobs).parameters[k].default for k in ("n_ord", "n_scen"))
    names = lambda ns: ", ".join(SHORT[n] for n in ns)
    fwy = sum(c == "fwy" for *_, c in EDGES)
    per_day = lambda h: h * 24
    H = {k: v["H"] for k, v in EDGE_HAZARDS.items()} | {k: v["H"] for k, v in C.MULTI_EDGE_ROWS.items()}
    ev = lambda k: f"{sc[k].rate_per_yr:.3g} per year × {sc[k].days:g} day{'s' if sc[k].days != 1 else ''}"
    rel, rep, pr = C.RELIABILITY, C.REPAIR_MEAN_MIN, lambda x: f"{x:.0f}"
    U = C.UTILITIES
    return [
        ("Area and demand", [
            ("Study area", f"{10 * C.ZONE_SQ_MI:.0f} mi²; {len(NODES)} nodes; {fwy} freeway and {len(EDGES) - fwy} arterial links", "This study"),
            ("Road length", f"Straight-line distance × {CIRCUITY:g}", "Assumed"),
            ("Time step; run", "1 min; one weekday (four for resilience)", "This study"),
            ("Trips by human drivers", f"{P.human_trips_per_day * K.S:,} per day (1 model car ≈ 50–150 real ones)", "Assumed"),
            ("Ride requests", f"{C.REQUESTS_PER_AV_DAY:.1f} per AV per day", "Set: 5% of miles by fleet A"),
            ("Trips by hour of day", "Drivers: Los Angeles; ride-hail: U.S. average", "FHWA (2018)"),
            ("Origins and destinations", "Equally likely at every node", "Assumed"),
        ]),
        ("Roads", [
            ("Free-flow speed", f"Freeway {P.ff_speed_mph['fwy']:g} mph, arterial {P.ff_speed_mph['art']:g} mph (door to door)", "Assumed"),
            ("Capacity per direction", f"Freeway {P.capacity_vph['fwy'] * K.S:g}, arterial {P.capacity_vph['art'] * K.S:g} model vehicles/h", "Calibrated: freeway delay (Caltrans 2025)"),
            ("Travel time t", f"t₀ [1 + {P.bpr_alpha:g} (q/c)^{P.bpr_beta:g}], at most {P.max_tti:g} t₀; q = vehicles that entered in the last 60 min", "BPR (1964); cap assumed"),
            ("Rain", f"Capacity × {C.RAIN_CAPACITY_FACTOR:g}; incident rates × {C.RAIN_INCIDENT_MULT:g}, all day", "Hranac et al. (2006); Qiu and Nixon (2008)"),
        ]),
        ("Fleets and depots", [
            ("AVs", ", ".join(f"{k}: {v}" for k, v in C.REAL_FLEETS.items()) + f" ({K.REAL_PER_MODEL_AV} per model AV)", "Assumed"),
            ("Range", f"{P.av_max_range_mi:g} mi full; {P.av_start_range_mi[0]:g}–{P.av_start_range_mi[1]:g} mi at the start of the day", "Assumed: 90 kWh battery"),
            ("Energy use", f"{C.MI_PER_KWH:.1f} mi/kWh", "EPA (2021); Mohan et al. (2020)"),
            ("Charging rule", f"Go to a depot below {P.av_charge_threshold_mi:g} mi; keep {P.av_reserve_mi:g} mi in reserve", "Assumed"),
            ("Request cancelled if", f"No AV is assigned within {P.av_max_wait_min:g} min", "Assumed"),
            ("Existing depots", names(C.EXISTING_DEPOTS), "This study"),
            ("Sites for new depots", names(C.CANDIDATE_SITES), "This study"),
            ("Chargers", f"{C.REAL_CHARGERS_PER_DEPOT} per depot (also {K.LEAN['PORTS_PER_DEPOT'] * K.REAL_PER_MODEL_AV}), {1000 * C.PORT_MW:.0f} kW each", "Voltera (2026)"),
            ("Choice of depot", f"Least drive + queue + slow charging ({C.SESSION_MIN:g}-min session)", "Assumed"),
            ("Towed AV returns", f"After {C.RETURN_H:g} h", "Assumed"),
        ]),
        ("Power grid", [
            ("Feeder", f"IEEE 33-bus, {sum(f.customer_load.values()):.3f} MW load; one per utility", "Baran and Wu (1989)"),
            ("Power flow", "Full AC (pandapower)", "Thurner et al. (2018)"),
            ("Utility of each node", "; ".join(f"{u}: {names(ns)}" for u, ns in U.items()), "Service areas"),
            ("Bus of each node", ", ".join(f"{SHORT[n]} {b}" for n, b in C.NODE_BUS.items()), "Assumed (tested with other maps)"),
            ("Voltage", f"Substation {G.SUBSTATION_VM_PU:g} p.u.; limits {G.V_MIN_PU:g}–{G.V_MAX_PU:g} p.u.", "Assumed; ANSI (2020)"),
            ("Line rating", f"{1000 * G.TRUNK_RATING_KA:.0f} A (first {len(G.TRUNK_LINES)} lines), {1000 * G.OTHER_RATING_KA:.0f} A (others)", "Assumed"),
            ("Restoration", f"Up to {G.MAX_TIES_CLOSED} of 5 tie switches, {C.SWITCH_MIN // 60} h after a fault", "Assumed; Allan et al. (1991)"),
            ("Depot power factor", f"{G.DEPOT_POWER_FACTOR:g}", "Assumed"),
            ("Hazard zones (buses)", "Wildfire and PSPS 18–21, 29–32; flood 23 (100-year), 22–24 (500-year)", "Assumed"),
        ]),
        ("Measures", [
            ("On time", f"Picked up within {C.MAX_WAIT_MIN:g} min of the request; mean wait capped at {C.MAX_WAIT_MIN:g} min", "This study"),
            ("Resilience", f"Service lost over {R.HOURS} h; hours until the 3-h average is back at 90%", "After Bruneau et al. (2003)"),
            ("Simulated days", f"{n_ord} ordinary, {n_scen} per kind of event day", "This study"),
        ]),
        ("Power outages", [
            ("Unplanned outages", ", ".join(f"{u} {x['saifi']:.2f}" for u, x in rel.items()) + " per customer-year", "LADWP, SCE, EIA (2026)"),
            ("Length of an outage", ", ".join(f"{u} {pr(x['caidi_min'])}" for u, x in rel.items()) + " min on average", "LADWP, SCE, EIA (2026)"),
            ("Mean line repair time", ", ".join(f"{u} {pr(x)}" for u, x in rep.items()) + " min (exponential)", "Calibrated: two rows above"),
            ("Planned outages", f"{C.PLANNED['saifi']:.2f} per customer-year, {pr(C.PLANNED['mean_min'])} min", "SCE (2026), used for all"),
            ("Storm", f"{C.MED['saifi']:.2f} per customer-year, {pr(C.MED['caidi_min'])} min; each line fails with p = {C.MED['p_line']:.2f}", "SCE (2026); p assumed"),
            ("Repair after a storm", f"Lognormal, mean {pr(C.MED_REPAIR_MEAN_MIN)} min, σ = {C.MED['sigma']:g}", "Calibrated; σ assumed"),
        ]),
        ("Dark signals and remote assistance", [
            ("Capacity at dark signals", f"Arterial {C.SIGNAL_FACTOR['art']:g} (range {min(C.SIGNAL_ART_RANGE):g}–{max(C.SIGNAL_ART_RANGE):g}); freeway link {C.SIGNAL_FACTOR['fwy']:g}", "From Al-Kaisy and Doruk (2023)"),
            ("Signals with a battery", f"{100 * C.SIGNAL_BACKUP_SHARE:.0f}%, for {C.SIGNAL_BACKUP_MIN // 60} h", "Assumed; time from Zhao et al. (2015)"),
            ("Distance between signals", f"{C.SIGNAL_SPACING_MI:.2f} mi; on {100 * C.SURFACE_SHARE['fwy']:.0f}% of a freeway link", "LADOT (2016); 15% assumed"),
            ("AV asks for help", f"At {C.RA_REQUEST_P:.2f} of the dark signals it crosses", "Waymo (2025, 2026a)"),
            ("Remote agents", "70 per 3,000 AVs", "Waymo (2026b)"),
            ("Agent time per request", f"{C.RA_HANDLE_MIN_FINE:g} min", "Calibrated to Dec 20, 2025"),
            ("Service suspended", f"After {C.RA_SUSPEND_AFTER_MIN} min of waits ≥ {C.RA_LONG_STOP_MIN:g} min; for {C.STALL_SUSPEND_H[0]:g}–{C.STALL_SUSPEND_H[1]:g} h", "Waymo (2026a); range assumed"),
            ("Stop that needs a tow", f"{100 * C.RA_RETRIEVE_SHARE:.0f}% of stops ≥ {C.RA_LONG_STOP_MIN:g} min; {C.STALL_TOW_MIN[0]:g}–{C.STALL_TOW_MIN[1]:g} min", "Waymo (2026a); time assumed"),
            ("Road with a stopped AV", f"Capacity × {C.DIVERSION_FACTOR[0]:g}–{C.DIVERSION_FACTOR[1]:g}", "TRB (2010), Exhibit 10-17"),
        ]),
        ("Everyday failures (whole area, on average)", [
            ("Incident, driver", f"{per_day(H['1']):.0f} per day; 15–24 min; capacity × 0.81–0.99 (× 0.35–0.78 for the 10.3% in a lane)", "SafeTREC (2026); Mauch and Skabardonis (2022); TRB (2010)"),
            ("Freeway closed, driver", f"{per_day(H['2']):.2f} per day; 60 ± 20 min (30–120)", "CHP counts in Crosstown (2019); time assumed"),
            ("Major incident, driver", f"{per_day(H['3']):.2f} per day; {C.MULTI_EDGE_DUR_H[0]:g} ± {C.MULTI_EDGE_DUR_H[1]:g} h; slows two adjacent roads", "NHTSA (2025); Caltrans (2015)"),
            ("The same three, AV", f"{per_day(H['4']):.2f} and {per_day(H['5']):.3f} per day; {H['6'] * 8760:.2f} per year", "Ratios to drivers: Kusano et al. (2025)"),
            ("AV out of energy", f"Blocks a lane for {C.TOW_7B_MIN[0]:g}–{C.TOW_7B_MIN[1]:g} min", "Assumed"),
            ("AV hinders responders", f"{C.AMP_PER_AV_YEAR:g} per AV-year; clearance + {', '.join(map(str, C.AMP_EXTRA_MIN))} min", "CCSF (2023); added time assumed"),
        ]),
        ("Event days: yearly rate × days of impact; what happens", [
            ("Rain (roads)", ev("rain") + "; no effect on the grid (see Roads)", "NOAA (2021)"),
            ("Line fault (grid)", ev("line_fault") + "; one line of one feeder", "From the outage rows"),
            ("Planned outage (grid)", ev("planned") + "; one line, starts 8–10 am", "From the outage rows"),
            ("Storm (grid)", ev("med") + "; lines on all three feeders", "From the outage rows"),
            ("PSPS (grid)", ev("psps") + "; SCE and PWP zones dark 24–48 h", "CPUC (2024); reaches area 10% (assumed)"),
            ("Wildfire, 1 road (roads)", ev("fire1") + "; one of four hill roads closed", "Own count, CAL FIRE (2025)"),
            ("Wildfire, 3 roads (both)", ev("fire3") + "; three closed, PSPS, Hollywood dark, 36 h", "Own count, CAL FIRE (2025)"),
            ("Flood, 100-year (both)", ev("flood100") + "; one road and bus 23, 6–24 h", "LA County (2020)"),
            ("Flood, 500-year (both)", ev("flood500") + "; three roads, buses 22–24, 48 h", "LA County (2020)"),
            ("Quake, M ≥ 6.7 (both)", ev("quake") + "; 3–4 freeways closed, all roads × 0.7 for 4 h, no power for 6–24 h", "Field et al. (2015); effects assumed"),
            ("Connectivity loss (fleet)", ev("stall") + f"; every moving AV of fleet A stops {C.STALL_SHORT_MIN[0]:g}–{C.STALL_SHORT_MIN[1]:g} min, {100 * C.STALL_TOW_SHARE:.0f}% are towed, service off {C.STALL_SUSPEND_H[0]:g}–{C.STALL_SUSPEND_H[1]:g} h", "Assumed, from three San Francisco events"),
        ]),
    ]


REFS = [
    "Al-Kaisy, A. and D. Doruk (2023). Capacity at all-way stop control intersections: Case study. *Transportation Research Record 2677*(8), 148–157.",
    "Allan, R. N., R. Billinton, I. Sjarief, L. Goel, and K. S. So (1991). A reliability test system for educational purposes – basic distribution system data and results. *IEEE Transactions on Power Systems 6*(2), 813–820.",
    "ANSI (2020). *ANSI C84.1-2020: Electric Power Systems and Equipment – Voltage Ratings (60 Hz)*. National Electrical Manufacturers Association.",
    "Baran, M. E. and F. F. Wu (1989). Network reconfiguration in distribution systems for loss reduction and load balancing. *IEEE Transactions on Power Delivery 4*(2), 1401–1407.",
    "BPR (1964). *Traffic Assignment Manual for Application with a Large, High Speed Computer*. U.S. Bureau of Public Roads.",
    "Bruneau, M., S. E. Chang, R. T. Eguchi, G. C. Lee, T. D. O’Rourke, A. M. Reinhorn, M. Shinozuka, K. Tierney, W. A. Wallace, and D. von Winterfeldt (2003). A framework to quantitatively assess and enhance the seismic resilience of communities. *Earthquake Spectra 19*(4), 733–752.",
    "CAL FIRE (2025). *Incident Archive, 2020–2025*. California Department of Forestry and Fire Protection.",
    "Caltrans (2015, September). System efficiency relies on incident clearance. *The Mile Marker*. California Department of Transportation.",
    "Caltrans (2025, January). *District 7 Mobility Performance Report, Fourth Quarter 2024*. California Department of Transportation.",
    "CCSF (2023, September 11). *Application to Rehear Resolution TL-19145*, Rulemaking 12-12-011. City and County of San Francisco, before the California Public Utilities Commission.",
    "LA County (2020). *County of Los Angeles All-Hazards Mitigation Plan*. Chief Executive Office, Office of Emergency Management.",
    "CPUC (2024). *Public Safety Power Shutoff Post-Event Reports, 2024*. California Public Utilities Commission.",
    "Crosstown (2019, February 6). The LA freeway with the most Sigalerts. University of Southern California. (Counts from the California Highway Patrol.)",
    "EPA (2021). *Fuel Economy of the 2021 Jaguar I-PACE*. U.S. Environmental Protection Agency and Department of Energy, fueleconomy.gov.",
    "EIA (2026). *Annual Electric Power Industry Report, Form EIA-861, 2022–2025: Reliability*. U.S. Energy Information Administration.",
    "FHWA (2018). *2017 National Household Travel Survey*. Federal Highway Administration.",
    "Field, E. H. and 2014 Working Group on California Earthquake Probabilities (2015). *UCERF3: A New Earthquake Forecast for California’s Complex Fault System*. Fact Sheet 2015–3009. U.S. Geological Survey.",
    "Hranac, R., E. Sterzin, D. Krechmer, H. Rakha, and M. Farzaneh (2006). *Empirical Studies on Traffic Flow in Inclement Weather*. FHWA-HOP-07-073. Federal Highway Administration.",
    "Kusano, K. D., J. M. Scanlon, Y.-H. Chen, T. L. McMurry, T. Gode, and T. Victor (2025). Comparison of Waymo Rider-Only crash rates by crash type to human benchmarks at 56.7 million miles. *Traffic Injury Prevention 26*(sup1).",
    "LADOT (2016). *Los Angeles Signal Synchronization: Fact Sheet*. Los Angeles Department of Transportation.",
    "LADWP (2026). *2025–26 Power Infrastructure Plan*. Los Angeles Department of Water and Power.",
    "Mauch, M. and A. Skabardonis (2022). *California’s Freeway Service Patrol Program: Management Information System Annual Report, FY 2020–21*. Institute of Transportation Studies, University of California.",
    "Mohan, A., S. Sripad, P. Vaishnav, and V. Viswanathan (2020). Trade-offs between automation and light vehicle electrification. *Nature Energy 5*(7), 543–549.",
    "NHTSA (2025). *Fatality Analysis Reporting System, 2020–2024*. National Highway Traffic Safety Administration.",
    "NOAA (2021). *U.S. Climate Normals, 1991–2020: Los Angeles Downtown/USC*. National Centers for Environmental Information.",
    "Qiu, L. and W. A. Nixon (2008). Effects of adverse weather on traffic crashes: Systematic review and meta-analysis. *Transportation Research Record 2055*(1), 139–146.",
    "SafeTREC (2026). *Transportation Injury Mapping System: Los Angeles County, 2022*. University of California, Berkeley.",
    "SCE (2026). *Annual Electric Reliability Report 2025*. Southern California Edison.",
    "Thurner, L., A. Scheidler, F. Schäfer, J.-H. Menke, J. Dollichon, F. Meier, S. Meinecke, and M. Braun (2018). pandapower: An open-source Python tool for convenient modeling, analysis, and optimization of electric power systems. *IEEE Transactions on Power Systems 33*(6), 6510–6521.",
    "TRB (2010). *Highway Capacity Manual 2010*. Transportation Research Board.",
    "Voltera (2026, December 10). *Voltera Opens 12 Charging Hubs for Electric Ride-Hail and Robotaxi Fleets in 2026*. Press release.",
    "Waymo (2025, December 23). Autonomously navigating the real world: Lessons from the PG&E outage. *Waypoint: The official Waymo blog*.",
    "Waymo (2026a, January 30). *Response of Waymo LLC to the Administrative Law Judge’s Ruling of January 12, 2026*, Rulemaking 25-08-013. California Public Utilities Commission.",
    "Waymo (2026b, February 17). *Letter to Senator Edward J. Markey on remote assistance*.",
    "Zhao, M., A. Sharma, E. Smaglik, and T. Overman (2015). Traffic signal battery backup systems: Use of event-based traffic controller logs in performance-based investment programming. *Transportation Research Record 2488*(1), 53–61.",
]
CAPTION = ("Parameters of the model. Assumed = chosen for this study; "
           "calibrated = fitted to the quantity named.")
FIG_CAPTION = ("How the model works. The grid is solved first; its dark signals and depot power then drive the "
               "minute-by-minute simulation of roads, fleets and depots. q = flow, c = capacity, t₀ = free-flow time.")


def write_csv():
    with open(CSV, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["group", "parameter", "value", "source"])
        for g, rs in rows():
            w.writerows([g, *r] for r in rs)


def write_docx(template, out):
    """Figure 1 and Table 1 in the ESREL template's page, type and caption style; full width, 9 pt."""
    from docx import Document
    from docx.enum.section import WD_SECTION
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Mm, Pt
    d = Document(template)
    body = d.element.body
    last = body.sectPr
    for el in list(body):
        if el is not last:
            body.remove(el)
    cols = last.find(qn("w:cols"))
    if cols is not None:
        last.remove(cols)                                  # one column: figure and table span the page
    sec = d.sections[0]
    width = sec.page_width - sec.left_margin - sec.right_margin

    def runs(p, text, size=9, bold=False):
        """*...* is italic, x^4 superscript."""
        for i, part in enumerate(text.split("*")):
            for j, bit in enumerate(part.split("^")):
                sup, rest = (bit[:1], bit[1:]) if j else ("", bit)
                for s, isup in ((sup, True), (rest, False)):
                    if not s:
                        continue
                    r = p.add_run(s)
                    r.font.name, r.font.size, r.bold, r.italic = "Times New Roman", Pt(size), bold, i % 2 == 1
                    r._r.get_or_add_rPr().get_or_add_rFonts().set(qn("w:cs"), "Times New Roman")
                    r.font.superscript = isup or None
        return p

    def para(text="", align=None, before=0, after=0, size=9, bold=False, keep=False):
        p = runs(d.add_paragraph(), text, size, bold)
        f = p.paragraph_format
        f.space_before, f.space_after, f.line_spacing, f.first_line_indent = Pt(before), Pt(after), 1.0, Mm(0)
        f.left_indent = f.right_indent = Mm(0)
        f.keep_with_next = keep
        if align is not None:
            p.alignment = align
        return p

    p = para(align=WD_ALIGN_PARAGRAPH.CENTER, keep=True)
    p.add_run().add_picture(os.path.join(HERE, "figures", "fig1_architecture.png"), width=min(width, Mm(146)))
    for side in "TBLR":
        d.inline_shapes[0]._inline.set("dist" + side, "0")
    d.inline_shapes[0]._inline.docPr.set("descr", FIG_CAPTION)
    para("Fig. 1. " + FIG_CAPTION, before=6)
    d.add_page_break()

    para("Table 1. " + CAPTION, after=4, keep=True)
    W = [Mm(33), Mm(69), Mm(44)]

    def new_table():
        t = d.add_table(rows=0, cols=3)
        t.alignment, t.autofit = WD_TABLE_ALIGNMENT.CENTER, False
        mar = OxmlElement("w:tblCellMar")                      # narrow side margins, so that fewer rows wrap
        for side in ("left", "right"):
            m = OxmlElement(f"w:{side}")
            m.set(qn("w:w"), "45")
            m.set(qn("w:type"), "dxa")
            mar.append(m)
        t._tbl.tblPr.find(qn("w:tblLayout")).addnext(mar)
        for gc, w in zip(t._tbl.tblGrid.findall(qn("w:gridCol")), W):
            gc.set(qn("w:w"), str(int(w / 635)))
        return t

    def border(cell, **edges):
        tc = cell._tc.get_or_add_tcPr()
        b = OxmlElement("w:tcBorders")
        for e in ("top", "bottom"):
            if e in edges:
                x = OxmlElement(f"w:{e}")
                for k, v in (("val", "single"), ("sz", str(edges[e])), ("space", "0"), ("color", "000000")):
                    x.set(qn(f"w:{k}"), v)
                b.append(x)
        tc.append(b)

    def add(t, cells, bold=False, top=None, bottom=None, merge=False, keep=False):
        r = t.add_row()
        cant = OxmlElement("w:cantSplit")
        r._tr.get_or_add_trPr().append(cant)
        cs = r.cells
        if merge:
            cs = [cs[0].merge(cs[2])]
        for c, s, w in zip(cs, cells, W):
            if not merge:
                c.width = w
            q = c.paragraphs[0]
            runs(q, s, bold=bold)
            q.alignment = WD_ALIGN_PARAGRAPH.LEFT
            f = q.paragraph_format
            f.space_before, f.space_after, f.line_spacing, f.first_line_indent = Pt(0.4), Pt(0.4), 1.0, Mm(0)
            f.keep_with_next = keep
            if top or bottom:
                border(c, **({"top": top} if top else {}), **({"bottom": bottom} if bottom else {}))
        return r

    data = rows()
    cut = [g for g, _ in data].index("Power outages")          # ESREL: a table that runs over gets a "(Continued)" caption
    for part, groups in enumerate((data[:cut], data[cut:])):
        if part:
            d.add_page_break()
            para("Table 1 (Continued).", after=4, keep=True)
        t = new_table()
        add(t, ("Parameter", "Value", "Source"), bold=True, top=8, bottom=4)
        for gi, (g, rs) in enumerate(groups):
            add(t, (g,), bold=True, top=4 if gi else None, merge=True, keep=True)
            for ri, r in enumerate(rs):
                add(t, r, bottom=8 if gi == len(groups) - 1 and ri == len(rs) - 1 else None)
    d.add_page_break()

    para("References for Table 1", before=0, after=3, size=10, bold=True, keep=True)
    for r in sorted(REFS, key=lambda x: x.replace("*", "").lower()):
        q = para(r)
        q.paragraph_format.left_indent, q.paragraph_format.first_line_indent = Mm(4), Mm(-4)
    d.core_properties.title, d.core_properties.author = "Model diagram and parameter table", ""
    d.save(out)


if __name__ == "__main__":
    write_csv()
    if len(sys.argv) > 1:
        write_docx(sys.argv[1], os.path.join(HERE, "results", "model_diagram_and_parameters.docx"))
    print(sum(len(r) for _, r in rows()), "parameters")
