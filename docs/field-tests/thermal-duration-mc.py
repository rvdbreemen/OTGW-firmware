# TASK-3729: Monte Carlo of the daily energy-signature fit; produces the duration table in thermal-characterisation-protocol.md section 6.
# Run: python docs/field-tests/thermal-duration-mc.py (numpy, fixed seed 1).
import numpy as np
rng=np.random.default_rng(1)
H=0.150  # kW/K
def run(days, sd_dt, gain_sd, n=4000):
    w=[]
    for _ in range(n):
        dt=np.clip(rng.normal(13,sd_dt,days),3,30)
        G=np.clip(rng.normal(8,gain_sd,days),0,None)   # kWh/day gains (internal+solar)
        E=24*H*dt-G
        E=E*(1+rng.normal(0,0.05,days))                 # 5 % energy measurement noise
        A=np.column_stack([24*dt,-np.ones(days)])
        h=np.linalg.lstsq(A,E,rcond=None)[0][0]
        w.append(h/H-1)
    w=np.array(w); return np.percentile(np.abs(w),95)*100
print("days  sdDT=4,gainsd=3  sdDT=2,gainsd=3  sdDT=4,gainsd=6")
for d in (7,14,21,28,42):
    print(f"{d:4d}  {run(d,4,3):6.1f}%  {run(d,2,3):12.1f}%  {run(d,4,6):12.1f}%")
