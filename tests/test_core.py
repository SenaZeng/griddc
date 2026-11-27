"""小算例自动测试：在笔记本上调通后再提交集群。运行：pytest -q"""
import numpy as np
import pandapower as pp
import pytest

from griddc import capacity, network, profiles, tasks

CFG = tasks.load_config("configs/rts24_base.yaml")


@pytest.fixture(scope="module")
def bg():
    return network.build_background(CFG)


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
    pp.rundcpp(net)
    ref = np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
    assert np.allclose(np.abs(bg["f0_peak"]), np.abs(ref), atol=1e-4)


def test_sensitivity_matches_pandapower_dc(bg):
    """在母线 5 加 100 MW 负荷，线性预测的潮流应与重新跑直流潮流一致。"""
    bus, dp = 5, 100.0
    hr = capacity.hourly_headroom(bg, bus)
    pred = bg["f0_peak"] + hr["sens"] * dp
    net = network.load_net(CFG)
    k = (net.load.p_mw.sum() + dp) / float(bg["gen_cap_total"])
    net.gen["p_mw"] = net.gen.max_p_mw * k
    net.sgen["p_mw"] = net.sgen.max_p_mw * k
    pp.create_load(net, bus=bus, p_mw=dp)
    pp.rundcpp(net)
    ref = np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
    assert np.allclose(np.abs(pred), np.abs(ref), atol=1e-4)


def test_flexible_lp_on_toy_headroom():
    """玩具算例：裕度平时 100，只有 2 个小时降到 60。"""
    U = np.full(200, 100.0)
    U[50:52] = 60.0
    # 不允许推迟 -> 等于刚性容量
    assert capacity.flexible_capacity(U, eps=0.0, phi=0.3, rho=0.1, deadline_h=24)["p_flex"] == pytest.approx(60.0, abs=1e-4)
    # 允许推迟 30%，但没有补算余量 -> 推迟的任务补不回来，仍等于刚性容量
    assert capacity.flexible_capacity(U, eps=0.05, phi=0.3, rho=0.0, deadline_h=24)["p_flex"] == pytest.approx(60.0, abs=1e-4)
    # 允许推迟 30% 且有补算余量：P*(1-0.3) <= 60 且 P*(1+rho) 在补算时 <= 100
    f = capacity.flexible_capacity(U, eps=0.05, phi=0.3, rho=0.1, deadline_h=24)
    assert f["p_flex"] == pytest.approx(60.0 / 0.7, abs=1e-3)
    assert np.all(f["profile"] <= U + 1e-6)
    assert f["c"].sum() == pytest.approx(f["r"].sum(), abs=1e-5)  # 推迟的都补回来了


def test_flex_not_below_rigid(bg):
    for bus in (2, 5, 13):
        hr = capacity.hourly_headroom(bg, bus)
        rigid = capacity.rigid_capacity(hr, bg)["p_rigid"]
        flex = capacity.flexible_capacity(hr["U"], 0.005, 0.3, 0.1, 24)["p_flex"]
        assert flex >= rigid - 1e-4
