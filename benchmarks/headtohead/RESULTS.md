# Head-to-head results (SYNTHETIC, generated from results/*.json)

Rows: 225 of 225.

## 1. Verdicts per system and class (validator first)

| class | system | rows | valid plan | invalid plan | no plan | killed/-9 |
|---|---|---|---|---|---|---|
| S | A | 30 | 30 | 0 | 0 | 0 |
| S | A-w1 | 30 | 30 | 0 | 0 | 0 |
| S | B1 | 30 | 30 | 0 | 0 | 0 |
| S | B1s | 30 | 30 | 0 | 0 | 0 |
| S | B2 | 30 | 30 | 0 | 0 | 0 |
| M | A | 10 | 10 | 0 | 0 | 0 |
| M | A-w1 | 10 | 10 | 0 | 0 | 0 |
| M | B1 | 10 | 10 | 0 | 0 | 0 |
| M | B1s | 10 | 10 | 0 | 0 | 0 |
| M | B2 | 10 | 10 | 0 | 0 | 0 |
| L | A | 5 | 5 | 0 | 0 | 0 |
| L | A-w1 | 5 | 5 | 0 | 0 | 0 |
| L | B1 | 5 | 0 | 0 | 0 | 5 |
| L | B1s | 5 | 2 | 0 | 0 | 3 |
| L | B2 | 5 | 3 | 0 | 0 | 2 |

## 2. Paired win/tie/loss of A (product default) vs each baseline, per class
Tie: relative proxy_cost difference <= 1e-4. Invalid or no plan loses to a valid plan; two non-plans tie. Lower proxy_cost wins. NOTE: A reserves a 15% changeover allowance that baselines do not (Amendment 4c), which favours the baselines.

| class | A vs | pairs | A wins | ties | A losses |
|---|---|---|---|---|---|
| S | A-w1 | 30 | 0 | 30 | 0 |
| S | B1 | 30 | 0 | 0 | 30 |
| S | B1s | 30 | 0 | 0 | 30 |
| S | B2 | 30 | 0 | 0 | 30 |
| M | A-w1 | 10 | 0 | 10 | 0 |
| M | B1 | 10 | 7 | 0 | 3 |
| M | B1s | 10 | 8 | 0 | 2 |
| M | B2 | 10 | 6 | 0 | 4 |
| L | A-w1 | 5 | 0 | 5 | 0 |
| L | B1 | 5 | 5 | 0 | 0 |
| L | B1s | 5 | 5 | 0 | 0 |
| L | B2 | 5 | 5 | 0 | 0 |

## 3. Per-instance table (class, seed, rep, system: category, proxy_cost, wall_s, peak_rss_mb)

- L-301 r1 A: valid plan; cost=4667.037; wall=116.6; rss=233.171875; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- L-301 r1 A-w1: valid plan; cost=4667.037; wall=129.0; rss=217.859375; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- L-301 r1 B1: killed (harness hard kill); cost=None; wall=338.4; rss=None; status=killed
- L-301 r1 B1s: valid plan; cost=1587063497.923; wall=300.6; rss=1726.359375; status=scipy status=1: Time limit reached. (HiGHS Status 13: Time limit reach
- L-301 r1 B2: valid plan; cost=360883092.3; wall=319.6; rss=1798.59765625; status=FEASIBLE
- L-302 r1 A: valid plan; cost=4245.123; wall=244.7; rss=348.578125; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- L-302 r1 A-w1: valid plan; cost=4245.123; wall=243.2; rss=338.6015625; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- L-302 r1 B1: exit -9, no row (killed on this machine at 1982 MB, cause not established unless matched to dmesg); cost=None; wall=86.1; rss=None; status=process exit -9 with no row (see log)
- L-302 r1 B1s: exit -9, no row (killed on this machine at 1982 MB, cause not established unless matched to dmesg); cost=None; wall=243.8; rss=None; status=process exit -9 with no row (see log)
- L-302 r1 B2: exit -9, no row (killed on this machine at 1982 MB, cause not established unless matched to dmesg); cost=None; wall=89.7; rss=None; status=process exit -9 with no row (see log)
- L-303 r1 A: valid plan; cost=4437.221; wall=148.2; rss=247.09375; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- L-303 r1 A-w1: valid plan; cost=4437.221; wall=147.2; rss=232.5625; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- L-303 r1 B1: exit -9, no row (killed on this machine at 1982 MB, cause not established unless matched to dmesg); cost=None; wall=61.1; rss=None; status=process exit -9 with no row (see log)
- L-303 r1 B1s: valid plan; cost=1651580423.373; wall=300.5; rss=1782.48046875; status=scipy status=1: Time limit reached. (HiGHS Status 13: Time limit reach
- L-303 r1 B2: valid plan; cost=1365930699.772; wall=301.4; rss=1795.1484375; status=FEASIBLE
- L-304 r1 A: valid plan; cost=4068.08; wall=114.0; rss=278.25; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- L-304 r1 A-w1: valid plan; cost=4068.08; wall=119.0; rss=253.5859375; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- L-304 r1 B1: exit -9, no row (killed on this machine at 1982 MB, cause not established unless matched to dmesg); cost=None; wall=63.2; rss=None; status=process exit -9 with no row (see log)
- L-304 r1 B1s: exit -9, no row (killed on this machine at 1982 MB, cause not established unless matched to dmesg); cost=None; wall=174.7; rss=None; status=process exit -9 with no row (see log)
- L-304 r1 B2: valid plan; cost=98202811.003; wall=299.4; rss=1792.921875; status=FEASIBLE
- L-305 r1 A: valid plan; cost=4401.501; wall=119.1; rss=234.74609375; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- L-305 r1 A-w1: valid plan; cost=4401.501; wall=119.3; rss=226.6875; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- L-305 r1 B1: exit -9, no row (killed on this machine at 1982 MB, cause not established unless matched to dmesg); cost=None; wall=272.2; rss=None; status=process exit -9 with no row (see log)
- L-305 r1 B1s: exit -9, no row (killed on this machine at 1982 MB, cause not established unless matched to dmesg); cost=None; wall=254.7; rss=None; status=process exit -9 with no row (see log)
- L-305 r1 B2: exit -9, no row (killed on this machine at 1982 MB, cause not established unless matched to dmesg); cost=None; wall=303.0; rss=None; status=process exit -9 with no row (see log)
- M-201 r1 A: valid plan; cost=2154.011; wall=4.4; rss=168.10546875; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- M-201 r1 A-w1: valid plan; cost=2154.011; wall=4.4; rss=162.53515625; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- M-201 r1 B1: valid plan; cost=107498391.917; wall=120.2; rss=670.3984375; status=Time limit reached
- M-201 r1 B1s: valid plan; cost=97344401.206; wall=120.1; rss=632.94921875; status=scipy status=1: Time limit reached. (HiGHS Status 13: Time limit reach
- M-201 r1 B2: valid plan; cost=3339.977; wall=120.0; rss=464.34765625; status=FEASIBLE
- M-202 r1 A: valid plan; cost=2192.085; wall=10.1; rss=170.3203125; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- M-202 r1 A-w1: valid plan; cost=2192.085; wall=10.4; rss=161.4453125; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- M-202 r1 B1: valid plan; cost=58665529.718; wall=120.1; rss=643.609375; status=Time limit reached
- M-202 r1 B1s: valid plan; cost=32291386.16; wall=120.2; rss=624.40625; status=scipy status=1: Time limit reached. (HiGHS Status 13: Time limit reach
- M-202 r1 B2: valid plan; cost=2934.524; wall=120.0; rss=581.63671875; status=FEASIBLE
- M-203 r1 A: valid plan; cost=29466145.913; wall=6.1; rss=166.75; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- M-203 r1 A-w1: valid plan; cost=29466145.913; wall=6.1; rss=160.59765625; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- M-203 r1 B1: valid plan; cost=2205.429; wall=120.1; rss=512.73828125; status=Time limit reached
- M-203 r1 B1s: valid plan; cost=1907.384; wall=120.1; rss=523.05078125; status=scipy status=1: Time limit reached. (HiGHS Status 13: Time limit reach
- M-203 r1 B2: valid plan; cost=2025.983; wall=120.0; rss=413.640625; status=FEASIBLE
- M-204 r1 A: valid plan; cost=2261.935; wall=10.2; rss=168.75390625; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- M-204 r1 A-w1: valid plan; cost=2261.935; wall=10.4; rss=163.51953125; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- M-204 r1 B1: valid plan; cost=159851273.131; wall=120.1; rss=660.0546875; status=Time limit reached
- M-204 r1 B1s: valid plan; cost=174843996.92; wall=120.1; rss=698.18359375; status=scipy status=1: Time limit reached. (HiGHS Status 13: Time limit reach
- M-204 r1 B2: valid plan; cost=2966.074; wall=120.0; rss=533.90234375; status=FEASIBLE
- M-205 r1 A: valid plan; cost=2374.434; wall=24.4; rss=191.18359375; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- M-205 r1 A-w1: valid plan; cost=2374.434; wall=24.8; rss=190.3203125; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- M-205 r1 B1: valid plan; cost=104705590.582; wall=120.1; rss=694.8046875; status=Time limit reached
- M-205 r1 B1s: valid plan; cost=167225261.945; wall=120.2; rss=614.90625; status=scipy status=1: Time limit reached. (HiGHS Status 13: Time limit reach
- M-205 r1 B2: valid plan; cost=3535.094; wall=120.0; rss=638.33984375; status=FEASIBLE
- M-206 r1 A: valid plan; cost=29002192.631; wall=6.3; rss=167.59765625; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- M-206 r1 A-w1: valid plan; cost=29002192.631; wall=6.2; rss=160.92578125; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- M-206 r1 B1: valid plan; cost=19429091.782; wall=120.2; rss=722.91796875; status=Time limit reached
- M-206 r1 B1s: valid plan; cost=2279.705; wall=120.1; rss=686.484375; status=scipy status=1: Time limit reached. (HiGHS Status 13: Time limit reach
- M-206 r1 B2: valid plan; cost=2660.878; wall=120.0; rss=541.40625; status=FEASIBLE
- M-207 r1 A: valid plan; cost=30580205.609; wall=9.9; rss=170.50390625; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- M-207 r1 A-w1: valid plan; cost=30580205.609; wall=9.9; rss=164.4296875; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- M-207 r1 B1: valid plan; cost=37428622.873; wall=120.1; rss=746.51953125; status=Time limit reached
- M-207 r1 B1s: valid plan; cost=38374914.221; wall=120.1; rss=704.0546875; status=scipy status=1: Time limit reached. (HiGHS Status 13: Time limit reach
- M-207 r1 B2: valid plan; cost=2325.444; wall=120.0; rss=514.4140625; status=FEASIBLE
- M-208 r1 A: valid plan; cost=2203.899; wall=5.5; rss=166.59765625; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- M-208 r1 A-w1: valid plan; cost=2203.899; wall=5.4; rss=157.94921875; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- M-208 r1 B1: valid plan; cost=11773661.085; wall=120.1; rss=640.13671875; status=Time limit reached
- M-208 r1 B1s: valid plan; cost=193772816.586; wall=120.1; rss=645.421875; status=scipy status=1: Time limit reached. (HiGHS Status 13: Time limit reach
- M-208 r1 B2: valid plan; cost=3058.289; wall=120.0; rss=478.36328125; status=FEASIBLE
- M-209 r1 A: valid plan; cost=2001.151; wall=4.8; rss=166.14453125; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- M-209 r1 A-w1: valid plan; cost=2001.151; wall=4.9; rss=160.33203125; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- M-209 r1 B1: valid plan; cost=1906.684; wall=120.1; rss=566.40234375; status=Time limit reached
- M-209 r1 B1s: valid plan; cost=2013.404; wall=120.2; rss=690.40234375; status=scipy status=1: Time limit reached. (HiGHS Status 13: Time limit reach
- M-209 r1 B2: valid plan; cost=1947.935; wall=120.0; rss=430.05078125; status=FEASIBLE
- M-210 r1 A: valid plan; cost=2177.026; wall=16.6; rss=167.69140625; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- M-210 r1 A-w1: valid plan; cost=2177.026; wall=16.7; rss=163.1640625; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- M-210 r1 B1: valid plan; cost=132186646.432; wall=23.5; rss=447.09375; status=Time limit reached
- M-210 r1 B1s: valid plan; cost=6504047.032; wall=120.1; rss=533.58984375; status=scipy status=1: Time limit reached. (HiGHS Status 13: Time limit reach
- M-210 r1 B2: valid plan; cost=3020.293; wall=120.0; rss=480.61328125; status=FEASIBLE
- S-101 r1 A: valid plan; cost=831.032; wall=0.5; rss=145.38671875; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-101 r2 A: valid plan; cost=831.032; wall=0.5; rss=142.796875; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-101 r3 A: valid plan; cost=831.032; wall=0.5; rss=144.9921875; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-101 r1 A-w1: valid plan; cost=831.032; wall=0.5; rss=143.171875; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-101 r2 A-w1: valid plan; cost=831.032; wall=0.5; rss=144.12890625; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-101 r3 A-w1: valid plan; cost=831.032; wall=0.5; rss=144.30078125; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-101 r1 B1: valid plan; cost=773.57; wall=9.5; rss=158.9609375; status=Optimal
- S-101 r2 B1: valid plan; cost=773.57; wall=9.4; rss=159.296875; status=Optimal
- S-101 r3 B1: valid plan; cost=773.57; wall=9.3; rss=158.8125; status=Optimal
- S-101 r1 B1s: valid plan; cost=773.57; wall=4.7; rss=168.234375; status=scipy status=0: Optimization terminated successfully. (HiGHS Status 7:
- S-101 r2 B1s: valid plan; cost=773.57; wall=4.7; rss=168.59765625; status=scipy status=0: Optimization terminated successfully. (HiGHS Status 7:
- S-101 r3 B1s: valid plan; cost=773.57; wall=4.8; rss=168.7890625; status=scipy status=0: Optimization terminated successfully. (HiGHS Status 7:
- S-101 r1 B2: valid plan; cost=773.57; wall=30.0; rss=172.6796875; status=FEASIBLE
- S-101 r2 B2: valid plan; cost=773.57; wall=30.0; rss=167.45703125; status=FEASIBLE
- S-101 r3 B2: valid plan; cost=773.57; wall=29.4; rss=167.32421875; status=FEASIBLE
- S-102 r1 A: valid plan; cost=770.794; wall=0.5; rss=144.6484375; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-102 r2 A: valid plan; cost=770.794; wall=0.5; rss=144.77734375; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-102 r3 A: valid plan; cost=770.794; wall=0.5; rss=143.94140625; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-102 r1 A-w1: valid plan; cost=770.794; wall=0.5; rss=142.296875; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-102 r2 A-w1: valid plan; cost=770.794; wall=0.5; rss=140.3828125; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-102 r3 A-w1: valid plan; cost=770.794; wall=0.5; rss=142.921875; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-102 r1 B1: valid plan; cost=713.13; wall=6.1; rss=153.07421875; status=Optimal
- S-102 r2 B1: valid plan; cost=713.13; wall=6.3; rss=152.83984375; status=Optimal
- S-102 r3 B1: valid plan; cost=713.13; wall=6.2; rss=153.30078125; status=Optimal
- S-102 r1 B1s: valid plan; cost=713.13; wall=7.0; rss=166.0; status=scipy status=0: Optimization terminated successfully. (HiGHS Status 7:
- S-102 r2 B1s: valid plan; cost=713.13; wall=7.1; rss=165.7265625; status=scipy status=0: Optimization terminated successfully. (HiGHS Status 7:
- S-102 r3 B1s: valid plan; cost=713.13; wall=7.0; rss=166.44140625; status=scipy status=0: Optimization terminated successfully. (HiGHS Status 7:
- S-102 r1 B2: valid plan; cost=713.13; wall=30.0; rss=169.36328125; status=FEASIBLE
- S-102 r2 B2: valid plan; cost=713.13; wall=30.0; rss=175.0234375; status=FEASIBLE
- S-102 r3 B2: valid plan; cost=713.13; wall=30.0; rss=175.0390625; status=FEASIBLE
- S-103 r1 A: valid plan; cost=755.862; wall=0.3; rss=142.796875; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-103 r2 A: valid plan; cost=755.862; wall=0.3; rss=142.07421875; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-103 r3 A: valid plan; cost=755.862; wall=0.3; rss=142.28515625; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-103 r1 A-w1: valid plan; cost=755.862; wall=0.3; rss=143.39453125; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-103 r2 A-w1: valid plan; cost=755.862; wall=0.3; rss=143.859375; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-103 r3 A-w1: valid plan; cost=755.862; wall=0.3; rss=140.4921875; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-103 r1 B1: valid plan; cost=711.13; wall=30.0; rss=173.73828125; status=Time limit reached
- S-103 r2 B1: valid plan; cost=711.13; wall=30.0; rss=173.43359375; status=Time limit reached
- S-103 r3 B1: valid plan; cost=711.13; wall=30.0; rss=173.37109375; status=Time limit reached
- S-103 r1 B1s: valid plan; cost=701.13; wall=28.8; rss=176.03515625; status=scipy status=0: Optimization terminated successfully. (HiGHS Status 7:
- S-103 r2 B1s: valid plan; cost=701.13; wall=29.4; rss=176.203125; status=scipy status=0: Optimization terminated successfully. (HiGHS Status 7:
- S-103 r3 B1s: valid plan; cost=701.13; wall=29.1; rss=176.38671875; status=scipy status=0: Optimization terminated successfully. (HiGHS Status 7:
- S-103 r1 B2: valid plan; cost=701.13; wall=30.0; rss=174.11328125; status=FEASIBLE
- S-103 r2 B2: valid plan; cost=711.13; wall=30.0; rss=162.67578125; status=FEASIBLE
- S-103 r3 B2: valid plan; cost=701.13; wall=30.0; rss=165.37109375; status=FEASIBLE
- S-104 r1 A: valid plan; cost=791.578; wall=0.5; rss=145.6171875; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-104 r2 A: valid plan; cost=791.578; wall=0.5; rss=144.9609375; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-104 r3 A: valid plan; cost=791.578; wall=0.5; rss=144.61328125; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-104 r1 A-w1: valid plan; cost=791.578; wall=0.5; rss=141.0; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-104 r2 A-w1: valid plan; cost=791.578; wall=0.5; rss=143.59375; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-104 r3 A-w1: valid plan; cost=791.578; wall=0.5; rss=144.59765625; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-104 r1 B1: valid plan; cost=725.28; wall=23.0; rss=164.40234375; status=Optimal
- S-104 r2 B1: valid plan; cost=725.28; wall=22.7; rss=166.5546875; status=Optimal
- S-104 r3 B1: valid plan; cost=725.28; wall=22.6; rss=167.37109375; status=Optimal
- S-104 r1 B1s: valid plan; cost=725.28; wall=13.2; rss=170.75; status=scipy status=0: Optimization terminated successfully. (HiGHS Status 7:
- S-104 r2 B1s: valid plan; cost=725.28; wall=13.3; rss=170.765625; status=scipy status=0: Optimization terminated successfully. (HiGHS Status 7:
- S-104 r3 B1s: valid plan; cost=725.28; wall=13.2; rss=171.1171875; status=scipy status=0: Optimization terminated successfully. (HiGHS Status 7:
- S-104 r1 B2: valid plan; cost=725.28; wall=30.0; rss=162.14453125; status=FEASIBLE
- S-104 r2 B2: valid plan; cost=725.28; wall=30.0; rss=162.57421875; status=FEASIBLE
- S-104 r3 B2: valid plan; cost=725.28; wall=30.0; rss=163.0703125; status=FEASIBLE
- S-105 r1 A: valid plan; cost=564.9; wall=0.3; rss=140.9140625; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-105 r2 A: valid plan; cost=564.9; wall=0.3; rss=142.18359375; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-105 r3 A: valid plan; cost=564.9; wall=0.3; rss=140.4453125; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-105 r1 A-w1: valid plan; cost=564.9; wall=0.3; rss=142.56640625; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-105 r2 A-w1: valid plan; cost=564.9; wall=0.3; rss=141.171875; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-105 r3 A-w1: valid plan; cost=564.9; wall=0.3; rss=139.296875; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-105 r1 B1: valid plan; cost=528.12; wall=5.4; rss=141.484375; status=Optimal
- S-105 r2 B1: valid plan; cost=528.12; wall=5.3; rss=141.328125; status=Optimal
- S-105 r3 B1: valid plan; cost=528.12; wall=5.3; rss=142.09765625; status=Optimal
- S-105 r1 B1s: valid plan; cost=528.12; wall=5.4; rss=155.234375; status=scipy status=0: Optimization terminated successfully. (HiGHS Status 7:
- S-105 r2 B1s: valid plan; cost=528.12; wall=5.6; rss=152.9296875; status=scipy status=0: Optimization terminated successfully. (HiGHS Status 7:
- S-105 r3 B1s: valid plan; cost=528.12; wall=5.5; rss=155.8125; status=scipy status=0: Optimization terminated successfully. (HiGHS Status 7:
- S-105 r1 B2: valid plan; cost=528.12; wall=30.0; rss=156.61328125; status=FEASIBLE
- S-105 r2 B2: valid plan; cost=528.12; wall=30.0; rss=153.15234375; status=FEASIBLE
- S-105 r3 B2: valid plan; cost=528.12; wall=30.0; rss=161.125; status=FEASIBLE
- S-106 r1 A: valid plan; cost=13529842.5; wall=0.4; rss=144.6953125; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-106 r2 A: valid plan; cost=13529842.5; wall=0.4; rss=144.13671875; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-106 r3 A: valid plan; cost=13529842.5; wall=0.4; rss=143.95703125; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-106 r1 A-w1: valid plan; cost=13529842.5; wall=0.4; rss=144.53515625; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-106 r2 A-w1: valid plan; cost=13529842.5; wall=0.4; rss=144.75; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-106 r3 A-w1: valid plan; cost=13529842.5; wall=0.4; rss=141.203125; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-106 r1 B1: valid plan; cost=823.37; wall=29.2; rss=168.14453125; status=Optimal
- S-106 r2 B1: valid plan; cost=823.37; wall=29.3; rss=168.00390625; status=Optimal
- S-106 r3 B1: valid plan; cost=823.37; wall=29.6; rss=167.5703125; status=Optimal
- S-106 r1 B1s: valid plan; cost=823.37; wall=17.5; rss=175.3671875; status=scipy status=0: Optimization terminated successfully. (HiGHS Status 7:
- S-106 r2 B1s: valid plan; cost=823.37; wall=17.8; rss=174.02734375; status=scipy status=0: Optimization terminated successfully. (HiGHS Status 7:
- S-106 r3 B1s: valid plan; cost=823.37; wall=18.0; rss=174.984375; status=scipy status=0: Optimization terminated successfully. (HiGHS Status 7:
- S-106 r1 B2: valid plan; cost=823.37; wall=30.0; rss=176.234375; status=FEASIBLE
- S-106 r2 B2: valid plan; cost=823.37; wall=30.0; rss=169.79296875; status=FEASIBLE
- S-106 r3 B2: valid plan; cost=835.63; wall=30.0; rss=167.6953125; status=FEASIBLE
- S-107 r1 A: valid plan; cost=9030709.3; wall=0.4; rss=142.58984375; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-107 r2 A: valid plan; cost=9030709.3; wall=0.4; rss=142.87890625; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-107 r3 A: valid plan; cost=9030709.3; wall=0.5; rss=143.4140625; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-107 r1 A-w1: valid plan; cost=9030709.3; wall=0.4; rss=141.15625; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-107 r2 A-w1: valid plan; cost=9030709.3; wall=0.5; rss=142.35546875; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-107 r3 A-w1: valid plan; cost=9030709.3; wall=0.4; rss=143.15234375; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-107 r1 B1: valid plan; cost=614.76; wall=30.0; rss=165.5078125; status=Time limit reached
- S-107 r2 B1: valid plan; cost=614.76; wall=30.0; rss=166.7421875; status=Time limit reached
- S-107 r3 B1: valid plan; cost=614.76; wall=30.0; rss=165.84765625; status=Time limit reached
- S-107 r1 B1s: valid plan; cost=614.76; wall=28.0; rss=183.78125; status=scipy status=0: Optimization terminated successfully. (HiGHS Status 7:
- S-107 r2 B1s: valid plan; cost=614.76; wall=28.3; rss=180.51171875; status=scipy status=0: Optimization terminated successfully. (HiGHS Status 7:
- S-107 r3 B1s: valid plan; cost=614.76; wall=27.8; rss=183.078125; status=scipy status=0: Optimization terminated successfully. (HiGHS Status 7:
- S-107 r1 B2: valid plan; cost=614.76; wall=30.0; rss=157.26171875; status=FEASIBLE
- S-107 r2 B2: valid plan; cost=614.76; wall=30.0; rss=158.2578125; status=FEASIBLE
- S-107 r3 B2: valid plan; cost=615.18; wall=30.0; rss=156.11328125; status=FEASIBLE
- S-108 r1 A: valid plan; cost=637.112; wall=0.3; rss=140.6484375; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-108 r2 A: valid plan; cost=637.112; wall=0.3; rss=142.59765625; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-108 r3 A: valid plan; cost=637.112; wall=0.3; rss=141.03125; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-108 r1 A-w1: valid plan; cost=637.112; wall=0.3; rss=141.390625; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-108 r2 A-w1: valid plan; cost=637.112; wall=0.2; rss=139.10546875; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-108 r3 A-w1: valid plan; cost=637.112; wall=0.3; rss=141.00390625; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-108 r1 B1: valid plan; cost=596.44; wall=7.5; rss=147.76171875; status=Optimal
- S-108 r2 B1: valid plan; cost=596.44; wall=7.3; rss=147.99609375; status=Optimal
- S-108 r3 B1: valid plan; cost=596.44; wall=7.4; rss=148.16015625; status=Optimal
- S-108 r1 B1s: valid plan; cost=596.44; wall=9.1; rss=162.44140625; status=scipy status=0: Optimization terminated successfully. (HiGHS Status 7:
- S-108 r2 B1s: valid plan; cost=596.44; wall=9.0; rss=162.390625; status=scipy status=0: Optimization terminated successfully. (HiGHS Status 7:
- S-108 r3 B1s: valid plan; cost=596.44; wall=8.9; rss=162.2109375; status=scipy status=0: Optimization terminated successfully. (HiGHS Status 7:
- S-108 r1 B2: valid plan; cost=596.44; wall=30.0; rss=161.15625; status=FEASIBLE
- S-108 r2 B2: valid plan; cost=596.44; wall=30.0; rss=160.8203125; status=FEASIBLE
- S-108 r3 B2: valid plan; cost=596.44; wall=30.0; rss=160.84375; status=FEASIBLE
- S-109 r1 A: valid plan; cost=9193767.218; wall=0.6; rss=142.30859375; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-109 r2 A: valid plan; cost=9193767.218; wall=0.6; rss=144.8203125; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-109 r3 A: valid plan; cost=9193767.218; wall=0.6; rss=142.70703125; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-109 r1 A-w1: valid plan; cost=9193767.218; wall=0.6; rss=141.4140625; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-109 r2 A-w1: valid plan; cost=9193767.218; wall=0.6; rss=143.51953125; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-109 r3 A-w1: valid plan; cost=9193767.218; wall=0.6; rss=141.2421875; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-109 r1 B1: valid plan; cost=677.93; wall=30.0; rss=167.78515625; status=Time limit reached
- S-109 r2 B1: valid plan; cost=677.93; wall=30.0; rss=167.67578125; status=Time limit reached
- S-109 r3 B1: valid plan; cost=677.93; wall=30.0; rss=167.78125; status=Time limit reached
- S-109 r1 B1s: valid plan; cost=679.61; wall=30.0; rss=174.828125; status=scipy status=1: Time limit reached. (HiGHS Status 13: Time limit reach
- S-109 r2 B1s: valid plan; cost=679.61; wall=30.0; rss=175.12890625; status=scipy status=1: Time limit reached. (HiGHS Status 13: Time limit reach
- S-109 r3 B1s: valid plan; cost=679.61; wall=30.1; rss=174.73046875; status=scipy status=1: Time limit reached. (HiGHS Status 13: Time limit reach
- S-109 r1 B2: valid plan; cost=676.76; wall=30.0; rss=160.78125; status=FEASIBLE
- S-109 r2 B2: valid plan; cost=676.76; wall=30.0; rss=159.09765625; status=FEASIBLE
- S-109 r3 B2: valid plan; cost=676.76; wall=30.0; rss=155.25390625; status=FEASIBLE
- S-110 r1 A: valid plan; cost=1159592.292; wall=0.3; rss=144.51171875; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-110 r2 A: valid plan; cost=1159592.292; wall=0.3; rss=143.58984375; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-110 r3 A: valid plan; cost=1159592.292; wall=0.3; rss=144.81640625; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-110 r1 A-w1: valid plan; cost=1159592.292; wall=0.3; rss=143.04296875; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-110 r2 A-w1: valid plan; cost=1159592.292; wall=0.3; rss=143.09765625; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-110 r3 A-w1: valid plan; cost=1159592.292; wall=0.3; rss=143.50390625; status=bucket=Optimization terminated successfully. (HiGHS Status 7: Optimal)
- S-110 r1 B1: valid plan; cost=591.11; wall=1.6; rss=142.4375; status=Optimal
- S-110 r2 B1: valid plan; cost=591.11; wall=1.6; rss=142.04296875; status=Optimal
- S-110 r3 B1: valid plan; cost=591.11; wall=1.6; rss=142.3828125; status=Optimal
- S-110 r1 B1s: valid plan; cost=591.11; wall=2.1; rss=157.078125; status=scipy status=0: Optimization terminated successfully. (HiGHS Status 7:
- S-110 r2 B1s: valid plan; cost=591.11; wall=2.2; rss=156.6640625; status=scipy status=0: Optimization terminated successfully. (HiGHS Status 7:
- S-110 r3 B1s: valid plan; cost=591.11; wall=2.1; rss=157.07421875; status=scipy status=0: Optimization terminated successfully. (HiGHS Status 7:
- S-110 r1 B2: valid plan; cost=591.11; wall=12.3; rss=152.94140625; status=OPTIMAL
- S-110 r2 B2: valid plan; cost=591.11; wall=12.1; rss=156.81640625; status=OPTIMAL
- S-110 r3 B2: valid plan; cost=591.11; wall=10.7; rss=149.91796875; status=OPTIMAL
