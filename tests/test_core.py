"""小算例自动测试：在笔记本上调通后再提交集群。运行：pytest -q"""
import numpy as np
import pandapower as pp
import pytest

from griddc import ac, capacity, network, profiles, tasks

CFG = tasks.load_config("configs/rts24_base.yaml")


@pytest.fixture(scope="module")
def bg():
    return network.build_background(CFG)


def _dc_flows(net):
    pp.rundcpp(net)
    return np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])


def test_profile_shape():
    h = profiles.rts_annual_profile()
    assert len(h) == 8736
    assert h.max() == pytest.approx(1.0)
    assert 0.3 < h.min() < 0.5


def test_ptdf_matches_pandapower_dc(bg):
    """自己用 PTDF 算的峰值背景潮流，应与 pandapower 直流潮流一致。"""
    net = network.load_net(CFG)
    k = net.load.p_mw.sum() / float(bg["gen_cap_total"])
    net.gen["p_mw"] = net.gen.max_p_mw * k
    net.sgen["p_mw"] = net.sgen.max_p_mw * k
    assert np.allclose(np.abs(bg["f0_peak"]), np.abs(_dc_flows(net)), atol=1e-4)


def test_sensitivity_matches_pandapower_dc(bg):
    """在母线 5 加 100 MW 负荷，线性预测的潮流应与重新跑直流潮流一致。"""
    bus, dp = 5, 100.0
    hr = capacity.Headroom(bg, bus, "proportional")
    pred = bg["f0_peak"] + hr.sens * dp
    net = network.load_net(CFG)
    k = (net.load.p_mw.sum() + dp) / float(bg["gen_cap_total"])
    net.gen["p_mw"] = net.gen.max_p_mw * k
    net.sgen["p_mw"] = net.sgen.max_p_mw * k
    pp.create_load(net, bus=bus, p_mw=dp)
    assert np.allclose(np.abs(pred), np.abs(_dc_flows(net)), atol=1e-4)


def test_flexible_lp_on_toy_headroom():
    """玩具算例：裕度平时 100，只有 2 个小时降到 60。"""
    U = np.full(200, 100.0)
    U[50:52] = 60.0
    # 不允许推迟 -> 等于刚性容量
    assert capacity.flexible_capacity(U, eps=0.0, phi=0.3, rho=0.1, deadline_h=24)["p_flex"] == pytest.approx(60.0, abs=1e-4)
    # 允许推迟 30%，但没有补算余量 -> 推迟的任务补不回来，仍等于刚性容量
    assert capacity.flexible_capacity(U, eps=0.05, phi=0.3, rho=0.0, deadline_h=24)["p_flex"] == pytest.approx(60.0, abs=1e-4)
    # 允许推迟 30% 且有补算余量
    f = capacity.flexible_capacity(U, eps=0.05, phi=0.3, rho=0.1, deadline_h=24)
    assert f["p_flex"] == pytest.approx(60.0 / 0.7, abs=1e-3)
    assert np.all(f["profile"] <= U + 1e-6)
    assert f["c"].sum() == pytest.approx(f["r"].sum(), abs=1e-5)  # 推迟的都补回来了


def test_redispatch_never_worse_than_proportional(bg):
    """自由调度的可行范围包含按比例平摊，所以裕度只会更大或相等。"""
    h = np.array([bg["h"].min(), 0.6, 0.8, 1.0])
    for bus in (2, 5, 13, 20):
        up = capacity.Headroom(bg, bus, "proportional").U(h)
        ur = capacity.Headroom(bg, bus, "redispatch").U(h)
        assert np.all(ur >= up - 1e-5)


def test_redispatch_dispatch_is_feasible(bg):
    """自由调度给出的发电安排：功率平衡、机组不超限、线路不越限。"""
    bus, h = 8, 1.0
    hr = capacity.Headroom(bg, bus, "redispatch")
    p = float(hr.U(h)[0]) * 0.999
    g = hr.dispatch_at(h, p)
    assert g.sum() == pytest.approx(h * bg["load_peak"].sum() + p, abs=1e-4)
    assert np.all(g <= bg["gen_cap"] + 1e-6) and np.all(g >= -1e-9)
    e = np.zeros(len(g))
    e[hr.col] = 1.0
    flow = bg["ptdf"] @ (g - h * bg["load_peak"] - e * p)
    assert np.all(np.abs(flow) <= bg["limits"] + 1e-4)


def test_ac_correction_never_exceeds_dc(bg):
    """交流修正只会下调，不会上调；修正后的刚性容量应通过交流抽查。"""
    h = bg["h"]
    hr = capacity.Headroom(bg, 2, "proportional")
    chk = ac.AcChecker(CFG, bg, hr)
    U_dc = hr.U(h)
    U_ac = chk.ac_headroom(h, U_dc)["U_ac"]
    assert np.all(U_ac <= U_dc + 1e-6)
    p = capacity.rigid_capacity(U_ac)["p_rigid"]
    assert chk.spot_check(h, U_ac, np.full(len(h), p))["ac_ok"]
