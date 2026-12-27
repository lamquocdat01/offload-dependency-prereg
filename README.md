# When can edge offloading ignore task dependencies?

Pre-registration, simulator, converters and analysis code.

| Path | Content |
|---|---|
| `PREREG.md` | Locked pre-registration |
| `docs/` | Model, threshold procedure, conversion rules, analysis choices |
| `n03sim/` | Simulator: one environment, two policy families, information levels L2, L1, L0 and the L0star variant |
| `convert/` | `fetch.py` downloads public records; `convert.py` turns them into WfFormat; `apps.json` lists the runs |
| `analysis/`, `run_development.py`, `run_confirmation.py` | All reported numbers |
| `tests/` | Hand-computed graphs, invariants, converter tests |

```
pip install -r requirements.txt
python tests/test_n03sim.py hand && python tests/test_n03sim.py info && python tests/test_convert.py
python run_development.py <WfInstances root, commit b7f6dff7> <out>
python convert/fetch.py <raw>
python run_confirmation.py --raw <raw> --dev-grid <out>/dev_grid.csv --out <out2>
```

Raw records are not redistributed. The nf-core bucket states no licence, so only the fetch script and the list of runs are included.
