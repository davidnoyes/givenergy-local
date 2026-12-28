# Energy dashboard

The entities provided by this integration can be used directly in the Home Assistant energy dashboard.

If you have only just installed the integration, the required sensors might take a short while to appear selectable in the energy dashboard configuration page.

* Under **Electricity grid**, select the **Grid Import Today** and **Grid Export Today** entities.
* Under **Solar Panels**, select the **PV Energy Today** sensor.
* Under **Home Battery Storage**, select the **Battery Discharge Today** and **Battery Charge Today** sensors.

![Energy dashboard](images/energy-dashboard.png)

## Lifetime battery totals

**Battery Charge Total** and **Battery Discharge Total** restart from zero every 6,553.6 kWh. The inverter keeps the full totals, but only passes on part of each number. It's normal, and it isn't a battery fault. If you have several batteries, each one shows the same totals for the whole system, so don't add them together.

**Battery Lifetime Charge** and **Battery Lifetime Discharge** show the full totals, worked out with the help of **Battery Throughput Total**. They're only added on hybrid and AC-coupled inverters that report these totals. If they're missing on a new system, reload the integration once the battery has been used.

They show as unknown when the numbers don't fit together. That can become permanent after very heavy use (roughly 40,000 kWh or more), or if the battery gives back unusually little of what goes in.
