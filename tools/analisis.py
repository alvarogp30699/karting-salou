"""Análisis avanzado del concurso: días lentos, probabilidad, rivales en forma, ranking semanal y karts."""
import statistics as st, datetime as dt, math

# Horario de diciembre (kartingsalou.com/contacto): días abiertos
ABIERTOS = {3,4,5,6,7,8,10,11,12,13,17,18,19,20,21,22,23,26,27,28,29,30}
FIN = dt.date(2026, 12, 30)

def phi(z): return 0.5 * (1 + math.erf(z / math.sqrt(2)))

def analizar(V, W, R, days, ME, hoy):
    # --- días lentos: mediana del top 10 muy por encima de lo normal o nadie por debajo de 50
    med = {d: st.median([r["tiempo"] for r in V if r["captura"] == d]) for d in days}
    base = st.median(med.values())
    best = {d: min(r["tiempo"] for r in V if r["captura"] == d) for d in days}
    lentos = {d for d in days if med[d] > base + 1.5 or best[d] > 50.5}
    normales = [d for d in days if d not in lentos]
    dias = [{"fecha": d, "mediana": round(med[d], 3), "mejor": best[d], "lento": d in lentos} for d in days]

    # --- probabilidad de que un rival baje de mi mejor tiempo antes del cierre
    mi = min((r["tiempo"] for r in V if r["piloto"] == ME), default=None)
    rb = [min((r["tiempo"] for r in V if r["captura"] == d and r["piloto"] != ME), default=None) for d in normales]
    rb = [x for x in rb if x is not None]
    quedan = sorted(d for d in ABIERTOS if dt.date(2026, 12, d) >= hoy and dt.date(2026, 12, d) <= FIN)
    prob = None
    if mi and len(rb) >= 4:
        mu, sd = st.mean(rb), st.stdev(rb)
        p_dia = phi((mi - mu) / sd)
        p_tot = 1 - (1 - p_dia) ** len(quedan)
        umbrales = []
        for u in [x for x in (48.2, 48.1, 48.0, 47.9) if x < mi][:3]:
            pu = 1 - (1 - phi((u - mu) / sd)) ** len(quedan)
            umbrales.append({"tiempo": u, "prob": round(pu, 4)})
        prob = {"mi_mejor": mi, "dias_base": len(rb), "media_mejor_rival": round(mu, 3), "desv": round(sd, 3),
                "p_dia": round(p_dia, 5), "dias_quedan": len(quedan), "quedan": quedan, "p_total": round(p_tot, 4),
                "umbrales": umbrales}

    # --- rivales en forma (a menos de 0,7 s de mi mejor, o mejorando)
    rivales = []
    pil = {}
    for r in V:
        if r["piloto"] == ME: continue
        pil.setdefault(r["piloto"], []).append(r)
    for p, rs in pil.items():
        rs = sorted(rs, key=lambda r: r["captura"])
        b = min(x["tiempo"] for x in rs)
        gap = round(b - mi, 3) if mi else None
        dias_p = sorted({x["captura"] for x in rs})
        mejora = round(rs[0]["tiempo"] - b, 3) if len(dias_p) > 1 else None
        if gap is not None and (gap <= 0.7 or (mejora and mejora > 0 and gap <= 1.2)):
            ult = rs[-1]
            rivales.append({"piloto": p, "mejor": b, "gap": gap, "dias": len(dias_p), "ultimo": ult["captura"],
                            "mejora": mejora, "kart": min(rs, key=lambda x: x["tiempo"])["kart"],
                            "nivel": "alto" if gap <= 0.4 else "medio" if gap <= 0.7 else "vigilar"})
    rivales.sort(key=lambda x: x["gap"])

    # --- ranking semanal (semanas de lunes a domingo, como el karting: 01–06, 07–13…)
    def semana(d):
        f = dt.date.fromisoformat(d); ini = f - dt.timedelta(days=f.weekday()); fin = ini + dt.timedelta(days=6)
        return max(ini, dt.date(2026, 12, 1)), min(fin, FIN)
    sem = {}
    for r in V:
        sem.setdefault(semana(r["captura"]), []).append(r)
    semanas = []
    for (ini, fin), rs in sorted(sem.items()):
        b = {}
        for r in rs:
            if r["piloto"] not in b or r["tiempo"] < b[r["piloto"]]["tiempo"]: b[r["piloto"]] = r
        top = sorted(b.values(), key=lambda r: r["tiempo"])[:10]
        semanas.append({"ini": ini.isoformat(), "fin": fin.isoformat(),
                        "top": [{"pos": i + 1, "piloto": r["piloto"], "tiempo": r["tiempo"], "kart": r["kart"]} for i, r in enumerate(top)]})

    # --- karts "sin trampa": cada vuelta comparada con la mediana de su día (solo días normales),
    #     y con el nivel del piloto (su mejor en otros karts, si lo hay)
    kt = {}
    for r in R:
        if r["kart"] is None or r["captura"] in lentos: continue
        kt.setdefault(r["kart"], []).append(r)
    karts = []
    for k, rs in kt.items():
        res = [r["tiempo"] - med[r["captura"]] for r in rs]
        otros = []
        for r in rs:
            o = [x["tiempo"] for x in R if x["piloto"] == r["piloto"] and x["kart"] not in (None, k)]
            if o: otros.append(r["tiempo"] - min(o))
        karts.append({"kart": k, "n": len(rs), "vs_dia": round(st.mean(res), 3),
                      "top3": sum(1 for r in rs if r["pos"] <= 3),
                      "vs_mismo_piloto": round(st.mean(otros), 3) if otros else None, "n_cruce": len(otros),
                      "fiable": len(rs) >= 3})
    karts.sort(key=lambda k: k["vs_dia"])
    return {"dias": dias, "lentos": sorted(lentos), "prob": prob, "rivales": rivales, "semanas": semanas, "karts": karts}


def estadisticas(V, R, days, ME, lentos, historico, noviembre, podio_2025):
    """Datos para gráficos y comparativas."""
    # evolución del podio del concurso día a día (acumulado)
    evol = []
    for d in days:
        b = {}
        for r in V:
            if r["captura"] <= d and (r["piloto"] not in b or r["tiempo"] < b[r["piloto"]]):
                b[r["piloto"]] = r["tiempo"]
        top = sorted(b.items(), key=lambda x: x[1])[:3]
        evol.append({"fecha": d, "top": [{"piloto": p, "tiempo": t} for p, t in top],
                     "yo": b.get(ME)})
    # histograma de todos los tiempos del top 10 (días normales)
    ts = [r["tiempo"] for r in V if r["captura"] not in lentos]
    lo, hi, w = 48.0, 52.0, 0.25
    bins = []
    x = lo
    while x < hi - 1e-9:
        bins.append({"desde": round(x, 2), "hasta": round(x + w, 2), "n": sum(1 for t in ts if x <= t < x + w)})
        x += w
    bins.append({"desde": hi, "hasta": None, "n": sum(1 for t in ts if t >= hi)})
    mi = min((r["tiempo"] for r in V if r["piloto"] == ME), default=None)
    percentil = round(100 * sum(1 for t in ts if t > mi) / len(ts), 1) if mi and ts else None
    # mapa de calor kart × día (mejor tiempo de cada kart cada día, todas las vueltas)
    karts = sorted({r["kart"] for r in R if r["kart"] is not None})
    heat = {str(k): {d: min((r["tiempo"] for r in R if r["kart"] == k and r["captura"] == d), default=None) for d in days} for k in karts}
    # estadísticas generales
    pil = {}
    for r in V: pil.setdefault(r["piloto"], []).append(r)
    rep = max(pil.items(), key=lambda kv: (len({r["captura"] for r in kv[1]}), -min(r["tiempo"] for r in kv[1])))
    uso = {}
    for r in R:
        if r["kart"] is not None: uso[r["kart"]] = uso.get(r["kart"], 0) + 1
    kmas = max(uso.items(), key=lambda kv: kv[1]) if uso else (None, 0)
    dias_n = [d for d in days if d not in lentos]
    medd = {d: st.median([r["tiempo"] for r in V if r["captura"] == d]) for d in days}
    dia_rap = min(dias_n, key=lambda d: medd[d]) if dias_n else None
    mejoras = []
    for p, rs in pil.items():
        ds = sorted({r["captura"] for r in rs})
        if len(ds) > 1:
            first = min(r["tiempo"] for r in rs if r["captura"] == ds[0])
            mejoras.append((p, round(first - min(r["tiempo"] for r in rs), 3)))
    mm = max(mejoras, key=lambda x: x[1]) if mejoras else None
    stats = {"pilotos": len(pil), "vueltas": len(V), "dias": len(days), "dias_lentos": len(lentos),
             "repetidor": {"piloto": rep[0], "dias": len({r["captura"] for r in rep[1]})},
             "kart_mas_usado": {"kart": kmas[0], "veces": kmas[1]},
             "dia_mas_rapido": {"fecha": dia_rap, "mediana": round(medd[dia_rap], 3)} if dia_rap else None,
             "dia_mas_lento": {"fecha": max(days, key=lambda d: medd[d]), "mediana": round(max(medd.values()), 3)},
             "mayor_mejora": {"piloto": mm[0], "mejora": mm[1]} if mm else None,
             "media_top10": round(st.mean(ts), 3) if ts else None, "percentil_yo": percentil,
             "pilotos_bajo_49": sum(1 for rs in pil.values() if min(r["tiempo"] for r in rs) < 49)}
    # potencial de rivales: lo que cuenta es diciembre; el histórico solo avisa
    hist = {h[0].lower(): h for h in (historico or [])}
    nov = {n[0].lower(): n[1] for n in (noviembre or [])}
    def es_verano(f): return f is not None and 5 <= int(f[5:7]) <= 9
    pot = []
    nombres = {p.lower() for p in pil}
    cands = [(p, min(r["tiempo"] for r in rs)) for p, rs in pil.items() if p != ME]
    cands += [(h[0], None) for h in (historico or []) if h[0].lower() not in nombres and h[0] != ME]
    for p, bd in cands:
        if p.lower() == "rumanet" or p.lower().startswith("adultos"): continue
        h = hist.get(p.lower()); hb = h[1] if h else None; hf = h[3] if h and len(h) > 3 else None
        nb = nov.get(p.lower())
        if bd is not None and hb is not None and bd < hb: hb, hf = bd, None   # en diciembre ya ha mejorado su histórico
        ref = bd if bd is not None else min(x for x in (hb, nb) if x) if (hb or nb) else None
        if ref is None or not mi or ref - mi > 1.0: continue
        gap_dic = round(bd - mi, 3) if bd is not None else None
        if bd is not None and gap_dic <= 0.35: nivel = "peligro"
        elif bd is None and hb and hb - mi <= 0.25 and not es_verano(hf): nivel = "ojo si aparece"
        elif bd is None and hb and hb - mi <= 0.25: nivel = "rápido en verano"
        else: nivel = ""
        pot.append({"piloto": p, "diciembre": bd, "historico": hb, "fecha_hist": hf, "verano": es_verano(hf), "noviembre": nb,
                    "potencial": ref, "gap_dic": gap_dic, "gap_pot": round(ref - mi, 3), "nivel": nivel})
    orden = {"peligro": 0, "ojo si aparece": 1, "rápido en verano": 2, "": 3}
    pot.sort(key=lambda x: (orden[x["nivel"]], x["potencial"]))
    return {"evol": evol, "hist": {"bins": bins, "mi": mi, "n": len(ts)}, "heat": {"karts": karts, "dias": days, "t": heat},
            "stats": stats, "potencial": pot}


DIAS_ES = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]

def mas_analisis(V, R, days, ME, lentos, mis):
    norm = [d for d in days if d not in lentos]
    por_dia = {d: sorted([r for r in V if r["captura"] == d], key=lambda r: r["tiempo"]) for d in days}
    # tiempo típico de cada posición del top 10 diario
    por_pos = []
    for p in range(1, 11):
        ts = [por_dia[d][p - 1]["tiempo"] for d in norm if len(por_dia[d]) >= 10]   # solo días con top 10 completo
        if ts: por_pos.append({"pos": p, "mediana": round(st.median(ts), 3), "mejor": min(ts), "peor": max(ts)})
    # huecos entre posiciones consecutivas
    huecos = []
    for p in range(1, 10):
        g = [por_dia[d][p]["tiempo"] - por_dia[d][p - 1]["tiempo"] for d in norm if len(por_dia[d]) >= 10]
        if g: huecos.append({"de": p, "a": p + 1, "media": round(st.mean(g), 3)})
    # día de la semana y fin de semana
    sem = []
    for i, nombre in enumerate(DIAS_ES):
        ds = [d for d in norm if dt.date.fromisoformat(d).weekday() == i]
        if ds:
            sem.append({"dia": nombre, "n": len(ds), "mejor": round(st.median(por_dia[d][0]["tiempo"] for d in ds), 3),
                        "corte": round(st.median(por_dia[d][-1]["tiempo"] for d in ds), 3)})
    fds = [d for d in norm if dt.date.fromisoformat(d).weekday() >= 5]; lab = [d for d in norm if dt.date.fromisoformat(d).weekday() < 5]
    fin_semana = {"finde": round(st.median(por_dia[d][0]["tiempo"] for d in fds), 3) if fds else None,
                  "laborable": round(st.median(por_dia[d][0]["tiempo"] for d in lab), 3) if lab else None,
                  "n_finde": len(fds), "n_lab": len(lab)}
    # dispersión del top 10 (1º a 10º) por día
    dispersion = [{"fecha": d, "rango": round(por_dia[d][-1]["tiempo"] - por_dia[d][0]["tiempo"], 3), "lento": d in lentos} for d in days]
    # cuota de cada kart en el top 10 y en el podio (todas las vueltas, sin días lentos)
    tot = [r for r in R if r["captura"] not in lentos and r["kart"] is not None]
    cuota = {}
    for r in tot:
        c = cuota.setdefault(r["kart"], {"kart": r["kart"], "top10": 0, "podio": 0, "victorias": 0})
        c["top10"] += 1; c["podio"] += r["pos"] <= 3; c["victorias"] += r["pos"] == 1
    cuota = sorted(cuota.values(), key=lambda c: -c["top10"])
    for c in cuota: c["pct"] = round(100 * c["top10"] / len(tot), 1)
    # historial del récord del concurso
    hist_rec = []; rec = None
    for d in days:
        b = por_dia[d][0]
        if rec is None or b["tiempo"] < rec:
            hist_rec.append({"fecha": d, "piloto": b["piloto"], "tiempo": b["tiempo"], "kart": b["kart"], "mejora": round(rec - b["tiempo"], 3) if rec else None})
            rec = b["tiempo"]
    # repetidores
    pil = {}
    for r in V: pil.setdefault(r["piloto"], set()).add(r["captura"])
    rep = sorted([{"piloto": p, "dias": len(ds)} for p, ds in pil.items() if len(ds) > 1], key=lambda x: -x["dias"])
    repetidores = {"total": len(pil), "repiten": len(rep), "pct": round(100 * len(rep) / len(pil), 1) if pil else 0, "lista": rep[:15]}
    # mis vueltas en detalle
    yo = None
    vs = [v["tiempo"] for v in (mis.get("vueltas") or []) if v["tiempo"] < 60]
    if vs:
        vs_s = sorted(vs)
        tandas = mis.get("tandas") or []
        prim = [t["vueltas"][0] for t in tandas if t["vueltas"]]
        resto = [x for t in tandas for x in t["vueltas"][1:] if x < 60]
        slopes = []
        for t in tandas:
            v = [x for x in t["vueltas"] if x < 60]
            if len(v) >= 3:
                n = len(v); mx = (n - 1) / 2; my = st.mean(v)
                slopes.append(sum((i - mx) * (x - my) for i, x in enumerate(v)) / sum((i - mx) ** 2 for i in range(n)))
        yo = {"n": len(vs), "mejor": vs_s[0], "media5": round(st.mean(vs_s[:5]), 3), "mediana": round(st.median(vs), 3),
              "desv": round(st.stdev(vs), 3) if len(vs) > 1 else None,
              "bajo_485": round(100 * sum(1 for x in vs if x < 48.5) / len(vs), 1),
              "bajo_record_rival": None,
              "limpias": sum(1 for x in vs if x - vs_s[0] <= 0.3),
              "primera_vuelta": round(st.mean(prim) - st.mean(resto), 3) if prim and resto else None,
              "tendencia": round(st.mean(slopes), 3) if slopes else None,
              "malas": sum(1 for x in vs if x - st.median(vs) > 0.8)}
        rivals = [r["tiempo"] for r in V if r["piloto"] != ME]
        if rivals: yo["bajo_record_rival"] = sum(1 for x in vs if x < min(rivals))
    return {"por_pos": por_pos, "huecos": huecos, "semana": sem, "fin_semana": fin_semana, "dispersion": dispersion,
            "cuota": cuota, "hist_record": hist_rec, "repetidores": repetidores, "yo": yo}


def _ajuste(ts):
    """Cada mejora suele ser una fracción de la anterior. Con las últimas mejoras se estima cuánto le queda.
    Devuelve el límite estimado (realista) y uno optimista."""
    d = [round(ts[i] - ts[i + 1], 3) for i in range(len(ts) - 1)]
    d = [x for x in d if x > 0]
    if len(d) < 3: return None
    ult = d[-3:]
    qs = [ult[i + 1] / ult[i] for i in range(len(ult) - 1) if ult[i] > 0]
    q = min(0.85, max(0.15, sum(qs) / len(qs)))
    best, last = ts[-1], d[-1]
    resto = last * q / (1 - q)
    q_opt = min(0.9, q + 0.3)
    resto_opt = last * q_opt / (1 - q_opt)
    return {"limite": round(best - resto, 3), "optimista": round(best - resto_opt, 3), "siguiente": round(best - last * q, 3),
            "ratio": round(q, 2), "ultima_mejora": last}

def seguimiento(V, capturas, ME, mi, extra=(), incluir=()):
    """Progresión de los rivales: mejor tiempo acumulado en cada captura (día y hora) y estimación de su límite."""
    puntos = {}
    # mejores por día (registro) como puntos a las 23:59 si no hay capturas con hora ese día
    con_hora = {c["fecha"] for c in capturas}
    for r in V:
        if r["piloto"] == ME: continue
        if r["captura"] not in con_hora:
            puntos.setdefault(r["piloto"], []).append((r["captura"], "cierre", r["tiempo"]))
    for c in capturas:
        if c["piloto"] == ME: continue
        puntos.setdefault(c["piloto"], []).append((c["fecha"], c["hora"], c["tiempo"]))
    for e in extra:                                   # tiempos del ranking oficial sin captura
        puntos.setdefault(e["piloto"], []).append((e["hasta"], "oficial", e["tiempo"]))
    out = []
    for p, pts in puntos.items():
        pts.sort()
        serie, best = [], None
        for f, h, t in pts:
            if best is None or t < best - 1e-9:
                best = t; serie.append({"fecha": f, "hora": h, "tiempo": t})
        if len(serie) < 2 and p not in incluir: continue
        dias = len({s["fecha"] for s in serie})
        aj = _ajuste([s["tiempo"] for s in serie]) if len(serie) >= 4 else None
        out.append({"piloto": p, "serie": serie, "dias": dias, "mejor": best, "gap": round(best - mi, 3) if mi else None,
                    "mejora_total": round(serie[0]["tiempo"] - best, 3), "ajuste": aj})
    out.sort(key=lambda x: x["mejor"])
    return out[:8]

def riesgo_historico(V, days, ME, lentos, abiertos, fin):
    """Riesgo de perder el jamón recalculado al cierre de cada día con los datos que había entonces."""
    out = []
    for i, d in enumerate(days):
        vd = [r for r in V if r["captura"] <= d]
        mi = min((r["tiempo"] for r in vd if r["piloto"] == ME), default=None)
        if mi is None: continue
        norm = [x for x in days[:i + 1] if x not in lentos]
        rb = [min((r["tiempo"] for r in vd if r["captura"] == x and r["piloto"] != ME), default=None) for x in norm]
        rb = [x for x in rb if x is not None]
        if len(rb) < 4: continue
        mu, sd = st.mean(rb), st.stdev(rb)
        dd = dt.date.fromisoformat(d)
        f = fin(dd) if callable(fin) else fin        # fecha de cierre que estaba vigente ese día
        q = [x for x in abiertos if dt.date(2026, 12, x) > dd and dt.date(2026, 12, x) <= f]
        pd_ = phi((mi - mu) / sd)
        p = 1 - (1 - pd_) ** len(q)
        out.append({"fecha": d, "riesgo": round(p, 4), "dias_quedan": len(q), "mi_mejor": mi, "p_dia": pd_})
    return out


# ---------------------------------------------------------------- plan de tandas
def plan_tandas(mis, umbrales, gasto=None, tandas_pagadas=None):
    """Plan para el último día a partir de mis vueltas: ritmo limpio, vueltas con tráfico,
    probabilidad de bajar de cada tiempo por vuelta / por tanda y tandas necesarias."""
    T = [t for t in (mis.get("tandas") or []) if t.get("vueltas")]
    todas = [v for t in T for v in t["vueltas"]]
    if len(todas) < 6: return None
    pb = min(todas)
    limpias = [v for v in todas if v <= pb + 0.6]           # más de 0,6 s = tráfico o fallo
    mu, sd = st.mean(limpias), max(st.stdev(limpias), 0.05)
    p_limpia = len(limpias) / len(todas)
    vpt = round(st.mean(len(t["vueltas"]) for t in T))       # vueltas por tanda
    precio = round(gasto / tandas_pagadas, 2) if gasto and tandas_pagadas else None
    tandas = []
    for t in T:
        v = t["vueltas"]; b = v.index(min(v))
        lim = [x for x in v if x <= pb + 0.6]
        tandas.append({"tanda": t["tanda"], "fecha": t["fecha"], "kart": t.get("kart"), "n": len(v), "mejor": min(v),
                       "vuelta_mejor": b + 1, "media": round(st.mean(v), 3), "media_limpia": round(st.mean(lim), 3) if lim else None,
                       "desv": round(st.stdev(v), 3) if len(v) > 1 else None, "trafico": len(v) - len(lim),
                       "buenas": sum(1 for x in v if x <= pb + 0.15)})
    # ¿en qué vuelta sale lo bueno? media de cada posición de vuelta
    por_vuelta = []
    for i in range(max(len(t["vueltas"]) for t in T)):
        xs = [t["vueltas"][i] for t in T if i < len(t["vueltas"])]
        por_vuelta.append({"vuelta": i + 1, "media": round(st.mean(xs), 3), "n": len(xs)})
    objetivos = []
    for nombre, t in umbrales:
        if t is None: continue
        p = p_limpia * phi((t - mu) / sd)
        pt = 1 - (1 - p) ** vpt
        def n_para(obj):
            if pt <= 0: return None
            if pt >= 1: return 1
            return math.ceil(math.log(1 - obj) / math.log(1 - pt))
        n50, n80 = n_para(0.5), n_para(0.8)
        objetivos.append({"nombre": nombre, "tiempo": round(t, 3), "p_vuelta": round(p, 4), "p_tanda": round(pt, 4),
                          "p_3": round(1 - (1 - pt) ** 3, 4), "tandas_50": n50, "tandas_80": n80,
                          "coste_50": round(n50 * precio) if n50 and precio else None})
    mejora = None
    if len(T) >= 2: mejora = round(T[-1]["media"] - T[0]["media"], 3) if "media" in T[0] else None
    return {"vueltas": len(todas), "limpias": len(limpias), "p_limpia": round(p_limpia, 3), "ritmo": round(mu, 3), "desv": round(sd, 3),
            "pb": pb, "vueltas_por_tanda": vpt, "precio_tanda": precio, "tandas": tandas, "por_vuelta": por_vuelta,
            "mejora_2a": mejora, "objetivos": objetivos}


# ---------------------------------------------------------------- ranking oficial vs capturas
def comparar_oficial(oficial, semanas):
    """oficial: filas {ini, fin, pos, piloto, tiempo}. Compara con nuestro ranking semanal."""
    out = []
    for (ini, fin) in sorted({(o["ini"], o["fin"]) for o in oficial}):
        of = sorted([o for o in oficial if o["ini"] == ini and o["fin"] == fin], key=lambda o: o["pos"])
        nu = next((s for s in semanas if s["ini"] == ini and s.get("fin", fin) == fin), None) or next((s for s in semanas if s["ini"] == ini), None)
        nuestros = {r["piloto"].lower(): r for r in (nu["top"] if nu else [])}
        filas = []
        for o in of:
            r = nuestros.pop(o["piloto"].lower(), None)
            if r is None: est = "falta"
            elif abs(r["tiempo"] - o["tiempo"]) < 0.0005: est = "ok"
            else: est = "distinto"
            filas.append({"pos": o["pos"], "piloto": o["piloto"], "oficial": o["tiempo"], "nuestro": r["tiempo"] if r else None, "estado": est})
        sobran = [{"piloto": r["piloto"], "nuestro": r["tiempo"]} for r in nuestros.values() if r["tiempo"] <= max(o["tiempo"] for o in of)]
        ok = sum(1 for f in filas if f["estado"] == "ok")
        out.append({"ini": ini, "fin": fin, "filas": filas, "sobran": sobran, "coinciden": ok, "total": len(filas)})
    return out


def proyeccion(sg, info, mi, abiertos_quedan, abiertos_pasados):
    """Proyección del rival por tandas: cada tanda recorta una fracción de la mejora anterior.
    info = {"visitas": n, "tandas_visita": [min, max]} (lo que se sabe de él)."""
    aj = sg.get("ajuste")
    if not aj: return None
    tv = max(info.get("tandas_visita") or [3])
    vis = info.get("visitas") or sg["dias"]
    ritmo = vis / max(1, abiertos_pasados)                     # visitas por día abierto
    quedan_v = round(ritmo * abiertos_quedan, 1)
    def tras(n, q):
        return round(sg["mejor"] - aj["ultima_mejora"] * q * (1 - q ** n) / (1 - q), 3)
    qo = min(0.9, aj["ratio"] + 0.3)
    filas = []
    for v in (1, 2, 3):
        n = v * tv
        filas.append({"visitas": v, "tandas": n, "realista": tras(n, aj["ratio"]), "optimista": tras(n, qo)})
    # ¿cuántas tandas necesitaría para bajar de mi tiempo en el caso optimista?
    nec = None
    if mi:
        for n in range(1, 80):
            if tras(n, qo) < mi: nec = n; break
    return {"visitas": vis, "tandas_visita": info.get("tandas_visita"), "tandas_hechas": [vis * min(info.get("tandas_visita") or [3]), vis * tv],
            "visitas_esperadas": quedan_v, "filas": filas, "tandas_para_pasarte": nec,
            "visitas_para_pasarte": (-(-nec // tv)) if nec else None}
