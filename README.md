# Santulan

**Find the overloaded phase. Move a few homes. Save the transformer.**

Santulan ("balance") uses smart meter readings to find overloaded phases on neighbourhood power transformers, then lists up to 5 homes for a line crew to move to a lighter phase.

Built by **Neha, Team Aparajita** for UNIVION: CHRONOS DE NOVO (Artificial Intelligence track).

**Live prototype:** https://neha11igdtuw-ship-it.github.io/santulan/

## How it works

1. **Read** 15-minute voltage and load from smart meters.
2. **Map** each home to its phase by matching voltage changes, refined by group averages.
3. **Rank** transformers by phase load and estimated winding heat (IEC 60076-7 equations).
4. **Fix** by choosing up to 5 home moves that balance the phases.

A quality gate withholds the job card when the two halves of the data disagree.

## Results (simulated data only)

| Test on 200 unseen feeders | Before | 5 random moves | Santulan |
|---|---|---|---|
| Typical peak on the most loaded phase | 121% | 116% | 88% |
| Feeders with a phase over its limit | 91% | 92% | 15% |

Phase mapping accuracy, 100 unseen feeders per case:

| Data | Basic correlation | Santulan |
|---|---|---|
| Clean, 15 min | 100% | 100% |
| Noisy, 15 min | 99% | 100% |
| Very noisy, 15 min | 71% | 95% |
| Very noisy, hourly | 40% | 41% (the gate blocks these) |

## Limits

- All loads, wiring and meter IDs are simulated. There has been no field trial.
- Hourly data is not enough for phase mapping.
- Moisture, oil theft and manufacturing faults are out of scope.
- Live meter integration, the mobile job card and the automatic recheck are planned, not built.

## Run it

Open `prototype.html` in a browser. To reproduce the results:

```bash
cd simulation
pip install -r requirements.txt
python3 v2.py
```

## References

Phase identification from voltage correlation: [arXiv 2204.06372](https://arxiv.org/abs/2204.06372), [arXiv 2111.10500](https://arxiv.org/abs/2111.10500).
