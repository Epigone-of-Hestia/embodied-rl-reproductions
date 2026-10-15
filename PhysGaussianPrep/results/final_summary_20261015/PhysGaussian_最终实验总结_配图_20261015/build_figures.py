"""Derive summary figures and audit numbers from existing lightweight evidence only."""
import hashlib
import json
from pathlib import Path
import re
import sys
import zipfile

sys.stdout.reconfigure(encoding="utf-8")

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from matplotlib import font_manager

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
plt.rcParams.update({"font.family": "Microsoft YaHei", "axes.unicode_minus": False,
                     "font.size": 11, "figure.facecolor": "white", "savefig.facecolor": "white"})


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


summary_path = ROOT / "PhysGaussian_完整流程统计摘要_20261015.json"
derived_path = ROOT / "PhysGaussian_后续验证_20261015/derived.json"
summary, derived = load(summary_path), load(derived_path)
assert derived["source_summary_sha256"] == sha(ROOT / "PhysGaussian_后续验证_20261015/summary.json"), "Derived statistics reference a different follow-up summary"
stages = summary["host_stage_off_async_io"]
shares = summary["host_shares_off_async_io"]
host_total = stages["mpm"] / (shares["mpm"] / 100)
outside = host_total * shares["OUTSIDE_STAGE"] / 100
host_groups = {
    "MPM循环与提交": stages["mpm"],
    "MPM后继依赖等待": stages["mpm_dependency_wait"],
    "相机配置": stages["camera"],
    "导出与渲染准备": sum(stages[x] for x in ["derived_state_export", "derived_dependency_wait", "geometry_transform", "sh_colors", "rasterizer"]),
    "图像回传与CPU输出": sum(stages[x] for x in ["image_d2h", "image_cpu_format", "png_write"]),
    "其余控制": stages["simulation_output"] + stages["frame_drain"] + outside,
}
assert abs(sum(host_groups.values()) - host_total) < 1e-6
trace = next(x for x in summary["traces"] if x["campaign"] == "trace" and
             x["run"] == "diagnostics-off_async_io_00" and x["label"] == "frame_0064")
gpu_total = trace["gpu_activity_sum_ms"]
kernels = dict(trace["top_kernels_us"])
gpu_mpm = next(v["duration_sum_us"] / 1000 for k, v in trace["stage_gpu_activities"].items() if k.endswith("phase=mpm"))
gpu_raster = next(v["duration_sum_us"] / 1000 for k, v in trace["stage_gpu_activities"].items() if k.endswith("phase=rasterizer"))
gpu_groups = {
    "P2G散射": kernels["p2g_apic_with_stress_cuda_kernel_forward"] / 1000,
    "G2P回插": kernels["g2p_cuda_kernel_forward"] / 1000,
    "本构与应力": kernels["compute_stress_from_F_trial_cuda_kernel_forward"] / 1000,
    "网格清零": kernels["zero_grid_cuda_kernel_forward"] / 1000,
}
gpu_groups["其余MPM活动"] = gpu_mpm - sum(gpu_groups.values())
gpu_groups["光栅化阶段活动"] = gpu_raster
gpu_groups["其余设备活动"] = gpu_total - gpu_mpm - gpu_raster
assert abs(sum(gpu_groups.values()) - gpu_total) < 1e-6
assert trace["attributed_duration_pct"] == 100
assert trace["collector"]["dropped_records"] == trace["collector"]["invalid_timestamps"] == 0
assert not trace["collector"]["errors"]


def flow():
    fig, ax = plt.subplots(figsize=(13.8, 6.5), dpi=150)
    ax.set(xlim=(0, 1), ylim=(0, 1))
    ax.axis("off")
    ax.text(.02, .98, "PhysGaussian 前向实验流程", va="top", fontsize=19, weight="bold", color="#17324d")
    ax.text(.02, .89, "一次初始化与逐帧执行分账；每帧包含 400 个物理子步", va="top", fontsize=11, color="#536478")

    def box(x, y, w, h, title, subtitle, color):
        p = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.009,rounding_size=0.012",
                           facecolor=color, edgecolor="none")
        ax.add_patch(p)
        ax.text(x + w/2, y + h*.68, title, ha="center", va="center", fontsize=11, weight="bold", color="#17324d")
        ax.text(x + w/2, y + h*.28, subtitle, ha="center", va="center", fontsize=9.4, color="#354b60")

    def arrow(a, b, color="#8394a5"):
        ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=14, color=color, linewidth=1.5))

    box(.03, .73, .94, .10, "初始化一次", "加载预训练模型 → 高斯预处理 → 粒子与材料 → 求解器和相机初始化", "#e9eff5")
    texts = [("相机准备", "配置与输入拷贝"), ("物理演进", "400 次 MPM 子步"),
             ("导出与变换", "协方差 / 旋转 / SH"), ("3DGS 光栅化", "生成浮点图像"), ("图像输出", "D2H / 格式 / PNG")]
    xs = [.03, .225, .42, .615, .81]
    for i, (title, sub) in enumerate(texts):
        box(xs[i], .49, .16, .13, title, sub, "#fbe4da" if i == 1 else "#e9f1f8")
        if i:
            arrow((xs[i-1]+.16, .555), (xs[i]-.006, .555))
    arrow((.11, .73), (.11, .64))
    ax.plot([.30, .30], [.48, .37], color="#d67c53", linewidth=1.5)
    ax.text(.03, .35, "每个 MPM 子步的关键依赖", fontsize=11, weight="bold", color="#7e452e")
    steps = [("网格清零", "粒子力与约束"), ("本构应力", "由 F_trial 更新"),
             ("P2G 散射", "粒子 → 网格"), ("网格更新", "归一化 / 重力 / 边界"), ("G2P 回插", "更新 x / v / C / F_trial")]
    for i, (title, sub) in enumerate(steps):
        box(xs[i], .14, .16, .13, title, sub, "#fbd4bf" if i == 2 else "#faf0e8")
        if i:
            arrow((xs[i-1]+.16, .205), (xs[i]-.006, .205), "#c59578")
    ax.text(.03, .035, "配置：171553 粒子 · 50³ 网格 · dt = 0.0001 s · 模拟帧间隔 0.04 s · 800 × 800 PNG", fontsize=10, color="#536478")
    fig.savefig(HERE / "01_实验流程.png", bbox_inches="tight")
    plt.close(fig)


def costs():
    fig = plt.figure(figsize=(13.8, 7.2), dpi=150)
    fig.text(.06, .95, "两种开销口径分别闭合，不能相加", fontsize=19, weight="bold", color="#17324d")
    palettes = [["#d45b3b", "#edab8c", "#407a9e", "#7da5be", "#55a48d", "#bcc6ce"],
                ["#286caa", "#55a5b5", "#8c6bb1", "#c1a8d2", "#b8cfdf", "#d6a150", "#c9cdd2"]]
    for i, (groups, total, y, title) in enumerate([
        (host_groups, host_total, .63, "主机经过时间  完整流程批次 100 个正式帧平均 394.682 ms"),
        (gpu_groups, gpu_total, .25, "GPU 活动累计  同批次第 65 帧独立剖析 384.172 ms"),
    ]):
        ax = fig.add_axes([.06, y, .90, .15])
        left = 0
        for (name, value), color in zip(groups.items(), palettes[i]):
            pct = value/total*100
            ax.barh([0], [pct], left=[left], color=color, height=.62, label=f"{name} {pct:.2f}%")
            if pct > 6:
                ax.text(left+pct/2, 0, f"{pct:.2f}%", ha="center", va="center", color="white" if color in ["#d45b3b", "#286caa", "#55a5b5", "#8c6bb1"] else "#17324d", weight="bold", fontsize=12)
            left += pct
        ax.set(xlim=(0, 100), ylim=(-.6, .6), yticks=[])
        ax.set_xticks([0, 25, 50, 75, 100], ["0%", "25%", "50%", "75%", "100%"])
        ax.set_title(title, loc="left", fontsize=12, pad=10)
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.spines["bottom"].set_color("#dce2e8")
        ax.tick_params(axis="x", colors="#718093", length=0)
        ax.legend(loc="upper left", bbox_to_anchor=(0, -.25), ncol=3, frameon=False, fontsize=9, columnspacing=1.7)
    fig.text(.06, .035, "主机等待承接设备工作，不是可直接删除的 CPU 浪费；GPU 比例不是整帧壁钟比例。两个面板样本窗口不同。", fontsize=10, color="#536478")
    fig.savefig(HERE / "02_主机与GPU开销.png", bbox_inches="tight")
    plt.close(fig)


def scaling():
    order = ["particles25", "particles50", "baseline", "grid32", "image400", "image1200"]
    labels = ["25% 粒子", "50% 粒子", "基准", "32³ 网格", "400² 图像", "1200² 图像"]
    vals = [derived["scaling"][x]["frame_ms"]["mean"] for x in order]
    stds = [derived["scaling"][x]["frame_ms"]["sample_std"] for x in order]
    fig, ax = plt.subplots(figsize=(12.4, 5.5), dpi=150)
    fig.subplots_adjust(top=.76, bottom=.21, left=.08, right=.98)
    fig.text(.08, .94, "单因素负载变化  不是同质量加速", fontsize=18, weight="bold", color="#17324d")
    fig.text(.08, .865, "每配置 5 个独立进程；误差线为进程均值的样本标准差。64³ 试跑失稳，无有效性能点。", fontsize=10.5, color="#536478")
    bars = ax.bar(range(len(vals)), vals, yerr=stds, capsize=4,
                  color=["#7caac9", "#7caac9", "#d9734e", "#96a4b0", "#67ab98", "#67ab98"], width=.62)
    for bar, v in zip(bars, vals):
        ax.text(bar.get_x()+bar.get_width()/2, v+14, f"{v:.2f}", ha="center", fontsize=11)
    ax.set_xticks(range(len(vals)), labels)
    ax.set_ylabel("整帧主机经过时间 ms")
    ax.set_ylim(0, 480)
    ax.grid(axis="y", color="#e7edf1")
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)
    fig.text(.08, .06, "改变粒子/网格会改变物理离散与初始化；改变像素会改变输出规格。性能点不能代替质量等价验证。", fontsize=10, color="#536478")
    fig.savefig(HERE / "03_规模与负载.png", bbox_inches="tight")
    plt.close(fig)


flow()
costs()
scaling()
reports = {
    "PhysGaussian_完整流程开销报告_20261015.md": "504854141e8fea7f89361d29e2a0bdbdc2ca5f81c3108519ff1b96a8efc11749",
    "PhysGaussian_后续验证_20261015/报告.md": "dddd6a8cc5aeb666268cc1e42af732d6452d18225fdbd8887e216d9dc682011e",
    "PhysGaussian_基线与优化报告_20261014.md": "520461264d065519038d8c4ebe156e67c2f2f76d7470fe257fabc09a52f8294c",
}
assert all(sha(ROOT / p) == h for p, h in reports.items()), "Original report changed"
mpm = host_groups["MPM循环与提交"] + host_groups["MPM后继依赖等待"]
io = host_groups["图像回传与CPU输出"]
calc = {
    "schema": 1,
    "source_report_sha256": reports,
    "summary_sha256": sha(summary_path),
    "derived_sha256": sha(derived_path),
    "host_total_ms_A": host_total,
    "host_groups_ms_A": host_groups,
    "host_groups_pct_A": {k: v/host_total*100 for k, v in host_groups.items()},
    "host_stage_details_A": {k: {"ms": v, "pct": shares[k]} for k, v in stages.items()},
    "host_outside_ms_A": outside,
    "gpu_total_ms_A_frame65": gpu_total,
    "gpu_groups_ms_A_frame65": gpu_groups,
    "gpu_groups_pct_A_frame65": {k: v/gpu_total*100 for k, v in gpu_groups.items()},
    "hypothetical_no_new_overlap": {
        "io_eliminated_host_speedup": host_total/(host_total-io),
        "non_p2g_gpu_ms_same_profile": gpu_total-gpu_groups["P2G散射"],
        "mpm_speedup_2x_host_ms": host_total-mpm+mpm/2,
        "mpm_speedup_4x_host_ms": host_total-mpm+mpm/4,
    },
    "structural_conditional_estimates": {
        "all_particles_active_neighbor_contributions_per_step": 171553*27,
        "all_particles_active_scalar_component_additions_per_step": 171553*27*4,
        "all_particles_active_scalar_component_additions_per_frame": 171553*27*4*400,
        "one_FP32_mass_and_momentum_grid_bytes": 50**3*4*4,
        "one_FP32_mass_and_momentum_grid_MiB": 50**3*4*4/(1024**2),
        "meaning": "Logical components and storage capacity only; not measured atomic transactions, DRAM traffic, or FPGA device utilization.",
    },
    "figures": {p.name: {"bytes": p.stat().st_size, "sha256": sha(p)} for p in sorted(HERE.glob("*.png"))},
}
(HERE / "计算与来源.json").write_text(json.dumps(calc, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
report = ROOT / "PhysGaussian_最终实验总结_20261015.md"
if report.exists():
    body = report.read_text(encoding="utf-8")
    audit_path = HERE / "核对回执.json"
    audit_path.write_text(json.dumps({"status": "IN_PROGRESS"})+"\n", encoding="utf-8")
    for i, line in enumerate(body.splitlines()[:-1]):
        if line.startswith("#"):
            assert body.splitlines()[i+1] == "", f"Missing heading spacing: {line}"
    for label, path in re.findall(r"!?\[([^\]]*)\]\(([^)]+)\)", body):
        if path.startswith(("https://", "http://", "#")):
            continue
        assert (ROOT / path).is_file(), f"Broken local reference: {path}"
    assert "D:/" not in body and "D:\\" not in body
    assert "已释放" in body and "GitHub Release" in body
    numerical_tokens = [f"{host_total:.3f}", f"{mpm:.3f}", f"{gpu_total:.3f}",
                        f"{gpu_groups['P2G散射']:.3f}", f"{gpu_total-gpu_groups['P2G散射']:.3f}",
                        f"{host_total-io:.3f}", f"{host_total-mpm+mpm/2:.3f}",
                        f"{host_total-mpm+mpm/4:.3f}",
                        f"{derived['scaling']['baseline']['frame_ms']['mean']:.3f}",
                        f"{derived['scaling']['baseline']['frame_ms']['sample_std']:.3f}"]
    assert all(t in body for t in numerical_tokens), "Derived value missing from summary"
    checks = {"status": "PASS", "original_reports_unchanged": True, "host_groups_close": True, "gpu_groups_close": True,
              "heading_and_local_link_checks": True, "no_local_absolute_path": True,
              "critical_numerical_tokens": numerical_tokens,
              "new_experiments_or_payload_downloads": False, "report_sha256": sha(report)}
    (HERE / "核对回执.json").write_text(json.dumps(checks, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    members = [report, HERE / "build_figures.py", HERE / "计算与来源.json", HERE / "核对回执.json"] + sorted(HERE.glob("*.png"))
    package = ROOT / "PhysGaussian_最终实验总结_汇报资料包_20261015.zip"
    with zipfile.ZipFile(package, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for path in members:
            z.write(path, path.relative_to(ROOT).as_posix())
    with zipfile.ZipFile(package) as z:
        assert z.testzip() is None
        assert len(z.infolist()) == len(members)
        for path in members:
            assert hashlib.sha256(z.read(path.relative_to(ROOT).as_posix())).hexdigest() == sha(path)
    package_receipt = {"status": "PASS", "members": len(members), "bytes": package.stat().st_size,
                       "sha256": sha(package), "all_members_readback_match": True,
                       "model_or_NPZ_payload_included": False}
    (HERE / "分享包核验.json").write_text(json.dumps(package_receipt, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
print(json.dumps({"host_total_A": host_total, "host_groups_A": host_groups,
                  "gpu_groups_pct_A": calc["gpu_groups_pct_A_frame65"],
                  "conditional_estimates": calc["structural_conditional_estimates"],
                  "hypothetical_budgets": calc["hypothetical_no_new_overlap"],
                  "figures": list(calc["figures"]), "source_reports_unchanged": True}, ensure_ascii=False))
