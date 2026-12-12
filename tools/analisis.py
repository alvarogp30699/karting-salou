"""Análisis avanzado del concurso: días lentos, probabilidad, rivales en forma, ranking semanal y karts."""
import statistics as st, datetime as dt, math

# Horario de diciembre (kartingsalou.com/contacto): días abiertos
ABIERTOS = {3,4,5,6,7,8,10,11,12,13,17,18,19,20,21,22,23,26,27,28,29,30}
FIN = dt.date(2026, 12, 27)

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
    stats = {"pilotos": len(pil), "vueltas": len(R), "dias": len(days), "dias_lentos": len(lentos),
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
