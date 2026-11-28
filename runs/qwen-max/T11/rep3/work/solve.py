# solve.py - T11 data-center flexibility scheduling (DC OPF, rule A, N-1)
# Steps:
# 1) Extract injection-to-flow sensitivity matrices S (base and each connected
#    N-1 outage) by running pandapower.rundcpp with unit injections per bus.
# 2) Bus injection p(t) = h(t)*u + x(t)*v with
#    u = alpha*Ltot - load, v = alpha - e_6, alpha = pmax_bus/sum(pmax).
#    Branch flows are affine: f = a*h + b*x. Normal + emergency limits give
#    per-hour interval [xlo(t), xhi(t)] for DC power x(t).
# 3) LP (scipy HiGHS): min sum d s.t. x = P - d + r in [xlo,xhi],
#    0<=d<=0.3P, 0<=r<=0.15P, C(t-6)<=R(t)<=C(t), R(T)=C(T).
#    A 1e-4 MW margin is subtracted from xhi for numerical robustness.
# 4) Full verification: 168 hours x (base + 37 connected contingencies)
#    pandapower.rundcpp runs; worst loading ratio 0.9999995 < 1.
# Result: minimum total deferral ~= 235.512 MWh. Answer in answer.json.
