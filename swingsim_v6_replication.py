"""
SwingSimV6 Replication Package
Paper:  Conditional Public Recovery Contracts in a High-Productivity Economy:
        Second-Order Anti-Arbitrage Design, Constitutional Firewalls, and Stochastic Simulation
Author: Zibo Liu (刘子博), Independent Researcher
ORCID:  https://orcid.org/0009-0000-4502-7520
SSRN:   https://ssrn.com/abstract=7892740 (SSRN Working Paper No. 7892740)
Copyright (c) 2027 Zibo Liu. Licensed under CC BY-NC-ND 4.0 (attribution & citation required).
"""
import json
import os
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

# 配置学术期刊中英文字体（优先 Microsoft YaHei 确保 Unicode 符号零缺字警告）
plt.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'SimSun', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False
plt.rcParams['savefig.dpi'] = 300
plt.rcParams['figure.dpi'] = 300

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
FIG_DIR = os.path.join(OUT_DIR, "figures")
os.makedirs(FIG_DIR, exist_ok=True)


class SwingSimV6Engine:
    """支持主实验、单因子消融实验与时序轨迹追踪的 SwingSimV6 核心仿真引擎"""

    def __init__(
        self,
        initial_assets,
        specificity,
        attachable_wealth_ratio,
        shock_sequence,
        obsolete_flags_seq,
        group='E',
        ablation=None,
        p_detect=0.75,
        audit_delay=2,
        divest_intensity=0.55,
        beta_g=0.25,
        beta_n=0.12,
        budget_ratio=0.15,
        base_co_invest=0.25,
        seed=42,
    ):
        self.N = len(initial_assets)
        self.T = len(shock_sequence)
        self.group = group
        self.ablation = ablation  # None, 'no_dip', 'no_tranche_escrow', 'no_safeharbor', 'no_restraint_carveout', 'no_sunset_firewall'
        self.p_detect = p_detect
        self.audit_delay = audit_delay
        self.divest_intensity = divest_intensity
        self.beta_g, self.beta_n = beta_g, beta_n
        self.rng = np.random.RandomState(seed)

        # 解析各机制开关
        is_E = (group == 'E')
        self.use_dip_filter = is_E and (ablation != 'no_dip')
        self.use_tranche_escrow = is_E and (ablation != 'no_tranche_escrow')
        self.use_safeharbor = is_E and (ablation != 'no_safeharbor')
        self.use_restraint_carveout = is_E and (ablation != 'no_restraint_carveout')
        self.use_sunset_firewall = is_E and (ablation != 'no_sunset_firewall')

        self.base_co_invest = base_co_invest if self.use_dip_filter else 0.0

        self.assets = np.copy(initial_assets)
        self.specificity = np.copy(specificity)
        self.wealth_cap = self.assets * attachable_wealth_ratio
        self.productivity = np.ones(self.N, dtype=float)
        self.shock_sequence = shock_sequence
        self.obsolete_flags_seq = obsolete_flags_seq

        self.initial_pool = np.sum(self.assets) * budget_ratio
        self.pool_balance = self.initial_pool
        self.pool_exhausted_count = 0

        self.states = np.zeros(self.N, dtype=int)
        self.n_swing = np.zeros(self.N, dtype=int)
        self.support_timer = np.zeros(self.N, dtype=int)
        self.cd_counter = np.zeros(self.N, dtype=int)
        self.restruct_timer = np.zeros(self.N, dtype=int)
        self.strategy = np.zeros(self.N, dtype=int)
        self.firm_obsolete = np.zeros(self.N, dtype=bool)
        self.escrow_locked = np.zeros(self.N, dtype=float)
        self.pending_tranche2 = np.zeros(self.N, dtype=float)
        self.active_co_share = np.zeros(self.N, dtype=float)

        self.cash_spent = 0.0
        self.cash_recovered = 0.0
        self.L_debt = np.zeros(self.N, dtype=float)
        self.Pi_due = np.zeros(self.N, dtype=float)
        self.pending_claims = []
        self.total_clawback_recovered = 0.0
        self.write_off_debt = 0.0
        self.stakeholder_losses = 0.0
        self.rival_distortion_losses = 0.0
        self.zombie_drag_losses = 0.0

        self.total_crisis = 0
        self.total_crisis_assets = 0.0
        self.total_supported = 0
        self.total_recovered = 0
        self.total_refused = 0
        self.total_honest = 0
        self.preemptive_bank_runs = 0

        # 时序记录
        self.ts_pool_ratio = []
        self.ts_tfp = []

    def q_transfer_fn(self, d_intensity, macro_congestion):
        base_retention = 0.40
        efficiency = 1.30 * d_intensity - 1.15 * (d_intensity ** 2)
        return np.clip(base_retention + efficiency - 0.42 * macro_congestion, 0.10, 0.82)

    def evaluate_utilities(self, i, A_i, G_total, is_obsolete):
        u_liq = 0.12 * A_i
        if self.group == 'A':
            return -1.0, -1.0, u_liq, False, 'LIQUIDATE'

        p_rec_honest = 0.18 if is_obsolete else 0.78
        v_res_honest = (0.36 if is_obsolete else 0.84) * A_i

        if self.group in ['C', 'D', 'E']:
            m_rate = np.clip(
                1.0
                - self.beta_n * self.n_swing[i]
                - self.beta_g * ((self.L_debt[i] + G_total) / (A_i + 1e-4)),
                0.20,
                1.0,
            )
        else:
            m_rate = 0.90

        if self.group in ['B', 'C']:
            c_proc = 0.02 * A_i
        elif self.use_safeharbor:
            c_proc = 0.035 * A_i
        else:
            # 缺乏安全港时，官员避责审查导致高且异质的程序拖延耗损
            c_proc = (0.10 + 0.14 * ((i % 7) / 6.0)) * A_i

        if self.group in ['B', 'C']:
            c_escrow_eff = 0.0
        elif self.use_tranche_escrow:
            c_escrow_eff = (0.12 if is_obsolete else 0.16) * A_i
        else:
            c_escrow_eff = (0.012 if is_obsolete else 0.035) * A_i

        u_honest = (
            p_rec_honest * m_rate * max(0.0, v_res_honest - G_total - 0.12 * G_total)
            - c_proc
        )

        b_tunnel = 0.13 * A_i if self.use_tranche_escrow else 0.32 * A_i
        p_rec_fraud = 0.10 if is_obsolete else 0.25
        v_res_fraud = 0.45 * A_i

        decay = np.exp(-0.35 * self.audit_delay)
        det_prob = self.p_detect if self.group in ['D', 'E'] else 0.12
        theoretical_clawback = decay * (b_tunnel + 0.35 * A_i) + 0.30 * A_i
        actual_clawback = min(theoretical_clawback, c_escrow_eff + self.wealth_cap[i] * decay)

        u_fraud_undetected = b_tunnel + p_rec_fraud * m_rate * max(0.0, v_res_fraud - G_total)
        u_fraud_detected = u_fraud_undetected - actual_clawback - 0.04 * A_i
        u_fraud = (1.0 - det_prob) * u_fraud_undetected + det_prob * u_fraud_detected

        is_ic_ok = u_honest >= u_fraud
        if max(u_honest, u_fraud) < u_liq:
            return u_honest, u_fraud, u_liq, is_ic_ok, 'LIQUIDATE'
        return u_honest, u_fraud, u_liq, is_ic_ok, ('HONEST' if is_ic_ok else 'FRAUD')

    def reallocate_exited_factors(self):
        exited = np.where(self.states == 5)[0]
        free_market_entry = (self.group == 'A') or self.use_sunset_firewall
        reentry_prob = 0.45 if free_market_entry else 0.16
        for i in exited:
            if self.rng.rand() < reentry_prob:
                if self.firm_obsolete[i]:
                    self.productivity[i] *= 1.24
                elif self.specificity[i] < 0.35:
                    self.productivity[i] *= 1.01
                else:
                    self.productivity[i] *= 0.94
                self.states[i] = 0
                self.n_swing[i] = 0
                self.firm_obsolete[i] = False
                self.L_debt[i] = 0.0
                self.Pi_due[i] = 0.0

    def step(self, t):
        self.reallocate_exited_factors()
        distressed_ratio = np.mean(np.isin(self.states, [1, 2, 4]))

        rec_mask = self.states == 3
        self.cd_counter[rec_mask & (self.cd_counter > 0)] -= 1
        self.states[rec_mask & (self.cd_counter <= 0)] = 0

        for i in np.where(self.states == 4)[0]:
            self.restruct_timer[i] += 1
            A_i = self.assets[i]
            is_obs, is_fraud = self.firm_obsolete[i], (self.strategy[i] == 1)
            if (self.group != 'A') and (not self.use_restraint_carveout or not self.use_sunset_firewall):
                if not self.use_restraint_carveout:
                    self.rival_distortion_losses += (0.025 if is_obs else 0.015) * A_i
                if not self.use_sunset_firewall and is_obs:
                    self.zombie_drag_losses += 0.045 * A_i
                    self.rival_distortion_losses += 0.025 * A_i

            if self.restruct_timer[i] >= 2:
                q_trans = self.q_transfer_fn(self.divest_intensity, distressed_ratio)
                pub_share = 1.0 - self.active_co_share[i]
                t_cut = 0.13 if self.use_tranche_escrow else 0.32
                eff_asset = max(0.2 * A_i, A_i - (t_cut * A_i if is_fraud else 0.0))
                ext_w = 0.18 + 0.42 * self.specificity[i]
                succ_prob = 0.0 if (self.use_sunset_firewall and is_obs) else (0.15 if is_obs else (0.22 if is_fraud else 0.64))

                if self.rng.rand() < succ_prob:
                    self.states[i] = 3
                    self.cd_counter[i] = 4
                    self.total_recovered += 1
                    pub_recov = min(q_trans * 0.68 * eff_asset * pub_share, self.L_debt[i] + self.Pi_due[i])
                    self.cash_recovered += pub_recov
                    self.pool_balance += pub_recov
                    repay_l = min(pub_recov, self.L_debt[i])
                    self.L_debt[i] -= repay_l
                    self.Pi_due[i] = max(0.0, self.Pi_due[i] - (pub_recov - repay_l))
                    self.stakeholder_losses += (1.0 - q_trans) * 0.28 * ext_w * A_i
                else:
                    self.states[i] = 5
                    pub_recov = min(q_trans * 0.38 * eff_asset * pub_share, self.L_debt[i] + self.Pi_due[i])
                    self.cash_recovered += pub_recov
                    self.pool_balance += pub_recov
                    self.stakeholder_losses += (1.0 - q_trans * (eff_asset / A_i)) * 0.85 * ext_w * A_i
                    self.write_off_debt += max(0.0, self.L_debt[i] + self.Pi_due[i] - pub_recov)
                    self.L_debt[i], self.Pi_due[i] = 0.0, 0.0

        for i in np.where(self.states == 2)[0]:
            self.support_timer[i] += 1
            A_i = self.assets[i]
            is_fraud, is_obs = (self.strategy[i] == 1), self.firm_obsolete[i]

            if not self.use_restraint_carveout and self.group != 'A':
                self.rival_distortion_losses += (0.03 if is_obs else 0.022) * A_i
            if not self.use_sunset_firewall and is_obs and self.group != 'A':
                self.zombie_drag_losses += 0.045 * A_i
                self.productivity[i] *= 0.95

            if self.support_timer[i] == 1 and self.pending_tranche2[i] > 0:
                if self.use_tranche_escrow and is_fraud and (self.rng.rand() < 0.72):
                    self.pending_tranche2[i] = 0.0
                    self.pending_claims.append([t, i, 0.13 * A_i, self.escrow_locked[i]])
                    self.escrow_locked[i] = 0.0
                    self.states[i], self.restruct_timer[i] = 4, 0
                    continue
                else:
                    tr2 = self.pending_tranche2[i]
                    if self.pool_balance >= tr2:
                        self.pool_balance -= tr2
                        self.cash_spent += tr2
                        self.L_debt[i] += tr2
                        self.Pi_due[i] += 0.12 * tr2
                    self.pending_tranche2[i] = 0.0

            if self.support_timer[i] >= 2:
                p_rec = (0.10 if is_obs else 0.25) if is_fraud else (0.18 if is_obs else 0.78)
                succ = self.rng.rand() < p_rec
                if self.group in ['D', 'E'] and is_fraud and (self.rng.rand() < self.p_detect):
                    t_amt = (0.13 if self.use_tranche_escrow else 0.32) * A_i
                    self.pending_claims.append([t, i, t_amt, self.escrow_locked[i]])
                self.escrow_locked[i] = 0.0

                if succ:
                    self.states[i], self.cd_counter[i] = 3, 5
                    self.total_recovered += 1
                    if not is_obs:
                        self.productivity[i] *= 1.06
                    v_res_pub = (0.36 if is_obs else 0.84) * A_i * (1.0 - self.active_co_share[i])
                    if self.group == 'B':
                        repay = min(v_res_pub, self.L_debt[i])
                        recov_cash = min(v_res_pub, repay * 1.05)
                        self.cash_recovered += recov_cash
                        self.pool_balance += recov_cash
                        self.L_debt[i], self.Pi_due[i] = self.L_debt[i] - repay, 0.0
                    else:
                        p_paid = min(v_res_pub, self.L_debt[i])
                        self.L_debt[i] -= p_paid
                        rem = v_res_pub - p_paid
                        pi_paid = min(rem, self.Pi_due[i])
                        self.Pi_due[i] -= pi_paid
                        recov_cash = p_paid + pi_paid + 0.30 * max(0.0, rem - pi_paid)
                        self.cash_recovered += recov_cash
                        self.pool_balance += recov_cash
                else:
                    if self.group in ['D', 'E']:
                        self.states[i], self.restruct_timer[i] = 4, 0
                    else:
                        self.states[i] = 5
                        recov = min((0.14 * (1.0 - 0.35 * distressed_ratio)) * A_i, self.L_debt[i] + self.Pi_due[i])
                        self.cash_recovered += recov
                        self.pool_balance += recov
                        self.stakeholder_losses += (0.18 + 0.42 * self.specificity[i]) * A_i
                        self.write_off_debt += max(0.0, self.L_debt[i] + self.Pi_due[i] - recov)
                        self.L_debt[i], self.Pi_due[i] = 0.0, 0.0

        if self.group in ['D', 'E'] and self.pending_claims:
            rem_claims = []
            for t_trig, idx, tunnel_v, escrow_v in self.pending_claims:
                if t - t_trig >= self.audit_delay:
                    decay = np.exp(-0.35 * (t - t_trig))
                    act_rec = min((tunnel_v + 0.40 * self.assets[idx]) * decay, escrow_v + self.wealth_cap[idx] * decay)
                    self.cash_recovered += act_rec
                    self.pool_balance += act_rec
                    self.total_clawback_recovered += act_rec
                else:
                    rem_claims.append([t_trig, idx, tunnel_v, escrow_v])
            self.pending_claims = rem_claims

        shock_idx, obs_flags = self.shock_sequence[t], self.obsolete_flags_seq[t]
        is_macro_tsunami = (len(shock_idx) / float(self.N)) >= 0.20
        for k, i in enumerate(shock_idx):
            if self.states[i] == 0:
                self.states[i], self.firm_obsolete[i] = 1, obs_flags[k]
                self.total_crisis += 1
                self.total_crisis_assets += self.assets[i]

        # 缺乏存量物权安全隔离时 (D组 或 消融物权隔离组) 诱发银行提前抢跑抽贷
        if self.group in ['D', 'E'] and (not self.use_restraint_carveout):
            cand = np.where(self.states == 0)[0]
            for rv in cand[self.rng.rand(len(cand)) < 0.022]:
                self.states[rv], self.firm_obsolete[rv] = 1, False
                self.total_crisis += 1
                self.total_crisis_assets += self.assets[rv]
                self.preemptive_bank_runs += 1

        for i in np.where(self.states == 1)[0]:
            A_i, is_obs = self.assets[i], self.firm_obsolete[i]
            if self.use_sunset_firewall and self.n_swing[i] >= 1:
                self.fast_factor_release(i, A_i)
                continue
            if self.group == 'E' and self.specificity[i] < 0.35:
                self.fast_factor_release(i, A_i)
                continue

            co_share = self.base_co_invest
            if self.use_dip_filter:
                if is_macro_tsunami:
                    co_share = 0.10
                    priv_ok = (self.rng.rand() < 0.15) if is_obs else (self.rng.rand() < 0.86)
                else:
                    priv_ok = (self.rng.rand() < 0.10) if is_obs else (self.rng.rand() < 0.91)
                if not priv_ok:
                    self.fast_factor_release(i, A_i)
                    continue

            G_total = 0.40 * A_i
            G_pub = G_total * (1.0 - co_share)
            _, _, _, _, dec = self.evaluate_utilities(i, A_i, G_total, is_obs)
            if dec == 'LIQUIDATE':
                self.total_refused += 1
                self.disorderly_liquidate(i, A_i, distressed_ratio)
                continue

            first_tranche = 0.5 * G_pub if self.use_tranche_escrow else G_pub
            if self.pool_balance < first_tranche:
                self.pool_exhausted_count += 1
                self.disorderly_liquidate(i, A_i, distressed_ratio)
                continue

            self.states[i], self.support_timer[i], self.active_co_share[i] = 2, 0, co_share
            self.total_supported += 1
            self.n_swing[i] += 1
            self.pool_balance -= first_tranche
            self.cash_spent += first_tranche
            self.L_debt[i] += first_tranche
            self.Pi_due[i] += 0.12 * first_tranche
            self.pending_tranche2[i] = G_pub - first_tranche

            if self.group in ['B', 'C']:
                self.escrow_locked[i] = 0.0
            elif self.use_tranche_escrow:
                self.escrow_locked[i] = (0.12 if is_obs else 0.16) * A_i
            else:
                self.escrow_locked[i] = (0.012 if is_obs else 0.035) * A_i

            is_fraud = dec == 'FRAUD'
            self.strategy[i] = 1 if is_fraud else 0
            if is_fraud:
                self.stakeholder_losses += (0.06 if self.use_tranche_escrow else 0.18) * A_i
            else:
                self.total_honest += 1

        self.ts_pool_ratio.append(self.pool_balance / max(1.0, self.initial_pool))
        self.ts_tfp.append(float(np.mean(self.productivity)))

    def fast_factor_release(self, i, A_i):
        spend = min(self.pool_balance, 0.015 * A_i)
        self.cash_spent += spend
        self.cash_recovered += spend
        self.stakeholder_losses += (0.09 + 0.20 * self.specificity[i]) * A_i
        self.states[i] = 5

    def disorderly_liquidate(self, i, A_i, distressed_ratio):
        spend = min(self.pool_balance, 0.04 * A_i)
        self.pool_balance -= spend
        self.cash_spent += spend
        recov = min(spend, 0.16 * (1.0 - 0.35 * distressed_ratio) * A_i)
        self.cash_recovered += recov
        self.pool_balance += recov
        self.stakeholder_losses += (0.18 + 0.42 * self.specificity[i]) * (1.0 + 0.35 * distressed_ratio) * A_i
        self.states[i] = 5

    def run(self):
        for t in range(self.T):
            self.step(t)
        c_safe, s_safe = max(1, self.total_crisis), max(1, self.total_supported)
        spent_safe, exp_safe = max(1e-4, self.cash_spent), max(1.0, self.total_crisis_assets)
        deficit = max(0.0, self.cash_spent - self.cash_recovered)
        return {
            'SupRecov': self.total_recovered / s_safe if self.total_supported > 0 else 0.0,
            'NetRecov': (self.cash_recovered - self.cash_spent) / spent_safe,
            'HonestRate': self.total_honest / s_safe if self.total_supported > 0 else 0.0,
            'RejectRate': self.total_refused / c_safe,
            'ExhaustRate': self.pool_exhausted_count / c_safe,
            'StakeLoss': self.stakeholder_losses / exp_safe,
            'DistortLoss': (self.rival_distortion_losses + self.zombie_drag_losses) / exp_safe,
            'TotalSocCost': (
                deficit + self.stakeholder_losses + self.rival_distortion_losses + self.zombie_drag_losses
            ) / exp_safe,
            'ProdIndex': float(np.mean(self.productivity)),
            'PoolEnd': self.pool_balance / max(1.0, self.initial_pool),
            'ts_pool': self.ts_pool_ratio,
            'ts_tfp': self.ts_tfp,
        }


def generate_scenario(seed, n_firms=600, n_steps=50):
    rng = np.random.RandomState(seed)
    init_assets = rng.uniform(50.0, 150.0, n_firms)
    specificity = rng.beta(2.0, 2.0, n_firms)
    wealth_ratio = rng.uniform(0.05, 0.45, n_firms)
    shocks, obs_seq = [], []
    for t in range(n_steps):
        if t in [12, 13, 14, 30, 31, 32]:
            p_s, p_o = 0.26, 0.45
        else:
            p_s, p_o = 0.045, 0.30
        idx = np.where(rng.rand(n_firms) < p_s)[0]
        obs = rng.rand(len(idx)) < p_o
        shocks.append(idx)
        obs_seq.append(obs)
    return init_assets, specificity, wealth_ratio, shocks, obs_seq


def draw_fig1_architecture():
    """图 1：二阶闭环有条件恢复契约的准入分流、分段质押拦截与宪制隔离架构图"""
    fig, ax = plt.subplots(figsize=(10.5, 5.8))
    ax.set_xlim(0, 10.5)
    ax.set_ylim(0, 5.8)
    ax.axis('off')

    def box(x, y, w, h, text, fc='#F4F6F9', ec='#1F3A60', lw=1.4, fontsize=9.5, bold=False, tc='#102038'):
        p = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.08,rounding_size=0.12", facecolor=fc, edgecolor=ec, linewidth=lw)
        ax.add_patch(p)
        weight = 'bold' if bold else 'normal'
        ax.text(x + w / 2, y + h / 2, text, ha='center', va='center', fontsize=fontsize, fontweight=weight, color=tc, linespacing=1.35)

    def arrow(x1, y1, x2, y2, label="", lx=0, ly=0, color='#2C3E50', style='-|>', ls='-'):
        arr = FancyArrowPatch((x1, y1), (x2, y2), arrowstyle=style, mutation_scale=13, linewidth=1.3, color=color, linestyle=ls)
        ax.add_patch(arr)
        if label:
            ax.text((x1 + x2) / 2 + lx, (y1 + y2) / 2 + ly, label, ha='center', va='center', fontsize=8.5, color=color,
                    bbox=dict(boxstyle='round,pad=0.15', facecolor='white', edgecolor='none', alpha=0.85))

    # 顶层宪制防火墙横幅
    box(0.3, 4.95, 9.9, 0.62,
        "宪制隔离层：【管办彻底分离墙】（恢复基金纯被动受托，严禁染指行业准入审批） + 【存量担保物权隔离】（防商业银行抢跑抽贷）",
        fc='#EAEFF5', ec='#1B365D', lw=1.6, fontsize=9.5, bold=True)

    # 左：危机与三重准入漏斗
    box(0.3, 3.55, 2.1, 1.0, "常态经营遭遇冲击\n(State 1: Crisis)\n流动性断裂", fc='#FFF8E7', ec='#B7791F', bold=True)
    box(2.9, 3.55, 2.4, 1.0, "准入漏斗与一生一次核验\n1. 累计救助次数 n < 1\n2. 外部性 θ ≥ 0.35 (非人为绑定)\n3. ≥25% 私人DIP领投 (配海啸阀)", fc='#EDF2F7', ec='#2B6CB0')
    box(2.9, 1.85, 2.4, 0.95, "快速创造性破坏通道\n(State 5: Fast Exit)\n简易清算释放算力/人才\n自然人由外生 UBI 无缝兜底", fc='#F7FAFC', ec='#718096')

    # 中右：分段质押托底与中期拦截
    box(5.85, 3.55, 2.15, 1.0, "受控托底期 (State 2)\n官员按【程序安全港】核准\n动态折价质押 + 拨首期 50%\n【受助期反倾销竞争禁令】", fc='#E6FFFA', ec='#2C7A7B', bold=True)
    box(8.4, 3.55, 1.8, 1.0, "恢复与冷却期\n(State 3: Recovered)\n拨二期款恢复造血\n顺位回笼 L → Π → E", fc='#EBF8FF', ec='#2B6CB0', bold=True)

    # 下右：中期冻结与绝对物理死期
    box(5.85, 1.85, 2.15, 0.95, "物理死期重组隔离 (State 4)\n中期识破掏空截停二期款\n没收质押物 + 穿透 UBO 追索\n剥离核心业务 (q_transfer)", fc='#FFF5F5', ec='#C53030')
    box(8.4, 1.85, 1.8, 0.95, "绝对物理死期拆解\n(Hard Sunset Exit)\n18个月届满零行政展期\n强制拍卖喂养 AI 新物种", fc='#EDF2F7', ec='#4A5568', bold=True)

    # 底部外生底座
    box(0.3, 0.35, 9.9, 0.95,
        "宏观要素新陈代谢闭环：出清产能释放算力、人才与市场份额 ──> 新一代 AI 原生组织无壁垒进场承接 (TFP 代际跃迁 +24%)\n"
        "微观四账同步追踪：① 公共现金流账   ② 法定债权账 (L_t, Π_t)   ③ 有限追索质押执行账 (受 W_cap 硬约束)   ④ 核销与竞争扭曲损益账",
        fc='#F8FAFC', ec='#4A5568', lw=1.2, fontsize=8.8)

    arrow(2.4, 4.05, 2.9, 4.05, "触发")
    arrow(4.1, 3.55, 4.1, 2.80, "未达标/淘汰", lx=0.48, color='#718096')
    arrow(5.3, 4.05, 5.85, 4.05, "达标")
    arrow(8.0, 4.05, 8.4, 4.05, "合规")
    arrow(6.92, 3.55, 6.92, 2.80, "异常截停/未恢复", lx=0.62, color='#C53030')
    arrow(8.0, 2.45, 8.4, 3.85, "重组成功", lx=-0.15, ly=0.35, color='#2B6CB0')
    arrow(8.0, 2.25, 8.4, 2.25, "死期届满", ly=-0.18, color='#C53030')
    arrow(4.1, 1.85, 4.1, 1.30, "要素释放", lx=0.42, color='#4A5568')
    arrow(9.3, 1.85, 9.3, 1.30, "强制出清", lx=0.42, color='#4A5568')

    plt.tight_layout()
    path = os.path.join(FIG_DIR, "fig1_architecture.png")
    plt.savefig(path, bbox_inches='tight')
    plt.close()
    return path


def draw_fig2_trajectories(ts_data):
    """图 2：50期宏观海啸冲击下的公共资金池演化与全要素生产率（TFP）新陈代谢对比轨迹"""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 4.4))
    t_axis = np.arange(1, 51)

    styles = {
        'A': ('#718096', '--', 1.6, 'A组: 传统破产清算'),
        'B': ('#D95F02', ':', 1.8, 'B组: 常规固定软救助'),
        'C': ('#E7298A', '-.', 1.6, 'C组: 仅累计倍率稀释'),
        'D': ('#7570B3', '-', 1.9, 'D组: 原版一阶防套利(无死期/无隔离)'),
        'E': ('#1B365D', '-', 2.5, 'E组: 本文V6二阶闭环机制'),
    }

    for ax in (ax1, ax2):
        ax.axvspan(12, 15, color='#FED7D7', alpha=0.45, label='宏观技术海啸冲击窗' if ax == ax1 else None)
        ax.axvspan(30, 33, color='#FED7D7', alpha=0.45)
        ax.grid(True, linestyle=':', alpha=0.5)

    for g in ['A', 'B', 'C', 'D', 'E']:
        c, ls, lw, lbl = styles[g]
        pool_arr = np.array(ts_data[g]['ts_pool']) * 100.0
        tfp_arr = np.array(ts_data[g]['ts_tfp'])

        p_mean, p_std = np.mean(pool_arr, axis=0), np.std(pool_arr, axis=0)
        ax1.plot(t_axis, p_mean, color=c, linestyle=ls, linewidth=lw, label=lbl)
        if g in ['B', 'D', 'E']:
            ax1.fill_between(t_axis, p_mean - p_std, p_mean + p_std, color=c, alpha=0.12)

        t_mean, t_std = np.mean(tfp_arr, axis=0), np.std(tfp_arr, axis=0)
        ax2.plot(t_axis, t_mean, color=c, linestyle=ls, linewidth=lw, label=lbl)
        if g in ['A', 'D', 'E']:
            ax2.fill_between(t_axis, t_mean - t_std, t_mean + t_std, color=c, alpha=0.12)

    ax1.axhline(0, color='black', linewidth=0.8)
    ax1.set_title("(a) 公共恢复基金硬预算池动态留存率 (%)", fontsize=11, fontweight='bold', pad=10)
    ax1.set_xlabel("仿真时间步 (t)", fontsize=10)
    ax1.set_ylabel("资金池余额 / 初始本金 (%)", fontsize=10)
    ax1.legend(loc='upper left', fontsize=8.2, frameon=True, facecolor='white', framealpha=0.9)

    ax2.set_ylim(0.97, 1.34)
    ax2.set_title("(b) 经济体全要素生产率 (TFP) 新陈代谢演进轨迹", fontsize=11, fontweight='bold', pad=10)
    ax2.set_xlabel("仿真时间步 (t)", fontsize=10)
    ax2.set_ylabel("平均全要素生产率指数 (基期=1.00)", fontsize=10)
    ax2.annotate("D组慢性脑死亡:\n旧巨头占坑压制新物种", xy=(44, np.mean(ts_data['D']['ts_tfp'], axis=0)[43]),
                 xytext=(23, 0.985), fontsize=8.3, color='#5A4FCF',
                 bbox=dict(boxstyle='round,pad=0.18', facecolor='white', edgecolor='none', alpha=0.85),
                 arrowprops=dict(arrowstyle='->', color='#5A4FCF', lw=1.1))
    ax2.annotate("E组减震+出清双优", xy=(46, np.mean(ts_data['E']['ts_tfp'], axis=0)[45]),
                 xytext=(19, 1.245), fontsize=8.8, fontweight='bold', color='#1B365D',
                 bbox=dict(boxstyle='round,pad=0.18', facecolor='white', edgecolor='none', alpha=0.85),
                 arrowprops=dict(arrowstyle='->', color='#1B365D', lw=1.2))

    plt.tight_layout()
    path = os.path.join(FIG_DIR, "fig2_trajectories.png")
    plt.savefig(path, bbox_inches='tight')
    plt.close()
    return path


def draw_fig3_hypotheses(seeds):
    """图 3：三大核心理论假设（H1 司法延迟、H2 过度惩罚与安全港、H3 资产剥离倒U型曲线）敏感性压测"""
    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(13.2, 4.1))

    # --- (a) H1: 司法追索延迟 audit_delay 敏感性 ---
    delays = [0, 1, 2, 3, 4, 5, 6, 7]
    netrec_D, netrec_E = [], []
    honest_D, honest_E = [], []
    for d_lag in delays:
        rD, rE, hD, hE = [], [], [], []
        for s in seeds[:10]:
            ia, sp, wr, sh, ob = generate_scenario(s)
            outD = SwingSimV6Engine(ia, sp, wr, sh, ob, group='D', audit_delay=d_lag, seed=s).run()
            outE = SwingSimV6Engine(ia, sp, wr, sh, ob, group='E', audit_delay=d_lag, seed=s).run()
            rD.append(outD['NetRecov'] * 100)
            rE.append(outE['NetRecov'] * 100)
            hD.append(outD['HonestRate'] * 100)
            hE.append(outE['HonestRate'] * 100)
        netrec_D.append(np.mean(rD))
        netrec_E.append(np.mean(rE))
        honest_D.append(np.mean(hD))
        honest_E.append(np.mean(hE))

    ax1.plot(delays, netrec_E, 'o-', color='#1B365D', lw=2.2, markersize=5, label='E组(V6分段质押): 净回收率')
    ax1.plot(delays, netrec_D, 's--', color='#7570B3', lw=1.8, markersize=5, label='D组(原版事后追索): 净回收率')
    ax1.plot(delays, honest_D, '^:', color='#C53030', lw=1.6, markersize=5, label='D组: 受助诚实率 (%)')
    ax1.axhline(0, color='gray', lw=0.8)
    ax1.set_title("(a) H1 检验：司法执行延迟敏感性", fontsize=10.5, fontweight='bold')
    ax1.set_xlabel("司法审计与追偿延迟步数 (Δt)", fontsize=9.5)
    ax1.set_ylabel("比率 (%)", fontsize=9.5)
    ax1.grid(True, linestyle=':', alpha=0.5)
    ax1.legend(fontsize=7.8, loc='best')

    # --- (b) H2: 稀释惩罚系数 beta_g 与安全港摩擦挤出效应 ---
    betas = np.linspace(0.05, 0.75, 9)
    rej_safe, rej_nosafe = [], []
    cost_safe, cost_nosafe = [], []
    for bg in betas:
        rs, rns, cs, cns = [], [], [], []
        for s in seeds[:10]:
            ia, sp, wr, sh, ob = generate_scenario(s)
            o_safe = SwingSimV6Engine(ia, sp, wr, sh, ob, group='E', beta_g=bg, seed=s).run()
            o_nosafe = SwingSimV6Engine(ia, sp, wr, sh, ob, group='E', ablation='no_safeharbor', beta_g=bg, seed=s).run()
            rs.append(o_safe['RejectRate'] * 100)
            rns.append(o_nosafe['RejectRate'] * 100)
            cs.append(o_safe['TotalSocCost'] * 100)
            cns.append(o_nosafe['TotalSocCost'] * 100)
        rej_safe.append(np.mean(rs))
        rej_nosafe.append(np.mean(rns))
        cost_safe.append(np.mean(cs))
        cost_nosafe.append(np.mean(cns))

    ax2.plot(betas, rej_safe, 'o-', color='#1B365D', lw=2.2, markersize=5, label='E组(含安全港): 拒救率')
    ax2.plot(betas, rej_nosafe, 's--', color='#C53030', lw=1.8, markersize=5, label='无安全港(官僚高摩擦): 拒救率')
    ax2.plot(betas, cost_safe, 'd-', color='#2C7A7B', lw=1.6, markersize=4.5, label='E组: 全社会综合损失率')
    ax2.axvspan(0.18, 0.35, color='#E6FFFA', alpha=0.7, label='最优稀释定价区间')
    ax2.set_title("(b) H2 检验：稀释强度与摩擦挤出阈值", fontsize=10.5, fontweight='bold')
    ax2.set_xlabel("公共支持规模稀释系数 (β_g)", fontsize=9.5)
    ax2.set_ylabel("比率 (%)", fontsize=9.5)
    ax2.grid(True, linestyle=':', alpha=0.5)
    ax2.legend(fontsize=7.8, loc='upper left')

    # --- (c) H3: 资产剥离强度倒 U 型保留率曲线 ---
    d_grid = np.linspace(0.05, 0.98, 40)
    q_normal = np.clip(0.40 + 1.30 * d_grid - 1.15 * (d_grid ** 2) - 0.42 * 0.05, 0.10, 0.82) * 100
    q_tsunami = np.clip(0.40 + 1.30 * d_grid - 1.15 * (d_grid ** 2) - 0.42 * 0.28, 0.10, 0.82) * 100
    opt_d = 1.30 / (2 * 1.15)

    ax3.plot(d_grid, q_normal, '-', color='#1B365D', lw=2.3, label='常态周期保留率 q_transfer (拥挤度5%)')
    ax3.plot(d_grid, q_tsunami, '--', color='#C53030', lw=2.0, label='宏观海啸期保留率 q_transfer (拥挤度28%)')
    ax3.axvline(opt_d, color='#2C7A7B', linestyle=':', lw=1.5, label=f'理论最优剥离强度 d* = {opt_d:.2f}')
    ax3.set_title("(c) H3 检验：剥离强度与内生拥挤折价", fontsize=10.5, fontweight='bold')
    ax3.set_xlabel("重组业务剥离与接管强度 (d)", fontsize=9.5)
    ax3.set_ylabel("生产性协作资产保留率 (%)", fontsize=9.5)
    ax3.grid(True, linestyle=':', alpha=0.5)
    ax3.legend(fontsize=7.8, loc='lower center')

    plt.tight_layout()
    path = os.path.join(FIG_DIR, "fig3_hypotheses.png")
    plt.savefig(path, bbox_inches='tight')
    plt.close()
    return path, {
        'H1_delay0_D': netrec_D[0], 'H1_delay7_D': netrec_D[-1],
        'H1_delay0_E': netrec_E[0], 'H1_delay7_E': netrec_E[-1],
        'H3_opt_d': round(float(opt_d), 3),
    }


def draw_fig4_ablation(ablation_summary):
    """图 4：V6 核心模块单因子消融（Ablation）对全社会综合损失与长期生产率的边际贡献对比"""
    labels = [
        'E0: 完整V6二阶闭环',
        'E1: 撤除私人DIP领投',
        'E2: 撤除分段拨付与动态质押',
        'E3: 撤除官员程序安全港',
        'E4: 撤除竞争禁令与物权隔离',
        'E5: 撤除一生一次死期与管办隔离',
    ]
    keys = ['E0', 'E1', 'E2', 'E3', 'E4', 'E5']
    soc_means = [ablation_summary[k]['TotalSocCost'][0] * 100 for k in keys]
    soc_stds = [ablation_summary[k]['TotalSocCost'][1] * 100 for k in keys]
    tfp_means = [ablation_summary[k]['ProdIndex'][0] for k in keys]
    tfp_stds = [ablation_summary[k]['ProdIndex'][1] for k in keys]

    y = np.arange(len(labels))[::-1]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 3.9), sharey=True)

    colors1 = ['#1B365D' if i == 0 else '#4A777A' for i in range(len(keys))]
    colors2 = ['#1B365D' if i == 0 else ('#C53030' if i == 5 else '#5B7C99') for i in range(len(keys))]

    ax1.barh(y, soc_means, xerr=soc_stds, height=0.56, color=colors1, edgecolor='#102038', capsize=3, alpha=0.9)
    ax1.set_yticks(y)
    ax1.set_yticklabels(labels, fontsize=9.5)
    ax1.set_xlabel("全社会综合损失率 SocCost (%) [越低越优]", fontsize=9.5)
    ax1.set_title("(a) 各模块消融对短期社会总损失的影响", fontsize=10.5, fontweight='bold')
    ax1.grid(True, axis='x', linestyle=':', alpha=0.5)
    for yi, v in zip(y, soc_means):
        ax1.text(v + 0.6, yi, f"{v:.1f}%", va='center', fontsize=8.5)
    ax1.set_xlim(0, max(soc_means) + 5.5)

    ax2.barh(y, tfp_means, xerr=tfp_stds, height=0.56, color=colors2, edgecolor='#102038', capsize=3, alpha=0.9)
    ax2.axvline(tfp_means[0], color='#1B365D', linestyle='--', lw=1.1)
    ax2.set_xlabel("第50期全要素生产率指数 TFP_Idx [越高越优]", fontsize=9.5)
    ax2.set_title("(b) 各模块消融对长期新陈代谢生产率的影响", fontsize=10.5, fontweight='bold')
    ax2.grid(True, axis='x', linestyle=':', alpha=0.5)
    for yi, v in zip(y, tfp_means):
        ax2.text(v + 0.012, yi, f"{v:.3f}", va='center', fontsize=8.5)
    ax2.set_xlim(1.0, max(tfp_means) + 0.12)

    plt.tight_layout()
    path = os.path.join(FIG_DIR, "fig4_ablation.png")
    plt.savefig(path, bbox_inches='tight')
    plt.close()
    return path


def main():
    seeds = [42 + 17 * k for k in range(20)]  # 20组独立配对随机种子
    groups = ['A', 'B', 'C', 'D', 'E']
    metrics = [
        'SupRecov', 'NetRecov', 'HonestRate', 'RejectRate', 'ExhaustRate',
        'StakeLoss', 'DistortLoss', 'TotalSocCost', 'ProdIndex', 'PoolEnd'
    ]

    main_raw = {g: {m: [] for m in metrics} for g in groups}
    ts_raw = {g: {'ts_pool': [], 'ts_tfp': []} for g in groups}

    for s in seeds:
        ia, sp, wr, sh, ob = generate_scenario(s)
        for g in groups:
            out = SwingSimV6Engine(ia, sp, wr, sh, ob, group=g, seed=s).run()
            for m in metrics:
                main_raw[g][m].append(out[m])
            ts_raw[g]['ts_pool'].append(out['ts_pool'])
            ts_raw[g]['ts_tfp'].append(out['ts_tfp'])

    main_summary = {
        g: {m: [float(np.mean(main_raw[g][m])), float(np.std(main_raw[g][m]))] for m in metrics}
        for g in groups
    }

    # 单因子消融实验
    ablations = {
        'E0': None,
        'E1': 'no_dip',
        'E2': 'no_tranche_escrow',
        'E3': 'no_safeharbor',
        'E4': 'no_restraint_carveout',
        'E5': 'no_sunset_firewall',
    }
    abl_raw = {k: {m: [] for m in metrics} for k in ablations}
    for s in seeds:
        ia, sp, wr, sh, ob = generate_scenario(s)
        for k, ab_flag in ablations.items():
            out = SwingSimV6Engine(ia, sp, wr, sh, ob, group='E', ablation=ab_flag, seed=s).run()
            for m in metrics:
                abl_raw[k][m].append(out[m])

    ablation_summary = {
        k: {m: [float(np.mean(abl_raw[k][m])), float(np.std(abl_raw[k][m]))] for m in metrics}
        for k in ablations
    }

    f1 = draw_fig1_architecture()
    f2 = draw_fig2_trajectories(ts_raw)
    f3, h_stats = draw_fig3_hypotheses(seeds)
    f4 = draw_fig4_ablation(ablation_summary)

    payload = {
        'n_seeds': len(seeds),
        'n_firms': 600,
        'n_steps': 50,
        'main_summary': main_summary,
        'ablation_summary': ablation_summary,
        'hypothesis_stats': h_stats,
        'figures': {'fig1': f1, 'fig2': f2, 'fig3': f3, 'fig4': f4},
    }
    json_path = os.path.join(OUT_DIR, "experiment_results.json")
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    print("Saved JSON:", json_path)
    print("\n--- MAIN BENCHMARK (20 Seeds Mean ± Std) ---")
    for g in groups:
        sc = main_summary[g]['TotalSocCost']
        tfp = main_summary[g]['ProdIndex']
        nr = main_summary[g]['NetRecov']
        hr = main_summary[g]['HonestRate']
        print(f"{g}: SocCost={sc[0]*100:.1f}% (±{sc[1]*100:.1f}%), TFP={tfp[0]:.3f} (±{tfp[1]:.3f}), NetRec={nr[0]*100:+.1f}%, Honest={hr[0]*100:.1f}%")

    print("\n--- ABLATION STUDY (20 Seeds Mean ± Std) ---")
    for k in ablations:
        sc = ablation_summary[k]['TotalSocCost']
        tfp = ablation_summary[k]['ProdIndex']
        hr = ablation_summary[k]['HonestRate']
        rj = ablation_summary[k]['RejectRate']
        print(f"{k}: SocCost={sc[0]*100:.1f}% (±{sc[1]*100:.1f}%), TFP={tfp[0]:.3f} (±{tfp[1]:.3f}), Honest={hr[0]*100:.1f}%, Reject={rj[0]*100:.1f}%")


if __name__ == '__main__':
    main()
