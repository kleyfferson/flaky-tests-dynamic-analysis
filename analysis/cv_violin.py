import math
import statistics
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import openpyxl

# ===================== CONFIGURAÇÃO (edite aqui se precisar) =====================
BASE_DIR = Path(__file__).resolve().parent
XLSX_PATH = BASE_DIR / "Profiling_preenchido.xlsx"  # planilha de entrada
OUT_DIR = BASE_DIR                                  # pasta onde os PNGs serão salvos
DPI = 150                                           # resolução das imagens
ONLY_OBSERVED = True   # True: só os 101 "Observed Flaky Test"; False: todos os 247 testes
EXPECTED_N_TESTS = 101  # usado só para avisar se ONLY_OBSERVED=True e a contagem não bater

SHOW_STATS_TEXT = False    # texto "AVG: x% / Median: y%" acima de cada violino
SHOW_STATS_MARKERS = True  # linha da mediana e losango da AVG sobre cada violino
# ==================================================================================

# Ordem de plotagem: (aba, rótulo no eixo x, grupo)
ORDER = [
    ("ncalls_full", "Ncalls", "count"),
    ("ncalls_top20", "Ncalls_top20", "count"),
    ("tottime_full", "Tottime", "time"),
    ("tottime_top20", "Tottime_top20", "time"),
    ("percall_full", "Percall", "percall"),
    ("percall_top20", "Percall_top20", "percall"),
    ("cumtime_full", "Cumtime", "time"),
    ("cumtime_top20", "Cumtime_top20", "time"),
    ("percall_cum_full", "Percall_cum", "percall"),
    ("percall_cum_top20", "Percall_cum_top20", "percall"),
]

COLORS = {"count": "#99CBCB", "time": "#F4AFAB", "percall": "#F7D68F"}

# Colunas (0-indexadas) nas abas: Result, CV passed, CV failed
COL_RESULT, COL_CV_PASSED, COL_CV_FAILED = 5, 8, 11
FIRST_DATA_ROW = 4  # linhas 1-3 são cabeçalho

TEXTS = {
    "en": {
        "ylabel": "Coefficient of Variation, CV = SD/AVG × 100 (%) — log$_{10}$ scale",
        "title": None,
        "scope": {True: "observed flaky tests", False: "tests"},
        "legend": {
            "count": "Call-count metric (ncalls)",
            "time": "Time-based metrics (tottime, cumtime)",
            "percall": "Per-call derived metrics (percall, percall_cum)",
            "line": "CV = 1%",
            "median": "Median (all executions, incl. CV = 0)",
            "mean": "AVG (all executions, incl. CV = 0)",
            "zero": "Executions with CV = 0 (count below)",
        },
        "stats": ("AVG", "Median"),
        "zero_tick": "CV = 0%",
        "figsize": (16.9, 8.3),
        "suffix": "",
    },
    "pt": {
        "ylabel": "Coeficiente de Variação, CV = SD/AVG × 100 (%) — escala log$_{10}$",
        "title": "Distribuição do Coeficiente de Variação entre os Atributos de Profiling\n"
                 "({n} {scope}; Execuções com Sucesso e Falha Agrupadas)",
        "scope": {True: "Testes Flaky Observados", False: "Testes"},
        "legend": {
            "count": "Métrica de contagem de chamadas (ncalls)",
            "time": "Métricas baseadas em tempo (tottime, cumtime)",
            "percall": "Métricas derivadas por chamada (percall, percall_cum)",
            "line": "CV = 1%",
            "median": "Mediana (todas as execuções, incl. CV = 0)",
            "mean": "Média (todas as execuções, incl. CV = 0)",
            "zero": "Execuções com CV = 0 (contagem abaixo)",
        },
        "stats": ("Média", "Mediana"),
        "zero_tick": "CV = 0%",
        "figsize": (20.0, 10.7),
        "suffix": "_pt",
    },
}


def read_log_cv(ws):
    """Retorna (log10(CV) dos CV > 0, nº de testes lidos, todos os CV incl. zeros).

    ONLY_OBSERVED=True  -> só "Observed Flaky Test" (101 testes)
    ONLY_OBSERVED=False -> todos os testes (247); nos "Non-observed" só existe o CV do
                           lado que ocorreu (passed ou failed); o outro lado é 'N/A' e fica de fora.
    """
    values, n_tests, raw = [], 0, []
    for row in ws.iter_rows(min_row=FIRST_DATA_ROW, values_only=True):
        result = row[COL_RESULT] if len(row) > COL_RESULT else None
        if not result:
            continue  # linha vazia
        if ONLY_OBSERVED and str(result).startswith("Non"):
            continue
        n_tests += 1
        for col in (COL_CV_PASSED, COL_CV_FAILED):
            v = row[col] if len(row) > col else None
            if isinstance(v, (int, float)):  # 'N/A' fica de fora
                raw.append(v)
                if v > 0:  # zeros não entram no log (não cabem no eixo logarítmico)
                    values.append(math.log10(v))
    return values, n_tests, raw


def load_data(xlsx_path):
    wb = openpyxl.load_workbook(xlsx_path, data_only=True)
    data, n_tests = [], 0
    for sheet, label, group in ORDER:
        if sheet not in wb.sheetnames:
            raise SystemExit(f"Aba '{sheet}' não encontrada em {xlsx_path}")
        vals, n, raw = read_log_cv(wb[sheet])
        data.append((label, group, vals, raw))
        n_tests = max(n_tests, n)
    return data, n_tests


ZERO_Y = -7.0       # posição (eixo log10) da faixa onde os CV = 0 são representados
ZERO_SEP = -6.4     # separador entre a escala logarítmica e a faixa de zeros
STATS_GAP = 0.25    # folga entre o topo do violino mais alto e o texto com AVG e mediana
TOP_MARGIN = 2.2    # espaço acima do texto para a legenda (quando o texto é exibido)
LEGEND_MARGIN = 1.6  # espaço acima do violino mais alto para a legenda (sem o texto)


def plot(data, n_tests, lang, out_path, dpi):
    t = TEXTS[lang]
    fig, ax = plt.subplots(figsize=t["figsize"])

    positions = list(range(len(data)))
    # Forma do violino: só CV > 0 (o log de 0 não existe). Mediana/AVG abaixo usam TODOS os CV.
    parts = ax.violinplot(
        [d[2] for d in data], positions=positions, widths=0.8,
        showmedians=False, showextrema=True,
    )
    for body, (_, group, _, _) in zip(parts["bodies"], data):
        body.set_facecolor(COLORS[group])
        body.set_edgecolor("#555555")
        body.set_linewidth(1.0)
        body.set_alpha(1.0)
    for key in ("cmins", "cmaxes", "cbars"):
        parts[key].set_color("#222222")
        parts[key].set_linewidth(1.3)

    lab_avg, lab_med = t["stats"]
    # limite superior do eixo se ajusta ao maior CV (depende de usar 101 ou 247 testes)
    top_y = max(max(d[2]) for d in data)
    stats_y = top_y + STATS_GAP
    y_top = (stats_y + TOP_MARGIN) if SHOW_STATS_TEXT else (top_y + LEGEND_MARGIN)

    for pos, (_, group, _, raw) in zip(positions, data):
        med = statistics.median(raw)
        avg = statistics.mean(raw)
        n_zero = sum(1 for v in raw if v == 0)
        if SHOW_STATS_MARKERS:
            # mediana (linha) e AVG (losango) sobre todos os CV, incluindo zeros
            y_med = math.log10(med) if med > 0 else ZERO_Y
            y_avg = math.log10(avg) if avg > 0 else ZERO_Y
            ax.hlines(y_med, pos - 0.2, pos + 0.2, color="#222222", linewidth=2.0, zorder=3)
            ax.plot(pos, y_avg, marker="D", markersize=7, markerfacecolor="white",
                    markeredgecolor="#222222", linestyle="none", zorder=4)
        if SHOW_STATS_TEXT:
            ax.text(pos, stats_y, f"{lab_avg}: {avg:.2f}%\n{lab_med}: {med:.2f}%",
                    ha="center", va="bottom", fontsize=9.5, color="#222222")
        # faixa de CV = 0
        if n_zero:
            ax.plot(pos, ZERO_Y, marker="s", markersize=9, markerfacecolor=COLORS[group],
                    markeredgecolor="#555555", linestyle="none", zorder=3)
        ax.text(pos, ZERO_Y - 0.22, f"n = {n_zero}", ha="center", va="top",
                fontsize=9, color="#555555")

    ax.axhline(0, color="gray", linestyle="--", linewidth=1.0)  # CV = 1% -> log10 = 0
    ax.axhline(ZERO_SEP, color="#bbbbbb", linestyle=":", linewidth=1.0)
    ax.set_xticks(positions)
    ax.set_xticklabels([d[0] for d in data], rotation=15, ha="right", fontsize=11)
    ax.set_yticks([ZERO_Y, -6, -4, -2, 0, 2])
    ax.set_yticklabels([t["zero_tick"], "-6", "-4", "-2", "0", "2"])
    ax.set_ylabel(t["ylabel"], fontsize=12)
    ax.set_ylim(-7.9, y_top)
    ax.yaxis.grid(True, color="#e8e8e8", linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    if t["title"]:
        ax.set_title(t["title"].format(n=n_tests, scope=t["scope"][ONLY_OBSERVED]), fontsize=13)

    lg = t["legend"]
    handles = [
        Patch(facecolor=COLORS[g], edgecolor="#555555", label=lg[g])
        for g in ("count", "time", "percall")
    ] + [Line2D([0], [0], color="gray", linestyle="--", linewidth=1, label=lg["line"])]
    if SHOW_STATS_MARKERS:
        handles += [
            Line2D([0], [0], color="#222222", linewidth=2.0, label=lg["median"]),
            Line2D([0], [0], marker="D", markersize=7, markerfacecolor="white",
                   markeredgecolor="#222222", linestyle="none", label=lg["mean"]),
        ]
    handles.append(
        Line2D([0], [0], marker="s", markersize=9, markerfacecolor="#dddddd",
               markeredgecolor="#555555", linestyle="none", label=lg["zero"])
    )
    ax.legend(handles=handles, loc="upper center", ncol=4, fontsize=10, frameon=True)

    fig.tight_layout()
    fig.savefig(out_path, dpi=dpi, bbox_inches="tight")
    plt.close(fig)
    print(f"Salvo: {out_path}")


def print_stats(data):
    """Estatísticas do CV (%) por métrica: com zeros (todas) e só positivos (o que o violino mostra)."""
    def pct(x, f):
        return 100 * sum(1 for v in x if f(v)) / len(x) if x else 0
    print(f"{'metric':18}{'n':>5}{'zeros':>6}{'avg_all':>9}{'med_all':>9}{'med_pos':>9}{'max':>8}"
          f"{'<1_all':>8}{'1-10_all':>9}{'>10_all':>8}{'<1_pos':>8}{'1-10_pos':>9}{'>10_pos':>8}")
    for label, _, _, raw in data:
        pos = [v for v in raw if v > 0]
        med_pos = statistics.median(pos) if pos else 0.0
        print(f"{label:18}{len(raw):5d}{len(raw)-len(pos):6d}"
              f"{statistics.mean(raw):9.4f}{statistics.median(raw):9.4f}{med_pos:9.4f}{max(raw):8.2f}"
              f"{pct(raw, lambda v: v < 1):8.1f}{pct(raw, lambda v: 1 <= v <= 10):9.1f}{pct(raw, lambda v: v > 10):8.1f}"
              f"{pct(pos, lambda v: v < 1):8.1f}{pct(pos, lambda v: 1 <= v <= 10):9.1f}{pct(pos, lambda v: v > 10):8.1f}")


def main():
    if not XLSX_PATH.exists():
        raise SystemExit(f"Planilha não encontrada: {XLSX_PATH}\n"
                         "Coloque o script na mesma pasta do Profiling_preenchido.xlsx "
                         "ou ajuste XLSX_PATH.")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    data, n_tests = load_data(XLSX_PATH)
    print(f"{n_tests} testes lidos ({'só observados' if ONLY_OBSERVED else 'todos'})")
    if ONLY_OBSERVED and n_tests != EXPECTED_N_TESTS:
        print(f"ATENÇÃO: esperados {EXPECTED_N_TESTS} testes flaky, mas foram lidos {n_tests}.")
    print_stats(data)
    for lang, t in TEXTS.items():
        tag = "_flaky" if ONLY_OBSERVED else "_all"
        plot(data, n_tests, lang, OUT_DIR / f"cv_violin_single_v3{tag}{t['suffix']}.png", DPI)


if __name__ == "__main__":
    main()
