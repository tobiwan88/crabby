# Crabby A0 hardware fit and load assessment

**Decision.** Accept 220.5 g for motion studies. The present assembly estimate is about 305 g. Use the wave gait as the first bench candidate. Neither gait is qualified for unattended operation.

The separate [full-body fixture](../track-a-cad/BUILD.md) supports a static ballast test before powered hardware is available. The mass of a print job includes supports and is not the final operating mass.

## Purchased parts and assumptions

* [AFRC D1708MG](https://www.hk-afrc.com/products/afrc-d1708mg-metal-gear-43g-micro-digital) lists 0.80 kgf·cm (11.11 oz·in) and 0.080 s/60° at 5 V, with a 4.3 g bare mass. The listing gives no continuous thermal rating, torque/speed curve or verified current profile. The 3.7 V database ranking does not describe this 5 V application.
* The [shaft drawing](https://ueeshop.ly200-cdn.com/u_file/UPAX/UPAX834/2411/photo/92eff524c4.jpg) gives Ø3.8 mm, 28 teeth. No dimensioned horn was established. The 22 gold hubs reserve Ø6.4 mm, with 0.15 mm radial spline clearance. Knee hubs have a shortened flange and a narrow extension through the blade. These are geometric limits for an adapter study. Teeth, holes, screw seats, engagement, load transfer, retaining hardware and the actual arm sweep require a vendor horn sample. The nominal back pins need real adapters. Pedestals, rails, hangers and posts show support locations and require fastening details.
* AFRC specifies a 150 mm lead, brown ground, red positive, orange signal. The JR option maps to J1 left and J2 right on 2.54 mm rows, ground outboard. Confirm crimp polarity, pin fit and signal thresholds. The plug box (7.5 × 2.45 × 14 mm), Ø1.7 mm bundle, case exit, 1.5 g lead and 0.45 g horn with screw are estimates. Weigh one complete unit. Each additional gram per drive raises total mass by 22 g.
* [Gens ace Adventure GEA4502S60XT3](https://gensace.de/collections/2s-lipo-xt30/products/gea4502s60xt3) is the packaging reference. The vendor gives 2S, 7.4 V nominal, 450 mAh (3.33 Wh), 60C, about 43 × 23 × 13 mm and 28 g, XT30 discharge and G-Tech-3P charge plug. The discharge rating does not qualify charging or protection. The independent BMS and temperature harness are reservations. The vendor page does not establish a compatible balancing BMS, NTC, charge current, protection trip curve, G-Tech lead geometry or aged pack thickness. The charge tail still needs a parking location. Keep charging disabled. Review [power limits](sourcing.md) before any powered build.
* [Winstar WEO012864D](https://www.winstar.com.tw/products/oled-module/graphic-oled-display/0_96-oled.html) is a bare panel. The line to J5 represents the harness corridor. A flex carrier and drive components remain necessary.

## What the simulation establishes

[Load report](../track-a-cad/out/loads.json) uses the current CAD polymer volumes at 1.10 g/cm³, component masses and explicit allowances. This is a mass estimate before slicing and weighing. The older 220.5 g figure omitted significant support, foot and harness mass.

The [load calculation](../track-b-sim/budget.py) samples 48 mid-frames per cycle along each horizontal axis. A cycle lasts 2 s, stride is 10 mm and lift is 5 mm. It balances vertical force and moments about a centered mass, using a minimum-norm distribution for five supporting feet. Actual foot pressures depend on compliance and mass distribution. The heaviest tripod contact carries about 47% of the weight.

| Gait | Hip at 220.5 g | Hip at 305.3 g | Hip with 1.5× allowance at 305.3 g | Peak sampled joint speed |
|---|---:|---:|---:|---:|
| Tripod | 0.291 kgf·cm | 0.403 kgf·cm | 0.604 kgf·cm | 60°/s |
| Wave | 0.193 kgf·cm | 0.268 kgf·cm | 0.402 kgf·cm | 177°/s |

The 1.5× multiplier is a sensitivity test. Speed and torque are separate comparisons. The calculation excludes horizontal reaction, yaw friction, acceleration, impact, arm payload, thermal derating, supply sag and individual link gravity moments. Use the instrumented leg test in [decisions](DECISIONS.md) to measure current, temperature, position error and sustained output under representative cycles. The listed torque alone cannot qualify walking.

## Latest digital fit

The neutral assembly has 377 rigid items and 25 separate route overlays. The 208 sampled poses showed no rigid interference. The nearest sampled separation was about 0.15 mm at a provisional horn interface. The longest neutral servo path was 108.5 mm. All 22 runs retained at least 21.5 mm after endpoint travel and a 15 mm allowance. Check the [cover-off view](../track-a-cad/out/Harness.png), [exploded groups](../track-a-cad/out/Exploded.png) and [assembled model](../track-a-cad/out/Crabby.glb). Flexible paths are hidden in the exploded view.

## Reproduction and limits

Run `bash scripts/check.sh --render`. [Rigid motion](../track-a-cad/out/sweep.json) checks the modeled joints. [Harness paths](../track-a-cad/out/harness.json) are neutral-position routing reservations generated on a 1 mm grid. The [route check](../track-a-cad/out/routing_conflicts.json) uses capsules against CAD meshes and other bundles, excluding each path's own terminal at its end segment. Cable length includes the polyline, maximum sampled displacement of its motor exit and a 15 mm allowance. The actual extra wire needs storage or a factory length change. The check does not simulate bends, strain relief, slack loops or cable motion. The G-Tech tail, remote switch and connector internals are absent. Verify real hardware before releasing parts.
