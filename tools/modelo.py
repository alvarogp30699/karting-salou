"""Modelo v2: riesgo por rival + simulación de los días que quedan (Monte Carlo).
La misma simulación está en index.html (JS) para poder tocar los botones «¿vuelve?» y el plan."""
import random, math, datetime as dt

VUELVE = {"si": 1.0, "quiza": 0.45, "no": 0.08}
PRECIO = 18
VALOR_PREMIO = 200   # jamón de más de 200 €

def params(clasif, V, extra, lentos, abiertos_rest, cierre, tiempo, info, plan_mis, me_best, hoy, historico=(), seguimiento=()):
    """Parámetros del modelo a partir de los datos."""
    norm_days = sorted({r["captura"] for r in V if r["captura"] not in lentos})
    rivales = []
    for c in clasif:
        if c["yo"] or len(rivales) >= 8: continue
        p = c["piloto"]
        dias = sorted({r["captura"] for r in V if r["piloto"] == p} | {e["hasta"] for e in extra if e["piloto"] == p and False})
        visitas = len(dias) + sum(1 for e in extra if e["piloto"] == p)
        primero = dias[0] if dias else hoy
        abiertos_desde = len([d for d in sorted({r["captura"] for r in V}) if d >= primero])
        p_dia = (visitas + 1) / (abiertos_desde + 5)                 # visitas por día abierto, con prior
        inf = info.get(p, {})
        gap = c["tiempo"] - me_best
        # mejora esperada en una visita: más margen cuanto más lejos de su suelo (~48.0)
        g_mu = max(0.02, 0.22 * (c["tiempo"] - 48.0))
        g_sd = 0.12
        hist = next((h[1] for h in historico if h[0] == p), None)        # su mejor tiempo de siempre (verano)
        if hist is not None and hist < c["tiempo"]:
            g_mu, g_sd = min(g_mu, max(0.02, (c["tiempo"] - hist) * 0.7)), 0.07
        sg = next((x for x in seguimiento if x["piloto"] == p and x.get("ajuste")), None)
        if sg:                                                             # ya se ve su techo: mejora poco y con poca variación
            g_mu, g_sd = max(0.02, sg["mejor"] - sg["ajuste"]["limite"]), 0.06
        if inf.get("ajuste_visita") is not None: g_mu = inf["ajuste_visita"]
        if inf.get("tope"): g_mu, g_sd = 0.02, 0.07
        defecto = inf.get("vuelve", "si")
        rivales.append({"piloto": p, "mejor": c["tiempo"], "gap": round(gap, 3), "visitas": visitas, "p_dia": round(min(0.6, p_dia * inf.get("ganas", 1.0)), 3),
                        "g_mu": round(g_mu, 3), "g_sd": g_sd, "vuelve": defecto, "nota": inf.get("nota")})
    dias = []
    for d in abiertos_rest:
        t = tiempo.get(d, {})
        seco = 1 - (t.get("lluvia", 0) / 100)
        viento = 0.08 if t.get("rachas", 0) >= 45 else 0.0
        afluencia = 1.6 if d == cierre else (1.2 if dt.date.fromisoformat(d).weekday() >= 5 else 1.0)
        dias.append({"fecha": d, "seco": round(seco, 2), "viento": viento, "afluencia": afluencia})
    # pilotos rápidos nuevos: en los días normales desde el 05/12, ¿cuántos aparecieron a <0,4 s de mi récord?
    primeros = {}
    for r in sorted(V, key=lambda r: r["captura"]): primeros.setdefault(r["piloto"], r)
    nuevos = [r for r in primeros.values() if r["captura"] not in lentos and r["captura"] > "2026-12-04" and 0 < r["tiempo"] - me_best < 0.4]
    n_norm = len([d for d in norm_days if d > "2026-12-04"])
    PL = plan_mis or {}
    yo = {"ritmo": PL.get("ritmo", 48.4), "desv": PL.get("desv", 0.15), "p_limpia": PL.get("p_limpia", 0.75), "vpt": PL.get("vueltas_por_tanda", 8), "dia_sd": 0.08}
    return {"rivales": rivales, "dias": dias, "yo": yo, "me_best": me_best,
            "nuevo": {"p_dia": round(len(nuevos) / max(1, n_norm), 3), "mu": 0.28, "sd": 0.12, "ejemplos": [r["piloto"] for r in nuevos]},
            "vuelve_mult": VUELVE, "precio": PRECIO}

PLANES = [
    {"id": "nada", "nombre": "No volver a ir", "visitas": []},
    {"id": "30o", "nombre": "30 · 2 tandas de oferta (2×30 €)", "visitas": [["2026-12-30", 2]], "precio": 15},
    {"id": "28", "nombre": "28 · 2 tandas", "visitas": [["2026-12-28", 2]]},
    {"id": "30r", "nombre": "30 solo si me pasan · 3 tandas", "visitas": [], "reaccion": ["2026-12-30", 3]},
    {"id": "29r_30r", "nombre": "29 o 30 si me pasan · 3 tandas", "visitas": [], "reaccion": [["2026-12-29", 3], ["2026-12-30", 3]]},
    {"id": "28_29r_30r", "nombre": "28 · 2 tandas + 29 o 30 si me pasan", "visitas": [["2026-12-28", 2]], "reaccion": [["2026-12-29", 3], ["2026-12-30", 3]]},
    {"id": "29r_30o", "nombre": "29 si me pasan + 30 · 2 tandas de oferta", "visitas": [["2026-12-30", 2]], "precio": 15, "reaccion": ["2026-12-29", 3]},
]

def _fechas(pl):
    return [f for f, _ in pl.get("visitas", [])] + [rc[0] for rc in _reacciones(pl)]

def planes_vigentes():
    import datetime as _dt
    from zoneinfo import ZoneInfo
    now = _dt.datetime.now(ZoneInfo("Europe/Madrid"))
    hoy = now.date().isoformat()
    return [p for p in PLANES if all(f > hoy or (f == hoy and now.hour < 12) for f in _fechas(p))]

def _reacciones(plan):
    rc = plan.get("reaccion")
    if not rc: return []
    return rc if isinstance(rc[0], list) else [rc]

def _lap_best(rng, yo, tandas, off):
    b = 99.0
    for _ in range(tandas * yo["vpt"]):
        if rng.random() < yo["p_limpia"]:
            b = min(b, rng.gauss(yo["ritmo"], yo["desv"]) + off)
    return b

def simular(P, plan, vuelve=None, N=20000, seed=7):
    rng = random.Random(seed)
    vuelve = vuelve or {r["piloto"]: r["vuelve"] for r in P["rivales"]}
    gana = 0; quien = {}; coste = 0.0; mejora_yo = []
    ultimo = P["dias"][-1]["fecha"] if P["dias"] else None
    for _ in range(N):
        best = {r["piloto"]: r["mejor"] for r in P["rivales"]}
        nvis = {r["piloto"]: 0 for r in P["rivales"]}
        nuevo_best = 99.0
        me = P["me_best"]; gasto = 0
        for d in P["dias"]:
            seco = rng.random() < d["seco"]
            if not seco: continue
            off = d["viento"]
            for r in P["rivales"]:
                pv = min(0.9, r["p_dia"] * d["afluencia"] * P["vuelve_mult"][vuelve[r["piloto"]]])
                if rng.random() < pv:
                    k = nvis[r["piloto"]]; nvis[r["piloto"]] += 1        # cada visita mejora la mitad que la anterior
                    t = best[r["piloto"]] - rng.gauss(r["g_mu"] * 0.5 ** k, r["g_sd"] * 0.75 ** k) + off
                    best[r["piloto"]] = min(best[r["piloto"]], t)
            if rng.random() < P["nuevo"]["p_dia"] * d["afluencia"]:
                nuevo_best = min(nuevo_best, me_ref(P) + rng.gauss(P["nuevo"]["mu"], P["nuevo"]["sd"]) + off)
            for f, k in plan.get("visitas", []):
                if f == d["fecha"]:
                    me = min(me, _lap_best(rng, P["yo"], k, off + rng.gauss(0, P["yo"]["dia_sd"]))); gasto += k * plan.get("precio", P["precio"])
            for rc in _reacciones(plan):
                if rc[0] == d["fecha"]:
                    rival_min = min(min(best.values(), default=99.0), nuevo_best)
                    if rival_min < me:
                        me = min(me, _lap_best(rng, P["yo"], rc[1], off + rng.gauss(0, P["yo"]["dia_sd"]))); gasto += rc[1] * P["precio"]
        rival_min = min(min(best.values(), default=99.0), nuevo_best)
        if me < rival_min: gana += 1
        else:
            w = "un piloto nuevo" if nuevo_best <= min(best.values(), default=99.0) else min(best, key=best.get)
            quien[w] = quien.get(w, 0) + 1
        coste += gasto; mejora_yo.append(me)
    mejora_yo.sort()
    return {"p_gana": round(gana / N, 4), "pierde_por": {k: round(v / N, 4) for k, v in sorted(quien.items(), key=lambda x: -x[1])},
            "coste_medio": round(coste / N, 1), "mi_mediana": round(mejora_yo[N // 2], 3)}

def me_ref(P): return P["me_best"]

def resultados(P):
    out = {"planes": []}
    for pl in planes_vigentes():
        r = simular(P, pl, N=12000)
        out["planes"].append({**pl, **r})
    base = next(p for p in out["planes"] if p["id"] == "nada")
    out["riesgo"] = round(1 - base["p_gana"], 4)
    # riesgo por rival (si no vuelves): probabilidad de que cada uno, por sí solo, baje de tu tiempo
    por = []
    for r in P["rivales"]:
        P1 = {**P, "rivales": [r], "nuevo": {**P["nuevo"], "p_dia": 0}}
        s = simular(P1, PLANES[0], N=8000, seed=11)
        por.append({"piloto": r["piloto"], "riesgo": round(1 - s["p_gana"], 4)})
    P0 = {**P, "rivales": []}
    por.append({"piloto": "un piloto nuevo", "riesgo": round(1 - simular(P0, PLANES[0], N=8000, seed=13)["p_gana"], 4)})
    out["por_rival"] = sorted(por, key=lambda x: -x["riesgo"])
    # mejor plan: más probabilidad de ganar; a igualdad (±1 punto), el más barato
    for p in out["planes"]: p["valor"] = round(p["p_gana"] * VALOR_PREMIO - p["coste_medio"], 1)   # lo que «vale» el plan en €
    out["mas_seguro"] = max(out["planes"], key=lambda p: (p["p_gana"], -p["coste_medio"]))["id"]
    out["recomendado"] = max(out["planes"], key=lambda p: p["valor"])["id"]
    out["valor_premio"] = VALOR_PREMIO
    return out


def backtest(P_hist, ocurrido):
    """Prueba del modelo con los datos que había en una fecha pasada: compara lo que preveía con lo que pasó."""
    r = simular(P_hist, PLANES[0], N=12000, seed=3)
    # visitas esperadas de cada rival en esos días
    esp = {}
    for x in P_hist["rivales"]:
        esp[x["piloto"]] = round(sum(min(0.9, x["p_dia"] * d["afluencia"] * P_hist["vuelve_mult"][x["vuelve"]]) * d["seco"] for d in P_hist["dias"]), 2)
    nuevos = round(sum(P_hist["nuevo"]["p_dia"] * d["afluencia"] * d["seco"] for d in P_hist["dias"]), 2)
    return {"riesgo_previsto": round(1 - r["p_gana"], 4), "visitas_esperadas": esp, "nuevos_esperados": nuevos, **ocurrido}
