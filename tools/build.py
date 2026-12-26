"""Genera data.json (web) y el Excel a partir de registro.csv.
Uso: python3 tools/build.py  (desde la raíz del repo). Excel en /home/claude/out/.
Trabajadores: no cuentan para el concurso. 'Rumanet' es la referencia (récord del circuito);
'Adultos N' son trabajadores probando karts."""
import csv, json, re, statistics as st, datetime as dt, os
from zoneinfo import ZoneInfo
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REF = {"rumanet"}                       # trabajadores de referencia
EXCL = {"grinch"}                       # fuera del ranking oficial del karting
def trabajador(p): return p.lower() in REF or p.strip().lower() in EXCL or re.fullmatch(r"adultos\s*\d+", p.strip(), re.I) is not None
def motivo(p): return "Trabajador · récord del circuito" if p.lower() in REF else "No aparece en el ranking oficial" if p.strip().lower() in EXCL else "Trabajador probando kart"

R = list(csv.DictReader(open(os.path.join(ROOT, "tools/registro.csv"), encoding="utf-8")))
for r in R: r["pos"] = int(r["pos"]); r["kart"] = int(r["kart"]) if str(r["kart"]).strip() else None; r["tiempo"] = float(r["tiempo"]); r["cuenta"] = not trabajador(r["piloto"])
V = [r for r in R if r["cuenta"]]
W = [r for r in R if not r["cuenta"]]
D = json.load(open(os.path.join(ROOT, "data.json"), encoding="utf-8"))
ME = D["yo"]
days = sorted({r["captura"] for r in R})

# clasificación del concurso (solo los que cuentan)
best = {}
for r in V:
    if r["piloto"] not in best or r["tiempo"] < best[r["piloto"]]["tiempo"]: best[r["piloto"]] = r
# el ranking oficial manda: si publica un tiempo mejor que el de nuestras capturas, se usa (día sin captura)
_op0 = os.path.join(ROOT, "tools", "oficial.csv")
_OF0 = list(csv.DictReader(open(_op0, encoding="utf-8"))) if os.path.exists(_op0) else []
_ult = max((o["fin"] for o in _OF0), default=None)
OFICIAL_EXTRA = []
for o in _OF0:
    if o["fin"] != _ult or trabajador(o["piloto"]): continue
    t = float(o["tiempo"]); b0 = best.get(o["piloto"])
    if b0 is None or t < b0["tiempo"] - 0.0005:
        best[o["piloto"]] = {"piloto": o["piloto"], "tiempo": t, "kart": None, "fecha_vuelta": None, "captura": None, "oficial": f'{o["ini"]}|{o["fin"]}'}
        OFICIAL_EXTRA.append({"piloto": o["piloto"], "tiempo": t, "antes": b0["tiempo"] if b0 else None, "hasta": o["fin"]})
clas = sorted(best.values(), key=lambda r: r["tiempo"])
top = clas[0]
clasif = [{"pos": i + 1, "piloto": r["piloto"], "tiempo": r["tiempo"], "kart": r["kart"], "fecha": r["fecha_vuelta"],
           "gap": round(r["tiempo"] - top["tiempo"], 3), "dias": len({x["captura"] for x in V if x["piloto"] == r["piloto"]}),
           "yo": r["piloto"] == ME, "oficial": r.get("oficial")} for i, r in enumerate(clas)]
for c in clasif: c["dias"] = max(c["dias"], 1)

pordia = []; rec = None; seen = set()
for d in days:
    rows = sorted([r for r in V if r["captura"] == d], key=lambda r: r["tiempo"])
    b = rows[0]
    nuevos = sum(1 for r in rows if r["piloto"] not in seen); seen |= {r["piloto"] for r in rows}
    if rec is None or b["tiempo"] < rec["tiempo"]: rec = b
    old = next((p for p in D.get("pordia", []) if p["fecha"] == d), {})
    pordia.append({"fecha": d, "mejor": b["tiempo"], "ganador": b["piloto"], "kart": b["kart"], "corte": rows[-1]["tiempo"],
                   "media": round(st.mean(r["tiempo"] for r in rows), 3), "lider": rec["piloto"], "record": rec["tiempo"], "nuevos": nuevos,
                   "pista": old.get("pista", ""), "temp": old.get("temp", ""), "validos": len(rows),
                   "top": [{"pos": i + 1, "piloto": r["piloto"], "kart": r["kart"], "tiempo": r["tiempo"]} for i, r in enumerate(rows)],
                   "trabajadores": [{"piloto": r["piloto"], "kart": r["kart"], "tiempo": r["tiempo"], "motivo": motivo(r["piloto"])}
                                    for r in sorted([x for x in W if x["captura"] == d], key=lambda x: x["tiempo"])]})

karts = []
for k in sorted({r["kart"] for r in R if r["kart"] is not None}):
    t = [r["tiempo"] for r in R if r["kart"] == k]; b = min((r for r in R if r["kart"] == k), key=lambda r: r["tiempo"])
    karts.append({"kart": k, "veces": len(t), "mejor": min(t), "piloto": b["piloto"], "media": round(st.mean(t), 3),
                  "desv": round(st.stdev(t), 3) if len(t) > 1 else None,
                  "score": round(st.mean(t) + (st.stdev(t) if len(t) > 1 else 0), 3) if len(t) >= 3 else None})
karts.sort(key=lambda k: k["mejor"])
sc = [k for k in karts if k["score"] is not None]

refs = [r for r in W if r["piloto"].lower() in REF]
rb = min(refs, key=lambda r: r["tiempo"]) if refs else None
corte_mes = clasif[9]["tiempo"] if len(clasif) >= 10 else None
M = D.get("mis") or {}
mibest = M.get("mejor")
if mibest is not None:
    M["puesto"] = sum(1 for c in clasif if not c["yo"] and c["tiempo"] < mibest) + 1
    M["falta_record"] = round(mibest - top["tiempo"], 3)
    M["falta_top10"] = round(max(0, mibest - corte_mes), 3) if corte_mes else None
    otros = [c for c in clasif if not c["yo"]]
    M["ventaja"] = round(otros[0]["tiempo"] - mibest, 3) if otros else None
    M["segundo"] = otros[0]["piloto"] if otros else None

D.update({
    "actualizado": dt.datetime.now(ZoneInfo("Europe/Madrid")).strftime("%d/%m/%Y %H:%M"),
    "record": {"tiempo": top["tiempo"], "piloto": top["piloto"], "kart": top["kart"], "fecha": top["fecha_vuelta"]},
    "clasificacion": clasif, "oficial_extra": OFICIAL_EXTRA, "pordia": pordia, "karts": karts,
    "kart_recomendado": min(sc, key=lambda k: k["score"])["kart"] if sc else None,
    "referencia": {"piloto": rb["piloto"], "tiempo": rb["tiempo"], "kart": rb["kart"], "fecha": rb["fecha_vuelta"],
                   "gap_lider": round(top["tiempo"] - rb["tiempo"], 3)} if rb else None,
    "mis": M,
})
D["prevision"] = {**(D.get("prevision") or {}), "dias": len(days)}
import sys; sys.path.insert(0, os.path.join(ROOT, "tools"))
from analisis import analizar, estadisticas, mas_analisis, seguimiento, riesgo_historico, ABIERTOS, FIN
_now = dt.datetime.now(ZoneInfo("Europe/Madrid"))
_cr = (D.get("cierre_antes") or {}).get(_now.date().isoformat())   # cerró antes (lluvia…)
_hoy = _now.date() + dt.timedelta(days=1) if (_cr and _now.strftime("%H:%M") >= _cr) or _now.hour >= 21 or (_now.hour >= 20 and _now.date().day in (3,6,7,8,10,13,17,20,21,22,27)) else _now.date()  # tras el cierre, cuenta desde mañana
while _hoy.isoformat() in (D.get("sin_tiempos") or {}): _hoy += dt.timedelta(days=1)   # día sin tiempos = ya no cuenta
D["analisis"] = analizar(V, W, R, days, ME, _hoy)
D["analisis"].update(estadisticas(V, R, days, ME, set(D["analisis"]["lentos"]), D.get("historico"), D.get("noviembre"), D.get("podio_2025")))
D["analisis"]["mas"] = mas_analisis(V, R, days, ME, set(D["analisis"]["lentos"]), D.get("mis") or {})
# capturas con hora (varias por día)
_cp = os.path.join(ROOT, "tools", "capturas.csv")
CAP = []
if os.path.exists(_cp):
    for c in csv.DictReader(open(_cp, encoding="utf-8")):
        c["tiempo"] = float(c["tiempo"]); c["pos"] = int(c["pos"]); CAP.append(c)
CAP = [c for c in CAP if not trabajador(c["piloto"])]
D["capturas"] = {}
for c in CAP:
    D["capturas"].setdefault(c["fecha"], {}).setdefault(c["hora"], []).append({"pos": c["pos"], "piloto": c["piloto"], "kart": c["kart"], "tiempo": c["tiempo"]})
_mi = min((r["tiempo"] for r in V if r["piloto"] == ME), default=None)
# los tiempos del ranking oficial sin captura también cuentan en «rivales en forma»
for _e in OFICIAL_EXTRA:
    _rv = D["analisis"].get("rivales") or []
    _x = next((x for x in _rv if x["piloto"] == _e["piloto"]), None)
    _g = round(_e["tiempo"] - _mi, 3) if _mi else None
    if _x is None and _g is not None and _g <= 0.7:
        _x = {"piloto": _e["piloto"], "dias": 1, "ultimo": _e["hasta"], "kart": None, "mejora": None}; _rv.append(_x)
    if _x:
        _x.update(mejor=_e["tiempo"], gap=_g, nivel="alto" if _g <= 0.4 else "medio" if _g <= 0.7 else "vigilar")
        if _e.get("antes"): _x["mejora"] = round(_e["antes"] - _e["tiempo"], 3)
    _rv.sort(key=lambda x: x["gap"])
D["analisis"]["seguimiento"] = seguimiento(V, CAP, ME, _mi, OFICIAL_EXTRA, {c["piloto"] for c in clasif[:8] if not c["yo"]})
D["analisis"]["riesgo_hist"] = riesgo_historico(V, days, ME, set(D["analisis"]["lentos"]), ABIERTOS, lambda d: dt.date(2026, 12, 27) if d < dt.date(2026, 12, 23) else FIN)  # el 23/12 alargaron el concurso al 30
# proyección por tandas de los rivales de los que sabemos cuántas veces van
from analisis import proyeccion
_ab_q = len([x for x in ABIERTOS if _hoy.day <= x and x <= FIN.day and _hoy.month == 12])
_ab_p = len([x for x in ABIERTOS if x < _hoy.day])
for _s in D["analisis"]["seguimiento"]:
    _inf = (D.get("info_rivales") or {}).get(_s["piloto"])
    if _inf:
        _p1 = min(r["captura"] for r in V if r["piloto"] == _s["piloto"])
        _s["proyeccion"] = proyeccion(_s, _inf, _mi, _ab_q, len([x for x in ABIERTOS if int(_p1[8:10]) <= x < _hoy.day]))
# récords de siempre: se actualizan con los tiempos de diciembre (la lista base es la captura del karting)
_H = {h[0]: list(h) for h in D.get("historico") or []}
for r in R:
    if r["piloto"].lower() == "grinch": continue
    t = float(r["tiempo"]); h = _H.get(r["piloto"])
    if (h is None or t < h[1]) and (len(_H) < 10 or t < max(x[1] for x in _H.values())):
        _H[r["piloto"]] = [r["piloto"], t, int(r["kart"]) if r["kart"] else None, r["captura"]]
D["historico"] = sorted(_H.values(), key=lambda h: h[1])[:10]
# días abiertos sin tiempos (lluvia…): el riesgo baja porque queda un día menos
_pd = (D["analisis"].get("prob") or {}).get("p_dia")
for _f, _m in sorted((D.get("sin_tiempos") or {}).items()):
    if _pd is None or any(x["fecha"] == _f for x in D["analisis"]["riesgo_hist"]): continue
    _fd = dt.date.fromisoformat(_f); _fin = dt.date(2026, 12, 27) if _fd < dt.date(2026, 12, 23) else FIN
    _prev = [x for x in D["analisis"]["riesgo_hist"] if x["fecha"] < _f and x.get("p_dia") is not None]
    _pd = _prev[-1]["p_dia"] if _prev else _pd
    _q = [x for x in ABIERTOS if dt.date(2026, 12, x) > _fd and dt.date(2026, 12, x) <= _fin]
    D["analisis"]["riesgo_hist"].append({"fecha": _f, "riesgo": D["analisis"]["prob"]["p_total"] if len(_q) == D["analisis"]["prob"].get("dias_quedan") else round(1 - (1 - _pd) ** len(_q), 4), "dias_quedan": len(_q),
                                          "mi_mejor": _mi, "sin_tiempos": _m})
D["analisis"]["riesgo_hist"].sort(key=lambda x: x["fecha"])
# el día de hoy aún no ha cerrado: su punto del historial = riesgo actual
_rh = D["analisis"]["riesgo_hist"]
if _rh and _rh[-1]["fecha"] == _now.date().isoformat() and _hoy == _now.date():
    _rh[-1]["riesgo"] = D["analisis"]["prob"]["p_total"]; _rh[-1]["dias_quedan"] = D["analisis"]["prob"]["dias_quedan"]; _rh[-1]["provisional"] = True
# plan de tandas para el último día (con mis vueltas)
from analisis import plan_tandas, comparar_oficial
_sg = (D["analisis"]["seguimiento"] or [{}])[0]; _aj = _sg.get("ajuste") or {}
_um = [("Tu récord", _mi), ("Límite estimado de " + _sg["piloto"], _aj.get("limite")) if _sg else ("", None),
       ("A salvo (optimista de " + _sg["piloto"] + ")", min(_aj["optimista"], _mi) if _aj.get("optimista") and _mi else None) if _sg else ("", None),
       ("48.000", 48.0)]
D["analisis"]["plan"] = plan_tandas(D.get("mis") or {}, _um, (D.get("mis") or {}).get("gasto"), (D.get("mis") or {}).get("tandas_pagadas"))
# ranking semanal oficial del karting (tools/oficial.csv) comparado con nuestras capturas
_op = os.path.join(ROOT, "tools", "oficial.csv")
OF = [dict(o, pos=int(o["pos"]), tiempo=float(o["tiempo"])) for o in csv.DictReader(open(_op, encoding="utf-8"))] if os.path.exists(_op) else []
OF = [o for o in OF if not trabajador(o["piloto"])]
# rangos que no son una semana (p. ej. acumulado 01–13): se comparan con la clasificación hasta esa fecha
_sem = list(D["analisis"]["semanas"])
for (_i, _f) in sorted({(o["ini"], o["fin"]) for o in OF}):
    if not any(x["ini"] == _i and x["fin"] == _f for x in _sem):
        _b = {}
        for r in V:
            if _i <= r["captura"] <= _f and (r["piloto"] not in _b or r["tiempo"] < _b[r["piloto"]]["tiempo"]): _b[r["piloto"]] = r
        _top = sorted(_b.values(), key=lambda r: r["tiempo"])[:10]
        _sem = [x for x in _sem if x["ini"] != _i] + [{"ini": _i, "fin": _f, "top": [{"pos": k + 1, "piloto": r["piloto"], "tiempo": r["tiempo"], "kart": r["kart"]} for k, r in enumerate(_top)]}]
D["analisis"]["oficial"] = comparar_oficial(OF, _sem)
# resumen del concurso (provisional hasta el cierre del 27/12, final después)
_fin = dt.datetime.combine(FIN, dt.time(20, 0), ZoneInfo("Europe/Madrid"))
_yo = next((c for c in clasif if c["yo"]), None)
_lid = [p["fecha"] for p in pordia if p["lider"] == ME]
_kw = {}
for p in pordia: _kw[p["kart"]] = _kw.get(p["kart"], 0) + 1
_gasto = (D.get("mis") or {}).get("gasto") or 0
_premio = D["premios"][_yo["pos"] - 1] if _yo and _yo["pos"] <= len(D.get("premios") or []) else None
D["resumen"] = {
    "final": _now >= _fin, "puesto": _yo["pos"] if _yo else None, "tiempo": _yo["tiempo"] if _yo else None,
    "premio": _premio, "valor_premio": D.get("jamon") if _yo and _yo["pos"] == 1 else None,
    "segundo": clasif[1]["piloto"] if _yo and _yo["pos"] == 1 and len(clasif) > 1 else clasif[0]["piloto"],
    "margen": round(clasif[1]["tiempo"] - _yo["tiempo"], 3) if _yo and _yo["pos"] == 1 and len(clasif) > 1 else (round(_yo["tiempo"] - clasif[0]["tiempo"], 3) if _yo else None),
    "lider_desde": _lid[0] if _lid else None, "dias_lider": len(_lid), "dias_datos": len(days),
    "visitas": len({v["fecha"] for v in (D.get("mis") or {}).get("vueltas", [])}), "tandas": (D.get("mis") or {}).get("tandas_pagadas"),
    "vueltas": len((D.get("mis") or {}).get("vueltas", [])), "gasto": _gasto,
    "balance": (D.get("jamon") or 0) - _gasto if _yo and _yo["pos"] == 1 else -_gasto,
    "pilotos": len(clasif), "vueltas_registradas": len(V),
    "kart_mas_ganador": max(_kw, key=_kw.get) if _kw else None, "kart_veces": max(_kw.values()) if _kw else 0,
    "podio": [{"pos": c["pos"], "piloto": c["piloto"], "tiempo": c["tiempo"], "kart": c["kart"]} for c in clasif[:5]],
    "vs_2025": round(_yo["tiempo"] - D["record_2025"], 3) if _yo and D.get("record_2025") else None,
}
# modelo v2: riesgo por rival + simulación de los días que quedan
import modelo
_rest = [f"2026-12-{x:02d}" for x in ABIERTOS if dt.date(2026, 12, x) >= _hoy and dt.date(2026, 12, x) <= FIN and f"2026-12-{x:02d}" not in (D.get("sin_tiempos") or {})]
_P = modelo.params(clasif, V, OFICIAL_EXTRA, set(D["analisis"]["lentos"]), _rest, FIN.isoformat(), D.get("tiempo_previsto") or {},
                   D.get("info_rivales") or {}, D["analisis"].get("plan"), _mi, _hoy.isoformat(),
                   D.get("historico") or [], D["analisis"].get("seguimiento") or [])
D["modelo"] = {"params": _P, "planes_def": modelo.PLANES, **modelo.resultados(_P)}
# prueba del modelo: con lo que sabíamos al cierre del 13/12, ¿qué preveía para del 17 al 23? ¿y qué pasó?
_V13 = [r for r in V if r["captura"] <= "2026-12-13"]
_b13 = {}
for r in _V13:
    if r["piloto"] not in _b13 or r["tiempo"] < _b13[r["piloto"]]["tiempo"]: _b13[r["piloto"]] = r
_cl13 = [{"piloto": r["piloto"], "tiempo": r["tiempo"], "yo": r["piloto"] == ME} for r in sorted(_b13.values(), key=lambda r: r["tiempo"])]
_sg13 = seguimiento(_V13, [c for c in CAP if c["fecha"] <= "2026-12-13"], ME, _mi)
_tp13 = {"2026-12-17": {"lluvia": 100}, "2026-12-18": {"lluvia": 100}, "2026-12-19": {"lluvia": 90}, "2026-12-20": {"lluvia": 50, "rachas": 50}}
_P13 = modelo.params(_cl13, _V13, [], set(x for x in D["analisis"]["lentos"] if x <= "2026-12-13"),
                     ["2026-12-17", "2026-12-18", "2026-12-19", "2026-12-20", "2026-12-21", "2026-12-22", "2026-12-23"], "2026-12-27",
                     _tp13, {k: v for k, v in (D.get("info_rivales") or {}).items() if k == "pau senna"}, D["analisis"].get("plan"), _mi, "2026-12-14",
                     D.get("historico") or [], _sg13)
_vis = {x["piloto"]: len({r["captura"] for r in V if r["piloto"] == x["piloto"] and "2026-12-17" <= r["captura"] <= "2026-12-23"})
        + sum(1 for e in OFICIAL_EXTRA if e["piloto"] == x["piloto"]) for x in _P13["rivales"]}
_nuevos = [r["piloto"] for r in V if "2026-12-17" <= r["captura"] <= "2026-12-23" and 0 < r["tiempo"] - _mi < 0.4 and r["piloto"] not in _b13]
D["modelo"]["backtest"] = modelo.backtest(_P13, {"desde": "2026-12-13", "hasta": "2026-12-23", "te_pasaron": any(c["tiempo"] < _mi for c in clasif if not c["yo"]),
                                               "visitas_reales": _vis, "nuevos_reales": sorted(set(_nuevos))})
# calibración: si en la prueba los rivales vinieron menos (o más) de lo previsto, se corrige su frecuencia de visitas
_bt = D["modelo"]["backtest"]; _er = sum(_bt["visitas_esperadas"].values()); _rr = sum(_bt["visitas_reales"].values())
_f = round((_rr + 2) / (_er + 2), 2)
for _r in _P["rivales"]: _r["p_dia"] = round(_r["p_dia"] * _f, 3)
_P["calibracion"] = {"factor": _f, "esperadas": round(_er, 1), "reales": _rr}
D["modelo"] = {"params": _P, "planes_def": modelo.PLANES, **modelo.resultados(_P), "backtest": _bt}
# objetivo vigente: el tiempo para estar a salvo (sustituye al 48.900 de principios de mes)
_sv = next((o["tiempo"] for o in ((D["analisis"].get("plan") or {}).get("objetivos") or []) if "salvo" in o["nombre"]), None)
if _sv: D["objetivo"] = _sv
# kart recomendado: el más rápido respecto a la mediana de su día, con muestra suficiente
D["kart_recomendado"] = next((k["kart"] for k in D["analisis"]["karts"] if k["fiable"]), D.get("kart_recomendado"))
json.dump(D, open(os.path.join(ROOT, "data.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("data.json:", len(clasif), "pilotos que cuentan,", len(W), "vueltas de trabajadores,", len(days), "días")

# ---------------- Excel ----------------
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter as L
from openpyxl.formatting.rule import FormulaRule
FN = "Arial"; RED = "C00000"
f = lambda **k: Font(name=FN, **k)
th = Side(style="thin", color="D9D9D9"); BD = Border(top=th, bottom=th, left=th, right=th)
CEN = Alignment(horizontal="center", vertical="center")
GREY = PatternFill("solid", fgColor="EDEDED")
wb = Workbook()

def header(ws, cols, widths, row=1):
    for i, (c, w) in enumerate(zip(cols, widths), 1):
        x = ws.cell(row, i, c); x.font = f(bold=True, color="FFFFFF"); x.fill = PatternFill("solid", fgColor=RED)
        x.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True); x.border = BD
        ws.column_dimensions[L(i)].width = w
    ws.row_dimensions[row].height = 30; ws.freeze_panes = ws.cell(row + 1, 1)

# Registro
wr = wb.active; wr.title = "Registro"
header(wr, ["Fecha captura", "Actividad", "Grupo", "Periodo", "Pos. app", "Piloto", "Kart", "Fecha vuelta", "Tiempo (s)", "Cuenta para el concurso", "Motivo"],
       [13, 14, 10, 9, 8, 18, 7, 13, 11, 12, 30])
for i, r in enumerate(R, 2):
    vals = [dt.date.fromisoformat(r["captura"]), r["actividad"], r["grupo"], r["periodo"], r["pos"], r["piloto"], r["kart"],
            dt.date.fromisoformat(r["fecha_vuelta"]), r["tiempo"], "Sí" if r["cuenta"] else "No", "" if r["cuenta"] else motivo(r["piloto"])]
    for j, v in enumerate(vals, 1):
        c = wr.cell(i, j, v); c.font = f(); c.border = BD; c.alignment = CEN
        if j in (1, 8): c.number_format = "dd/mm/yyyy"
        if j == 9: c.number_format = "0.000"
    if not r["cuenta"]:
        for j in range(1, 12): wr.cell(i, j).fill = GREY; wr.cell(i, j).font = f(italic=True, color="7F7F7F")
N = len(R) + 1
RP, RK, RT, RC, RD = f"Registro!$F$2:$F${N}", f"Registro!$G$2:$G${N}", f"Registro!$I$2:$I${N}", f"Registro!$J$2:$J${N}", f"Registro!$A$2:$A${N}"
wr.auto_filter.ref = f"A1:K{N}"

# Clasificación (solo los que cuentan)
wc = wb.create_sheet("Clasificación")
header(wc, ["Pos.", "Piloto", "Mejor vuelta (s)", "Kart", "Fecha", "A 1º (s)", "A Rumanet (s)", "Días en top", "Vueltas"], [6, 20, 13, 7, 12, 10, 12, 10, 9])
for i, c in enumerate(clasif, 2):
    p = f'B{i}'
    row = [f"=RANK(C{i},$C$2:$C${len(clasif)+1},1)", c["piloto"],
           f'=_xlfn.MINIFS({RT},{RP},{p},{RC},"Sí")',
           f'=INDEX({RK},MATCH(1,INDEX(({RP}={p})*({RT}=C{i}),0),0))',
           f'=INDEX(Registro!$H$2:$H${N},MATCH(1,INDEX(({RP}={p})*({RT}=C{i}),0),0))',
           f"=C{i}-$C$2", f"=C{i}-Resumen!$C$9", f'=COUNTIFS({RP},{p},{RC},"Sí")', f'=COUNTIFS({RP},{p},{RC},"Sí")']
    for j, v in enumerate(row, 1):
        x = wc.cell(i, j, v); x.font = f(bold=(j == 2)); x.border = BD; x.alignment = CEN
        x.number_format = {3: "0.000", 5: "dd/mm/yyyy", 6: '+0.000;-0.000;"—"', 7: '+0.000;-0.000;"—"'}.get(j, "General")
    if c["yo"]:
        for j in range(1, 10): wc.cell(i, j).fill = PatternFill("solid", fgColor="E2EFDA")
for k, col in ((2, "FFE699"), (3, "E7E6E6"), (4, "F8CBAD")):
    for j in range(1, 10): wc.cell(k, j).fill = PatternFill("solid", fgColor=col)
wc.cell(len(clasif) + 3, 1, "No cuentan los trabajadores (Rumanet y los 'Adultos N'). Rumanet se usa como referencia del circuito.").font = f(italic=True, color="7F7F7F", size=9)
# "Días en top" = días distintos
for i, c in enumerate(clasif, 2): wc.cell(i, 8).value = c["dias"]; wc.cell(i, 8).font = f(color="0000FF")

# Por día
wd = wb.create_sheet("Por día")
header(wd, ["Fecha", "Ganador", "Kart", "Mejor (s)", "Peor válido (s)", "Media (s)", "Válidos", "Nuevos", "Líder del concurso", "Récord concurso (s)", "Mejor trabajador", "Tiempo trab. (s)"],
       [12, 16, 7, 10, 11, 10, 8, 8, 16, 12, 16, 12])
for i, p in enumerate(pordia, 2):
    d0 = dt.date.fromisoformat(p["fecha"]); tw = p["trabajadores"][0] if p["trabajadores"] else None
    row = [d0, p["ganador"], p["kart"], f'=_xlfn.MINIFS({RT},{RD},A{i},{RC},"Sí")', f'=_xlfn.MAXIFS({RT},{RD},A{i},{RC},"Sí")',
           f'=AVERAGEIFS({RT},{RD},A{i},{RC},"Sí")', f'=COUNTIFS({RD},A{i},{RC},"Sí")', p["nuevos"], p["lider"],
           f'=_xlfn.MINIFS({RT},{RD},"<="&A{i},{RC},"Sí")', tw["piloto"] if tw else "—", tw["tiempo"] if tw else "—"]
    for j, v in enumerate(row, 1):
        x = wd.cell(i, j, v); x.font = f(); x.border = BD; x.alignment = CEN
        x.number_format = {1: "dd/mm/yyyy", 4: "0.000", 5: "0.000", 6: "0.000", 10: "0.000", 12: "0.000"}.get(j, "General")

# Pilotos (todos, con marca de trabajador)
wp = wb.create_sheet("Pilotos")
header(wp, ["Piloto", "Tipo", "Mejor (s)", "Media (s)", "Vueltas", "Karts usados"], [20, 26, 11, 11, 9, 16])
allp = sorted({r["piloto"] for r in R}, key=lambda p: min(r["tiempo"] for r in R if r["piloto"] == p))
for i, p in enumerate(allp, 2):
    ks = sorted({r["kart"] for r in R if r["piloto"] == p and r["kart"] is not None})
    row = [p, "Concursante" if not trabajador(p) else motivo(p), f"=_xlfn.MINIFS({RT},{RP},A{i})", f"=AVERAGEIFS({RT},{RP},A{i})", f"=COUNTIF({RP},A{i})", ", ".join(map(str, ks))]
    for j, v in enumerate(row, 1):
        x = wp.cell(i, j, v); x.font = f(italic=trabajador(p), color="7F7F7F" if trabajador(p) else "000000"); x.border = BD; x.alignment = CEN
        if j in (3, 4): x.number_format = "0.000"

# Karts (con todas las vueltas: también sirven las de trabajadores para saber qué kart va mejor)
wk = wb.create_sheet("Karts")
header(wk, ["Kart", "Veces", "Mejor (s)", "Media (s)", "Quién hizo el mejor"], [7, 8, 11, 11, 20])
for i, k in enumerate(sorted(karts, key=lambda k: k["mejor"]), 2):
    row = [k["kart"], f"=COUNTIF({RK},A{i})", f"=_xlfn.MINIFS({RT},{RK},A{i})", f"=AVERAGEIF({RK},A{i},{RT})", k["piloto"]]
    for j, v in enumerate(row, 1):
        x = wk.cell(i, j, v); x.font = f(); x.border = BD; x.alignment = CEN
        if j in (3, 4): x.number_format = "0.000"
wk.cell(len(karts) + 3, 1, "Aquí sí cuentan las vueltas de los trabajadores: sirven para saber qué karts van mejor.").font = f(italic=True, color="7F7F7F", size=9)

# Resumen
ws = wb.create_sheet("Resumen", 0)
ws.column_dimensions["A"].width = 3; ws.column_dimensions["B"].width = 30; ws.column_dimensions["C"].width = 16; ws.column_dimensions["D"].width = 30
ws["B2"] = "Karting Salou · Xmas Challenge 2026 (hasta el 27/12/2026)"; ws["B2"].font = f(bold=True, size=14, color=RED)
nC = len(clasif) + 1
lines = [
    (4, "Líder del concurso", "=Clasificación!B2", None),
    (5, "Tiempo a batir (s)", "=Clasificación!C2", "0.000"),
    (6, "Kart del líder", "=Clasificación!D2", None),
    (7, "Corte del top 10 (s)", f"=IFERROR(SMALL(Clasificación!$C$2:$C${nC},10),\"menos de 10 pilotos\")", "0.000"),
    (9, "Referencia: Rumanet (s)", f'=_xlfn.MINIFS({RT},{RP},"Rumanet")', "0.000"),
    (10, "Líder vs Rumanet (s)", "=C5-C9", '+0.000;-0.000;"—"'),
    (11, "Mi mejor 2026 (s)", D.get("objetivo"), "0.000"),
    (12, "Mi mejor vs líder (s)", "=C11-C5", '+0.000;-0.000;"—"'),
    (13, "Pilotos que cuentan", f"=COUNTA(Clasificación!B2:B{nC})", None),
    (14, "Días con datos", len(days), None),
]
for r, k, v, fmt in lines:
    ws.cell(r, 2, k).font = f(bold=True); c = ws.cell(r, 3, v); c.font = f(color="0000FF" if not str(v).startswith("=") else "000000"); c.alignment = CEN
    if fmt: c.number_format = fmt
ws["D9"] = "Trabajador: no participa, pero tiene el récord del circuito"; ws["D9"].font = f(italic=True, color="7F7F7F", size=9)
ws["D11"] = "Récord personal (13/07/2026, kart 2)"; ws["D11"].font = f(italic=True, color="7F7F7F", size=9)
ws["B16"] = "No cuentan para el concurso: Rumanet (trabajador, récord del circuito) ni los 'Adultos N' (trabajadores probando karts). Salen en gris en Registro."
ws["B16"].font = f(italic=True, color="7F7F7F", size=9)
for w in wb.worksheets: w.sheet_properties.tabColor = RED if w.title in ("Resumen", "Clasificación") else "595959"
out = "/home/claude/out/Karting_Salou_Top10_Diciembre2026.xlsx"
wb.save(out); print("excel:", out)
