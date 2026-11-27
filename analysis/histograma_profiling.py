import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from openpyxl.utils import column_index_from_string

# ==========================================================
# 1. Leitura e Preparação dos Dados (Profiling - cumtime_top20)
# ==========================================================
ARQUIVO = "Cópia de reproducedTests_Classificado_Profissional_100.xlsx"
ABA = "Paper - Table 2"

# Colunas da aba "Paper - Table 2" (Profiling - cumtime_top20):
#   T  = Result (Profiling)
#   AC = Passed AVG (cumtime_top20)   AD = Passed SD   AE = Passed CV
#   AF = Failed AVG (cumtime_top20)   AG = Failed SD   AH = Failed CV
# (U/V/W/X/Y/Z são do ncalls; AB = Groups ncalls; AJ = Groups cumtime_top20)
COLUNAS = {
    "T":  "Result",
    "AC": "Passed AVG",
    "AD": "Passed SD",
    "AF": "Failed AVG",
    "AG": "Failed SD",
}

# Verificação de segurança: confere o cabeçalho (linha 2) antes de ler
cab = pd.read_excel(ARQUIVO, sheet_name=ABA, header=None, nrows=3)

for letra in ["AC", "AF"]:
    texto = str(cab.iloc[1, column_index_from_string(letra) - 1])
    if "cumtime_top20" not in texto:
        raise SystemExit(f"Coluna {letra} não é cumtime_top20 (cabeçalho: {texto!r}).")

texto_result = str(cab.iloc[2, column_index_from_string("T") - 1])
if "result" not in texto_result.lower():
    raise SystemExit(f"Coluna T não é 'Result' (cabeçalho: {texto_result!r}).")

df = pd.read_excel(
    ARQUIVO,
    sheet_name=ABA,
    header=None,
    skiprows=3,
    usecols=",".join(COLUNAS.keys()),
    names=list(COLUNAS.values()),
)

for coluna in ["Passed AVG", "Passed SD", "Failed AVG", "Failed SD"]:
    df[coluna] = pd.to_numeric(
        df[coluna].astype(str).str.replace(",", ".", regex=False),
        errors="coerce",
    )

df = df.dropna(how="all")
df["Result"] = df["Result"].astype(str).str.strip()

# Filtrar estritamente os 101 "Observed Flaky Test"
observados = df[df["Result"] == "Observed Flaky Test"].copy()
print(f"Total de 'Observed Flaky Test' (Profiling): {len(observados)}")

if len(observados) == 0:
    print("\n=== Valores únicos na coluna Result ===")
    print(df["Result"].value_counts(dropna=False).head(10))
    raise SystemExit("Nenhum 'Observed Flaky Test' encontrado — confira a saída acima.")

# Dados do Boxplot (AVG) - Excluindo os 0.0
passed_avg = observados[observados["Passed AVG"] > 0]["Passed AVG"].dropna()
failed_avg = observados[observados["Failed AVG"] > 0]["Failed AVG"].dropna()

# Verificação
print(f"\n{'Coluna':<12} | {'Total':>5} | {'NaN':>3} | {'Zeros':>5} | {'> 0':>3} | Menor valor (s)")
for coluna in ["Passed AVG", "Failed AVG"]:
    s = observados[coluna]
    print(f"{coluna:<12} | {len(s):>5} | {s.isna().sum():>3} | {(s == 0).sum():>5} | "
          f"{(s > 0).sum():>3} | {s[s > 0].min():.4f}")

# Dados do Histograma (SD) - Todos os 101 testes (incluindo 0.0)
passed_sd = observados["Passed SD"].dropna()
failed_sd = observados["Failed SD"].dropna()

# ==========================================================
# 2. Configurações Globais de Gráfico
# ==========================================================
plt.rcParams.update({
    "font.size": 11,
    "font.family": "sans-serif",
    "axes.titleweight": "bold",
    "axes.labelweight": "bold",
})

# ==========================================================
# FUNÇÃO 1: BOXPLOT (AVG) — Y em log
# ==========================================================
def plot_boxplot_log(ax, dado, titulo, cor, ylim=None):
    ax.boxplot(
        dado, patch_artist=True, widths=0.5, showmeans=True, meanline=False,
        boxprops=dict(facecolor=cor, linewidth=1.5),
        medianprops=dict(color="black", linewidth=1.5),
        whiskerprops=dict(linewidth=1.5),
        capprops=dict(linewidth=1.5),
        flierprops=dict(marker='o', markerfacecolor='red', markeredgecolor='black',
                        markersize=4, alpha=0.6),
        meanprops=dict(marker='D', markerfacecolor='yellow', markeredgecolor='black',
                       markersize=6),
    )
    ax.set_title(titulo, fontweight="bold", fontsize=13)
    ax.set_xticks([])
    ax.set_yscale("log")
    if ylim is not None:
        ax.set_ylim(ylim)
    ax.grid(axis="y", linestyle="--", alpha=0.4, which="both")

    handles = [
        Line2D([0], [0], color="black", linewidth=2.0,
               label=f"Median = {dado.median():,.2f}"),
        Line2D([0], [0], marker='D', color='w', markerfacecolor='yellow',
               markeredgecolor='black', markersize=7,
               label=f"Mean = {dado.mean():,.2f}"),
    ]
    ax.legend(handles=handles, fontsize=10, loc="upper right", framealpha=0.9)


# ==========================================================
# FUNÇÃO 2: HISTOGRAMA (SD) — X em symlog, Y em log
# ==========================================================
# Escala X compartilhada com a Figura 1: 10^-1 até 10^2
X_MIN_LOG = -1.0      # 10^-1
X_MAX_LOG = 2.0       # 10^2
LINTHRESH = 1e-3      # transição linear->log (para a barra isolada de zeros)

# Bins: 1ª caixa [0] para zeros exatos, depois faixas log de 10^-3 a 10^2
BINS_SD = [0] + list(np.logspace(-3, 2, 21))

def plot_scientific_histogram(ax, dado, titulo, cor, ylim=None):
    contagens, bordas, patches = ax.hist(
        dado, bins=BINS_SD, color=cor, edgecolor="black", linewidth=1.2, alpha=0.9
    )

    ax.set_xscale('symlog', linthresh=LINTHRESH, linscale=1.0)
    ax.set_yscale('log')

    # Eixo X de 0 (para a barra de zeros) até 10^2
    ticks = [0, 1e-1, 1e0, 1e1, 1e2]
    tick_labels = ["0", "$10^{-1}$", "$10^{0}$", "$10^{1}$", "$10^{2}$"]
    ax.set_xticks(ticks)
    ax.set_xticklabels(tick_labels, fontsize=11, fontweight='bold')
    ax.set_xlim(0, 10 ** X_MAX_LOG)

    # Rótulos das barras (contagens > 0)
    for count, patch in zip(contagens, patches):
        if count > 0:
            x_center = patch.get_x() + patch.get_width() / 2
            if patch.get_x() > 0:
                x_center = np.sqrt(patch.get_x() * (patch.get_x() + patch.get_width()))
            ax.text(x_center, count * 1.15, f"{int(count)}",
                    ha="center", va="bottom", fontsize=10, fontweight="bold")

    ax.axvline(dado.median(), color="black", linewidth=2.0, linestyle="-",
               label=f"Median = {dado.median():,.4f}")
    ax.axvline(dado.mean(), color="red", linewidth=2.0, linestyle="--",
               label=f"Mean = {dado.mean():,.4f}")

    ax.set_title(titulo, pad=15, fontsize=14, fontweight="bold")
    ax.set_ylabel("Number of Tests (log scale)", fontsize=12, fontweight="bold")
    ax.set_xlabel("cumtime_top20 (seconds) - SymLog Scale",
                  fontsize=12, fontweight="bold")

    if ylim is not None:
        ax.set_ylim(*ylim)

    ax.grid(axis="y", linestyle=":", alpha=0.6, which="both")
    ax.legend(fontsize=10, loc="upper right", framealpha=0.9,
              borderpad=0.9, handlelength=2.5)

    pct_zero = 100 * (dado == 0).sum() / len(dado)
    ax.text(0.03, 0.88,
            f"Exact Zeros: {int((dado == 0).sum())} ({pct_zero:.1f}%)",
            transform=ax.transAxes, ha="left", va="top",
            fontsize=10, fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.4", facecolor="white",
                      edgecolor="black", alpha=0.9))


# ==========================================================
# 3. FIGURA 1: AVG (Boxplot, Y log) — Y COMPARTILHADO
# ==========================================================
fig_avg, axs_avg = plt.subplots(1, 2, figsize=(10, 5))

vmin_avg = min(passed_avg.min(), failed_avg.min())
vmax_avg = max(passed_avg.max(), failed_avg.max())
ylim_avg = (10 ** np.floor(np.log10(vmin_avg)), 10 ** np.ceil(np.log10(vmax_avg)))

plot_boxplot_log(axs_avg[0], passed_avg, "Passing Executions", "#AEC7E8", ylim=ylim_avg)
plot_boxplot_log(axs_avg[1], failed_avg, "Failing Executions", "#FF9896", ylim=ylim_avg)

axs_avg[0].set_ylabel("cumtime_top20 (seconds) - Log Scale", fontsize=12, fontweight="bold")
axs_avg[1].set_ylabel("cumtime_top20 (seconds) - Log Scale", fontsize=12, fontweight="bold")

plt.tight_layout()
plt.savefig("histograms_profiling_avg_passed_failed.png", dpi=600, bbox_inches="tight")
print("\nFigura 1 Salva: histograms_profiling_avg_passed_failed.png")

# ==========================================================
# 4. FIGURA 2: SD (Histograma, X e Y em log) — Y COMPARTILHADO
# ==========================================================
# Contagens globais com os MESMOS bins (para achar o topo do Y)
contagens_passed, _ = np.histogram(passed_sd, bins=BINS_SD)
contagens_failed, _ = np.histogram(failed_sd, bins=BINS_SD)

# Piso do log a partir das contagens NÃO-ZERADAS
mins = []
for c in (contagens_passed, contagens_failed):
    nz = c[c > 0]
    if len(nz):
        mins.append(nz.min())
ymin_sd = min(mins) * 0.8 if mins else 0.5
ymax_sd = max(contagens_passed.max(), contagens_failed.max()) * 1.25
ylim_sd = (ymin_sd, ymax_sd)

fig_sd, axs_sd = plt.subplots(1, 2, figsize=(14, 6))

plot_scientific_histogram(axs_sd[0], passed_sd, "Passing Executions",
                          "#AEC7E8", ylim=ylim_sd)
plot_scientific_histogram(axs_sd[1], failed_sd, "Failing Executions",
                          "#FF9896", ylim=ylim_sd)

plt.tight_layout()
plt.savefig("histograms_profiling_sd_scientific.png", dpi=600, bbox_inches="tight")
print("Figura 2 Salva: histograms_profiling_sd_scientific.png")

plt.show()
